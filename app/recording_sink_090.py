"""Optional production recording sink for the SINGLE v0.9 UDP receiver.

No socket, GUI, user data path or alternate database is created here.
Reuse v0.8.4 ProfileStore + replay.Archive. The network worker is the
exclusive writer; host must stop/join the receiver before closing this sink.
"""
import threading
import struct

from live_protocol_090 import decode_packet, is_recordable_raw_packet


class RecordingFailure090(RuntimeError):
    """Stop the UDP source: never pretend an unowned race was saved."""


class RecordingSink090:
    def __init__(self, *, store, identity, archive):
        if not callable(getattr(store, "register_recording", None)):
            raise TypeError("Existing ProfileStore required")
        if not callable(getattr(archive, "add", None)) or not callable(
                getattr(archive, "close", None)):
            raise TypeError("Existing replay.Archive required")
        if identity is None or not getattr(identity, "profile_id", None):
            raise ValueError("Verified profile identity required")
        active = store.active()
        if active is None or active.profile_id != identity.profile_id:
            raise RecordingFailure090("Active owner differs from recorder")
        if archive.root.resolve() != store.recording_dir(
                identity.profile_id, create=False).resolve():
            raise RecordingFailure090("Archive path not owned by profile")
        if archive.db is not None:
            raise RecordingFailure090("Archive already has an active writer")
        self.store, self.identity, self.archive = store, identity, archive
        self._registered = set()
        self._writer_thread = None
        self._closed = False
        self._failure = None
        self._last_snapshot = None
        self._snapshot_uid = None

    @property
    def failure(self):
        return self._failure

    def accept(self, packet, now, snapshot=None):
        """Called only on the sole UDP worker; one ProfileStore owner per sink.

        Registration is performed once per new archive path, immediately after
        Archive.add creates the SQLite file, matching stable v0.8.4 behavior.
        We never silently reopen after a failed ledger registration.
        """
        if self._closed or self._failure is not None:
            raise RecordingFailure090("Recorder closed or failed")
        thread = threading.get_ident()
        if self._writer_thread is None:
            self._writer_thread = thread
        elif self._writer_thread != thread:
            raise RecordingFailure090("Recorder called from multiple threads")
        decoded = decode_packet(packet)
        if decoded is None:
            if not is_recordable_raw_packet(packet):
                return False
            # Preserve all spec-validated RAW types (including FLBK,
            # SCAR, motion, history and 2026 active aero) for original Replay.
            uid, player_index = packet[7:15], packet[27]
        else:
            uid, player_index, _packet_id, _own, _field = decoded
        try:
            # Check ownership for EVERY accepted frame, including a stream
            # already registered in the sessions ledger. Otherwise changing
            # the active profile mid-race silently keeps writing to old pilot.
            active = self.store.active()
            if active is None or active.profile_id != self.identity.profile_id:
                raise RecordingFailure090("Profile switched during recording")
            self.archive.add(packet, now)
            if self.archive.db is not None and self.archive.path not in self._registered:
                # A ProfileStore owner cannot change while the sink is active.
                active = self.store.active()
                if active is None or active.profile_id != self.identity.profile_id:
                    raise RecordingFailure090("Profile switched during recording")
                self.store.register_recording(
                    self.identity.profile_id, self.archive.path, uid.hex(),
                    int.from_bytes(packet[:2], "little"), player_index)
                self._registered.add(self.archive.path)
            # Original Replay uses ~1 Hz rich state snapshots on the SAME
            # SQLite writer thread as raw packets. The UI accumulator is the
            # sole source of verified telemetry fields; it never creates
            # a second receiver or a second per-profile database.
            if (decoded is not None and snapshot is not None
                    and snapshot.status == "LIVE"
                    and snapshot.session_uid == uid.hex()
                    and snapshot.player_car_index == player_index
                    and all(key in snapshot.data for key in ("speed", "lap"))
                    and self.archive.db is not None):
                if self._snapshot_uid != uid:
                    self._snapshot_uid = uid
                    self._last_snapshot = None
                if (self._last_snapshot is None
                        or now - self._last_snapshot >= 1.0):
                    state = {
                        "data": dict(snapshot.data),
                        "field": dict(snapshot.field),
                        "idx": player_index,
                        "delta": None,
                    }
                    # Preserve original game-time context in snapshots;
                    # absolute monotonic time stays in Archive row offset.
                    state["data"]["session_clock"] = struct.unpack_from(
                        "<f", packet, 15)[0]
                    self.archive.snapshot(now, state)
                    self._last_snapshot = now
        except Exception as exc:
            self._failure = str(exc)
            # Archive.close flushes pending bytes; original SQLite file stays
            # untouched and discoverable for manual recovery.
            try:
                self.archive.close()
            except Exception:
                pass
            raise RecordingFailure090(
                "Could not register/record game session; UDP must stop") from exc
        return True

    def close(self):
        """Called inside UDP worker finally; never close SQLite cross-thread."""
        if self._closed:
            return
        if (self.archive.db is not None
                and self._writer_thread is not None
                and self._writer_thread != threading.get_ident()):
            raise RecordingFailure090(
                "SQLite archive must be closed by its writer thread")
        self.archive.close()
        self._closed = True
