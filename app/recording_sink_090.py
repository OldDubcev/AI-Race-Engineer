"""Optional production recording sink for the SINGLE v0.9 UDP receiver.

No socket, GUI, user data path or alternate database is created here.
Reuse v0.8.4 ProfileStore + replay.Archive. The network worker is the
exclusive writer; host must stop/join the receiver before closing this sink.
"""
import threading
import struct
import os

from live_protocol_090 import decode_packet, is_recordable_raw_packet


class RecordingFailure090(RuntimeError):
    """Stop the UDP source: never pretend an unowned race was saved."""


class RecordingSink090:
    def __init__(self, *, store, identity, archive, completed_only=False):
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
        # Preserve the spelling of ProfileStore.data_root: on Windows
        # pathlib.resolve() can expand RUNNER~1 to runneradmin and break
        # ProfileStore.register_recording(path.relative_to(data_root)).
        # Compare canonical paths only for trust, never for ledger paths.
        owned_root = store.recording_dir(
            identity.profile_id, create=False)
        expected_root = (owned_root / ".pending") if completed_only else owned_root
        if archive.root.resolve() != expected_root.resolve():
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
        self.completed_only = bool(completed_only)
        self._owned_root = owned_root
        self._current_uid = None
        self._session_type = None
        self._checkered = False
        self._final_classification = False
        self._snapshot_count = 0
        self._completed_uids = set()
        self.completed_count = 0
        self.discarded_count = 0

    @property
    def failure(self):
        return self._failure

    @property
    def is_recording(self):
        return self.archive.db is not None

    def _discard_pending(self):
        """Close the current incomplete session and remove ONLY owned staging."""
        path = self.archive.path if self.archive.db is not None else None
        uid = self._current_uid
        self.archive.close()
        if path is not None:
            path.unlink(missing_ok=True)
            self.discarded_count += 1
        if uid is not None:
            self.archive.paths.pop(uid.hex(), None)
        self._current_uid = None
        self._session_type = None
        self._checkered = False
        self._final_classification = False
        self._snapshot_count = 0
        self._snapshot_uid = None
        self._last_snapshot = None

    def _finalize_pending(self, uid, player_index, packet):
        """Commit completed session ONLY after validated game-end evidence.

        Never treat UDP silence, GUI close or an unverified SEND as success.
        """
        successful = (
            self._checkered and self._snapshot_count >= 1
            and self._session_type in range(1, 18)
            and (self._session_type not in (15, 16, 17)
                 or self._final_classification))
        if not successful:
            self._discard_pending()
            return
        stage = self.archive.path
        self.archive.close()
        target = self._owned_root / stage.name
        if target.exists() or stage.is_symlink() or target.is_symlink():
            raise RecordingFailure090("Unsafe or duplicate completed session")
        os.replace(stage, target)
        try:
            self.store.register_recording(
                self.identity.profile_id, target, uid.hex(),
                int.from_bytes(packet[:2], "little"), player_index)
        except BaseException:
            # Never claim successful recording with an unowned SQLite file.
            target.unlink(missing_ok=True)
            raise
        self.archive.paths.pop(uid.hex(), None)
        self._completed_uids.add(uid)
        self.completed_count += 1
        self._current_uid = None
        self._checkered = False
        self._session_type = None
        self._final_classification = False
        self._snapshot_count = 0
        self._last_snapshot = None
        self._snapshot_uid = None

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
        if self.completed_only and uid in self._completed_uids:
            return False
        try:
            # Check ownership for EVERY accepted frame, including a stream
            # already registered in the sessions ledger. Otherwise changing
            # the active profile mid-race silently keeps writing to old pilot.
            active = self.store.active()
            if active is None or active.profile_id != self.identity.profile_id:
                raise RecordingFailure090("Profile switched during recording")
            if self.completed_only and self._current_uid not in (None, uid):
                # New session UID is never evidence that the previous
                # session completed; discard its incomplete staging file.
                self._discard_pending()
            if self.completed_only and self._current_uid is None:
                self._current_uid = uid
            self.archive.add(packet, now)
            if (self.archive.db is not None
                    and self.archive.path not in self._registered
                    and not self.completed_only):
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
                    if self.completed_only:
                        self._snapshot_count += 1
            if self.completed_only:
                if packet[6] == 1:
                    self._session_type = packet[35]
                elif packet[6] == 8:
                    self._final_classification = True
                elif packet[6] == 3:
                    code = packet[29:33]
                    if code == b"CHQF":
                        self._checkered = True
                    elif code == b"SEND":
                        self._finalize_pending(uid, player_index, packet)
        except Exception as exc:
            self._failure = str(exc)
            # Archive.close flushes pending bytes; original SQLite file stays
            # untouched and discoverable for manual recovery.
            try:
                if self.completed_only:
                    self._discard_pending()
                else:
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
        if self.completed_only:
            self._discard_pending()
        else:
            self.archive.close()
        self._closed = True
