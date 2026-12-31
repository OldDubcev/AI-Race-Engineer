"""Optional production recording sink for the SINGLE v0.9 UDP receiver.

No socket, GUI, user data path or alternate database is created here.
Reuse v0.8.4 ProfileStore + replay.Archive. The network worker is the
exclusive writer; host must stop/join the receiver before closing this sink.
"""
import threading
import struct
import os
import json
import time
import sqlite3

from engineer_radio_archive import RadioCapture, write_journal

from live_protocol_090 import decode_packet, is_recordable_raw_packet
from recording_filename_090 import filename as completed_filename


def _timed_classification(packet, player_index):
    """2026 FinalClassification: a measured, normally finished player result.

    A skipped/simulated/retired result or merely seeing packet #8 does not
    prove normal completion. Return the actual terminal status/reason separately. The validated wire packet carries 24 x 46 bytes.
    """
    if not 1<=packet[29]<=24:
        return None
    offset=30+46*player_index
    position,laps=packet[offset:offset+2]
    status,reason=packet[offset+5:offset+7]
    best=struct.unpack_from("<I",packet,offset+7)[0]
    if not (1<=position<=packet[29] and status in (3,4,5,6,7)):
        return None
    return status,reason,bool(laps>0 and 0<best<3_600_000)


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
        self._normal_classification = False
        self._classification_result = None
        self._measured_laps = set()
        self._last_lap_number = None
        self._lap_start_seen = False
        self._await_rewind_lap = False
        self._session_ended = False
        self._race_winner = False
        self._timed_session_seen_positive = False
        self._timed_session_expired = False
        self._capture_started_at = None
        self._capture_started_wall = None
        self._track_id = None
        self._driver_name = None
        self._last_saved_at = None
        self._snapshot_count = 0
        self._last_diagnostic_at = None
        self._last_diagnostic_flags = None
        self._completed_uids = set()
        self._retired_uids = set()
        self.completed_count = 0
        self.discarded_count = 0
        self.recovery_count = 0
        self._radio = RadioCapture(identity.profile_id)
        self._radio_owner = None
        self.radio_error = None

    def capture_radio(self, entry):
        """Tk producer: bounded RAM handoff, never touches the SQLite writer."""
        return self.completed_only and self._radio.submit(entry)

    @property
    def failure(self):
        return self._failure

    @property
    def is_recording(self):
        return self.archive.db is not None

    def status(self, now=None):
        """Non-authoritative UI display snapshot. No file/SQLite access."""
        now = time.monotonic() if now is None else float(now)
        start = self._capture_started_at
        return {
            "recording": self.archive.db is not None,
            "elapsed_seconds": max(0, int(now - start)) if start is not None else 0,
            "saved_count": self.completed_count,
            "discarded_count": self.discarded_count,
            "recovery_count": self.recovery_count,
            "last_saved_at": self._last_saved_at,
            "error": self._failure,
            "radio_error": self.radio_error,
        }

    def _diagnostic(self, result, reason):
        """QA-only, privacy-safe terminal evidence: no packet bytes or names."""
        if not self.completed_only or self._current_uid is None:
            return
        entry = {
            "result": result, "reason": reason,
            "session_type_id": self._session_type,
            "checkered_seen": self._checkered,
            "send_seen": self._session_ended,
            "classification_seen": self._final_classification,
            "normal_classification_seen": self._normal_classification,
            "classification_result": self._classification_result,
            "measured_lap_transitions": len(self._measured_laps),
            "race_winner_seen": self._race_winner,
            "timer_observed_running": self._timed_session_seen_positive,
            "timer_expired": self._timed_session_expired,
            "snapshot_count": self._snapshot_count,
        }
        try:
            # Writer-thread-only. This is intentionally outside .pending so
            # cleanup does not destroy diagnostic evidence.
            with (self._owned_root / "qa_recording_diagnostics.jsonl").open(
                    "a", encoding="utf-8") as output:
                output.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            # Diagnostics must not cause UDP receiver failure or data loss.
            pass

    def _live_diagnostic(self, now):
        """Surface unfinished sessions *before* shutdown, at bounded frequency.

        A deliberately tiny, metadata-only append-only QA ledger. Does not
        report raw packets, profile UUID, session UID, names or race details.
        """
        if not self.completed_only or self._current_uid is None:
            return
        flags = (self._session_type, self._checkered,
                 self._session_ended, self._final_classification, self._normal_classification,
                 self._race_winner, self._timed_session_expired,
                 self._classification_result, bool(self._measured_laps))
        if (flags != self._last_diagnostic_flags
                or self._last_diagnostic_at is None
                or now - self._last_diagnostic_at >= 15.0):
            self._diagnostic("pending", "awaiting_terminal_evidence")
            self._last_diagnostic_at = now
            self._last_diagnostic_flags = flags

    def _discard_pending(self, reason="uncompleted_or_closed"):
        """Close incomplete staging; ambiguous timed-session transitions are recoverable."""
        path = self.archive.path if self.archive.db is not None else None
        uid = self._current_uid
        preserve=(path is not None and (reason=="writer_error" or
                  (self._session_type in range(1,15) and self._snapshot_count>0 and
                   (reason=="new_session_uid_without_completion" or
                    (reason=="shutdown_without_confirmed_completion" and
                     (self._session_ended or self._checkered or self._final_classification
                      or self._timed_session_expired))))))
        rows=self._radio.seal()
        self._radio_owner = None
        if preserve:
            try:
                write_journal(self.archive.db,rows)
            except (sqlite3.Error,ValueError):
                self.radio_error="Не удалось сохранить журнал инженера"
        self.archive.close()
        if path is not None:
            if preserve:
                # Keep the original closed DB in .pending, invisible to
                # Replay's registered-session ledger. Never reopen it on UDP.
                self.recovery_count += 1
                self._diagnostic("recoverable",reason)
            else:
                path.unlink(missing_ok=True)
                self._diagnostic("discarded",reason)
            self.discarded_count += 1
        elif uid is not None:
            self._diagnostic("discarded",reason)
        if uid is not None and reason=="new_session_uid_without_completion":
            self._retired_uids.add(uid)
        if uid is not None:
            self.archive.paths.pop(uid.hex(), None)
        self._current_uid = None
        self._session_type = None
        self._checkered = False
        self._final_classification = False
        self._normal_classification = False
        self._classification_result = None
        self._measured_laps = set()
        self._last_lap_number = None
        self._lap_start_seen = False
        self._await_rewind_lap = False
        self._session_ended = False
        self._race_winner = False
        self._timed_session_seen_positive = False
        self._timed_session_expired = False
        self._capture_started_at = None
        self._capture_started_wall = None
        self._track_id = None
        self._driver_name = None
        self._snapshot_count = 0
        self._snapshot_uid = None
        self._last_snapshot = None
        self._last_diagnostic_at = None
        self._last_diagnostic_flags = None

    def _try_finalize(self, uid, player_index, packet, now, *, boundary=False):
        """Terminal evidence may arrive in different orders over UDP.

        Never publish from SEND alone. Keep staging until verified evidence
        arrives, an unrelated session starts, or controlled shutdown.
        """
        is_race = self._session_type in (15, 16, 17)
        is_practice_or_qualifying = self._session_type in range(1, 15)
        verified_terminal = (
            # A valid normally-finished classification is direct terminal
            # evidence for timed sessions, even if SEND/CHQF were lost.
            # Otherwise keep the legacy SEND + expiry/CHQF route.
            # SEND alone might follow an early skip/exit.
            (is_practice_or_qualifying and (
                self._normal_classification or
                (self._session_ended and (self._timed_session_expired or self._checkered))))
            # Race: strict classic event path, or hardware-derived
            # RCWN + FinalClassification without CHQF/SEND.
            or (is_race and self._final_classification and (
                (self._session_ended and self._checkered)
                or self._race_winner))
        )
        # Practice/qualifying can legitimately be ended before the countdown.
        # An explicit end marker AND a new UID, with at least one recorded
        # timed lap transition, permits an early-ended recording. Never claim
        # that the full session duration ran or use this path for a race.
        # Explicit simulated/retired/etc classifications cannot authorize it.
        ended_early = (boundary and is_practice_or_qualifying and not verified_terminal
            and bool(self._measured_laps) and not self._await_rewind_lap
            and ((self._classification_result is not None
                  and self._classification_result[0] in (3,6)
                  and self._classification_result[1]==9) or
                 (self._session_ended and self._classification_result is None)))
        successful = (
            self._snapshot_count >= 1
            and self._session_type in range(1, 18)
            and (verified_terminal or ended_early))
        if not successful:
            return False
        stage = self.archive.path
        rows = self._radio.seal(now)
        self._radio_owner = None
        try:
            write_journal(self.archive.db, rows)
        except (sqlite3.Error, ValueError):
            # A failed optional transcript must not discard a valid race.
            self.radio_error = "Не удалось сохранить журнал инженера"
            self._diagnostic("radio_error", "journal_write_failed")
        self.archive.close()
        if stage.is_symlink():
            raise RecordingFailure090("Unsafe staged session")
        base_name = completed_filename(
            self._session_type, self._track_id, self._driver_name,
            self._capture_started_wall or time.time())
        stem = base_name[:-7]  # remove .sqlite
        if ended_early:
            stem += "_Ended"
            base_name=stem+".sqlite"
        target = None
        for number in range(1, 1001):
            candidate_name = (base_name if number == 1
                              else f"{stem}_{number}.sqlite")
            candidate = self._owned_root / candidate_name
            if not candidate.exists() and not candidate.is_symlink():
                target = candidate
                break
        if target is None:
            raise RecordingFailure090("Too many duplicate recording names")
        # Never replace an existing named recording. The path is scoped to the
        # active verified owner and registered only after finalization.
        os.replace(stage, target)
        try:
            self.store.register_recording(
                self.identity.profile_id, target, uid.hex(),
                int.from_bytes(packet[:2], "little"), player_index)
        except BaseException:
            # Failed ledger registration must never erase a closed DB.
            # Keep the staging file recoverable, or the unregistered target
            # if a filesystem error prevents moving it back.
            try:
                os.replace(target,stage)
            except OSError:
                pass
            self.recovery_count += 1
            self.discarded_count += 1
            self._diagnostic("recoverable","registration_failed")
            raise
        self._diagnostic("completed", "session_ended_at_uid_transition" if ended_early else "confirmed_terminal_evidence")
        self._last_saved_at = time.monotonic()
        self.archive.paths.pop(uid.hex(), None)
        self._completed_uids.add(uid)
        self.completed_count += 1
        self._current_uid = None
        self._checkered = False
        self._session_ended = False
        self._session_type = None
        self._final_classification = False
        self._normal_classification = False
        self._classification_result = None
        self._measured_laps = set()
        self._last_lap_number = None
        self._lap_start_seen = False
        self._await_rewind_lap = False
        self._race_winner = False
        self._timed_session_seen_positive = False
        self._timed_session_expired = False
        self._capture_started_at = None
        self._capture_started_wall = None
        self._track_id = None
        self._driver_name = None
        self._snapshot_count = 0
        self._last_snapshot = None
        self._snapshot_uid = None
        self._last_diagnostic_at = None
        self._last_diagnostic_flags = None
        return True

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
        if self.completed_only and (uid in self._completed_uids or uid in self._retired_uids):
            return False
        try:
            # Check ownership for EVERY accepted frame, including a stream
            # already registered in the sessions ledger. Otherwise changing
            # the active profile mid-race silently keeps writing to old pilot.
            active = self.store.active()
            if active is None or active.profile_id != self.identity.profile_id:
                raise RecordingFailure090("Profile switched during recording")
            if self.completed_only and self._current_uid not in (None, uid):
                # A new UID alone proves nothing. With an explicit practice
                # end marker and recorded lap, close the OLD owner's archive
                # before accepting any packet from the new session.
                previous=self._radio_owner
                ended=(previous is not None and previous[0]==self._current_uid
                       and self._try_finalize(previous[0],previous[1],packet,now,boundary=True))
                if not ended:
                    self._discard_pending("new_session_uid_without_completion")
            if self.completed_only and self._current_uid is None:
                self._current_uid = uid
                self._capture_started_at = now
                self._capture_started_wall = time.time()
            self.archive.add(packet, now)
            if self.completed_only and self.archive.db is not None:
                owner = (uid, player_index)
                if owner != self._radio_owner:
                    self._radio.begin(uid, player_index, self.archive.start)
                    self._radio_owner = owner
                    self.radio_error = None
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
                names = snapshot.field.get("names")
                if isinstance(names, dict):
                    game_driver = names.get(player_index, names.get(str(player_index)))
                    if isinstance(game_driver, str) and game_driver.strip():
                        self._driver_name = game_driver.strip()
            if self.completed_only:
                if packet[6] == 1:
                    next_type = packet[35]
                    # If F1 sends changed session types with the same UID,
                    # don't let old session timer qualify the new phase.
                    if self._session_type not in (None, next_type):
                        self._timed_session_seen_positive = False
                        self._timed_session_expired = False
                        self._checkered = False
                        self._session_ended = False
                        self._race_winner = False
                        self._final_classification = False
                        self._normal_classification = False
                        self._classification_result = None
                        self._measured_laps = set()
                        self._last_lap_number = None
                        self._lap_start_seen = False
                        self._await_rewind_lap = False
                    self._session_type = next_type
                    track = struct.unpack_from("<b", packet, 36)[0]
                    self._track_id = track
                    if next_type in range(1, 15):
                        # Official Session packet: duration at bytes 40..41;
                        # time left at bytes 38..39, both uint16.
                        left = struct.unpack_from("<H", packet, 38)[0]
                        duration = struct.unpack_from("<H", packet, 40)[0]
                        if duration > 0 and 0 < left <= duration:
                            self._timed_session_seen_positive = True
                        elif (duration > 0 and left == 0
                              and self._timed_session_seen_positive):
                            self._timed_session_expired = True
                elif packet[6] == 2 and decoded is not None and self._session_type in range(1,15):
                    own=decoded[3]
                    lap=own.get("lap")
                    last=own.get("lastlap")
                    if (snapshot is not None and snapshot.status=="LIVE"
                            and snapshot.session_uid==uid.hex() and snapshot.player_car_index==player_index
                            and snapshot.data.get("lap")==lap and type(lap) is int and lap>=1):
                        distance=struct.unpack_from("<f",packet,29+57*player_index+20)[0]
                        at_start=0<=distance<=100
                        if self._await_rewind_lap:
                            self._measured_laps={n for n in self._measured_laps if n<lap}
                            self._lap_start_seen=at_start
                            self._await_rewind_lap=False
                        elif lap!=self._last_lap_number:
                            if (self._last_lap_number is not None and lap==self._last_lap_number+1
                                    and self._lap_start_seen and type(last) is int and 0<last<3_600_000):
                                self._measured_laps.add(lap-1)
                            self._lap_start_seen=at_start
                        elif at_start:
                            self._lap_start_seen=True
                        self._last_lap_number=lap
                elif packet[6] == 8:
                    self._final_classification = True
                    self._classification_result = _timed_classification(packet,player_index)
                    self._normal_classification = self._classification_result==(3,2,True)
                elif packet[6] == 3:
                    code = packet[29:33]
                    if code == b"FLBK":
                        self._await_rewind_lap=True
                    elif code == b"CHQF":
                        self._checkered = True
                    elif code == b"SEND":
                        self._session_ended = True
                    elif code == b"RCWN" and self._session_type in (15, 16, 17):
                        self._race_winner = True
                # CHQF / SEND / classification can legitimately be received
                # in another order. Publish only once all required evidence
                # for the same validated session UID has arrived.
                if not self._try_finalize(uid, player_index, packet, now):
                    self._live_diagnostic(now)
        except Exception as exc:
            self._failure = str(exc)
            # Archive.close flushes pending bytes; original SQLite file stays
            # untouched and discoverable for manual recovery.
            try:
                if self.completed_only:
                    self._discard_pending("writer_error")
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
            self._discard_pending("shutdown_without_confirmed_completion")
        else:
            self.archive.close()
        self._closed = True


