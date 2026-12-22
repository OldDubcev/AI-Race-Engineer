"""Optional G2 production LIVE composition, not a second application.

One v0.9 receiver fans validated UDP frames to in-memory dashboards AND to
v0.8.4 ProfileStore/replay.Archive via RecordingSink090. Host owns this
session and MUST stop it before switching profiles or closing Archive.
The isolated preview constructs LiveTelemetryService090 without this sink.
"""
import math
import time

from live_service_090 import LiveTelemetryService090
from verified_facts import from_live_snapshot
from weekend_engineering import from_live_weekend
from measured_race_status import measured_race_status
from recording_sink_090 import RecordingSink090
from replay import Archive


class ProductionLive090:
    def __init__(self, *, context, receiver_factory=LiveTelemetryService090,
                 host="0.0.0.0", port=20777, completed_only=False):
        if not callable(receiver_factory):
            raise TypeError("Receiver factory must be callable")
        if not callable(getattr(context, "is_recording", None)):
            raise TypeError("Original production context required")
        self.context=context
        self.receiver_factory=receiver_factory
        self.host=host
        self.port=port
        self.completed_only=bool(completed_only)
        self.receiver=None
        self.sink=None
        self._closed=False
        self._started=False

    def start(self):
        if self._closed or self._started:
            raise RuntimeError("LIVE already started or closed")
        self._started=True
        try:
            if self.completed_only:
                if self.context.is_recording():
                    raise RuntimeError("Other recorder is active")
                pending = self.context.store.recording_dir(
                    self.context.identity.profile_id, create=True) / ".pending"
                archive = Archive(pending)
            else:
                archive = self.context.archive
            self.sink=RecordingSink090(
                store=self.context.store,
                identity=self.context.identity,
                archive=archive,
                completed_only=self.completed_only)
            if self.completed_only:
                self.context.set_recording_probe(
                    lambda: self.sink.is_recording)
            # Callback runs on receiver's single writer thread AFTER the
            # packet has updated LiveAccumulator090. The deep-copy snapshot
            # is the same verified model used by visible LIVE screens.
            # Do not let the Tk thread access Archive or write SQLite.
            def receive_and_record(packet, now):
                return self.sink.accept(
                    packet, now, snapshot=self.receiver.latest())
            self.receiver=self.receiver_factory(
                host=self.host,port=self.port,
                on_valid_packet=receive_and_record,
                on_receiver_stopped=self.sink.close)
            self.receiver.start()
        except BaseException:
            # If shutdown cannot join a worker, never close its SQLite
            # connection concurrently; escalate to host fail-closed state.
            self._closed=True
            if self.receiver is not None:
                self.receiver.close()
            if self.sink is not None:
                self.sink.close()
            if self.completed_only:
                self.context.set_recording_probe(None)
            raise

    def capture_radio(self, entry):
        if self._closed or self.sink is None:
            return False
        return self.sink.capture_radio(entry)

    def latest(self):
        if self._closed or self.receiver is None:
            raise RuntimeError("LIVE not available")
        return self.receiver.latest()

    def latest_facts(self):
        """Read-only, bounded G4 view of the existing LIVE snapshot.

        Does not bind a second UDP socket, write SQLite, or alter the recorder.
        A changed profile, stopped receiver or stale packet fails closed.
        """
        if self._closed or self.receiver is None or getattr(self.context, "_failed", False):
            return ()
        if getattr(self.context, "_closed", False):
            return ()
        identity = self.context.identity
        profile_id = getattr(identity, "profile_id", None)
        if not profile_id:
            return ()
        active = self.context.store.active()
        if active is None or active.profile_id != profile_id:
            return ()
        snapshot = self.receiver.latest()
        if (snapshot.status != "LIVE" or not snapshot.session_uid
                or snapshot.player_car_index is None
                or snapshot.age_seconds is None
                or not math.isfinite(snapshot.age_seconds)
                or not isinstance(getattr(snapshot, "data_ages", None), dict)):
            return ()
        now = time.monotonic()
        key = (f"{snapshot.session_uid}:"
               f"{snapshot.player_car_index}:{snapshot.generation}")
        return from_live_snapshot(
            snapshot, session_key=key, profile_key=str(profile_id),
            observed_at=now - snapshot.age_seconds, now=now)

    def latest_weekend(self):
        """Read-only SETUP LAB domain; same existing receiver and owner."""
        if (self._closed or self.receiver is None
                or getattr(self.context, "_closed", False)
                or getattr(self.context, "_failed", False)):
            return None
        identity = self.context.identity
        active = self.context.store.active()
        if active is None or active.profile_id != identity.profile_id:
            return None
        return from_live_weekend(self.receiver.latest(),
                                 profile_id=identity.profile_id)

    def latest_race_status(self):
        """Read-only measured fuel/ERS/lap status, using the same LIVE owner."""
        return measured_race_status(self.latest_facts())

    @property
    def error(self):
        if self.sink is not None and self.sink.failure is not None:
            return self.sink.failure
        return self.receiver.error if self.receiver is not None else None

    def stop(self):
        if self._closed:
            return
        # join UDP worker BEFORE shutting down its SQLite connection.
        # If join fails, retain Archive and allow host to retry shutdown.
        if self.receiver is not None:
            self.receiver.close()
        if self.sink is not None:
            self.sink.close()
        self._closed=True
        if self.completed_only:
            self.context.set_recording_probe(None)

    close=stop

