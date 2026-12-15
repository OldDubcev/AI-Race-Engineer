"""G3.2: host-owned Replay session; UI panels are disposable views.

The owner keeps ONE transport, cursor, playback clock and verified result
between Tk screen changes. All ownership checks and SQLite IO execute on
the existing transport's worker; re-attaching never rebuilds the index.
"""
from pathlib import Path
from time import monotonic

# Re-check an idle visible session as well as on tab reattach. A paused Tk
# panel cannot hold revoked owner data indefinitely when a writer starts.
OWNER_CHECK_INTERVAL_SECONDS = 1.5

from replay_stream_090 import ReplayTimelineError090
from ui.replay_clean_transport_090 import CleanReplayTransport090
from ui.replay_transport_090 import ReplayTransport090


class ReplaySession090:
    """One authorized recording and its worker, independent of Tk widgets."""

    def __init__(self, path, *, profile_id, authorize, clean=False,
                 transport_factory=None):
        if not isinstance(profile_id, str) or not profile_id or not callable(authorize):
            raise TypeError("Authoritative Replay owner is required")
        self.path = Path(path)
        self.profile_id = profile_id
        self.authorize = authorize
        self.clean = bool(clean)
        factory = transport_factory or (
            CleanReplayTransport090 if self.clean else ReplayTransport090)
        self._transport = factory(
            self.path, profile_id=self.profile_id, authorize=self.authorize)
        self._closed = False
        self._started = False
        self._attached = False
        self._checking = False
        self._check_submitted = False
        self._heartbeat_pending = False
        self._last_verified = monotonic()
        self._restore_queue = []
        self._open_model = None
        self._position_model = None
        self._source_signature = None

    @property
    def closed(self):
        return self._closed

    @property
    def clock(self):
        return self._transport.clock

    @property
    def duration_seconds(self):
        return self._transport.duration_seconds

    @property
    def packet_count(self):
        return self._transport.packet_count

    def _fingerprint(self):
        path = self.path
        if (path.is_symlink() or path.suffix.lower() != ".sqlite"
                or any(parent.is_symlink() for parent in path.parents)):
            raise ReplayTimelineError090("Unsafe Replay path")
        resolved = path.resolve(strict=True)
        st = resolved.stat()
        if not resolved.is_file() or st.st_size <= 0:
            raise ReplayTimelineError090("Replay archive removed")
        return (str(resolved), st.st_dev, st.st_ino, st.st_size,
                st.st_mtime_ns, st.st_ctime_ns)

    def _verify_worker(self):
        """Run exclusively on the existing SQLite transport worker."""
        if self.authorize(self.profile_id, self.path) is not True:
            raise ReplayTimelineError090("Replay owner revoked or writer active")
        if (self._source_signature is None
                or self._fingerprint() != self._source_signature):
            raise ReplayTimelineError090("Replay source changed")
        return {"session_verified": True}

    def start(self):
        """Attach a fresh Tk view without creating or reopening SQLite."""
        if self._closed or self._attached:
            raise RuntimeError("Replay session is unavailable or already attached")
        self._attached = True
        self.clock.playing = False
        if not self._started:
            try:
                accepted = self._transport.start()
            except Exception:
                self._attached = False
                raise
            if not accepted:
                self._attached = False
                raise ReplayTimelineError090("Replay worker busy on initial open")
            self._started = True
        else:
            self._checking = True
            self._check_submitted = False
            self._heartbeat_pending = False
            self._restore_queue.clear()
        return True

    def detach(self):
        """Pause and release only the view, not its index, clock or worker."""
        self.clock.playing = False
        self._attached = False
        self._restore_queue.clear()

    def _remember(self, model):
        if not isinstance(model, dict):
            return
        if "duration" in model:
            fingerprint = self._fingerprint()
            if self._source_signature is None:
                self._source_signature = fingerprint
            elif fingerprint != self._source_signature:
                raise ReplayTimelineError090("Replay archive changed during opening")
            self._open_model = model
            self._last_verified = monotonic()
        if "position" in model:
            self._position_model = model

    def poll(self):
        """Return verified models, restoring the view only after worker proof."""
        if self._closed or not self._attached:
            return None
        try:
            if self._restore_queue:
                return self._restore_queue.pop(0)
            if self._checking:
                if not self._check_submitted:
                    # An in-flight seek or first open may finish while another
                    # screen is displayed. Collect its result, never render
                    # it before verifying owner and source on the same worker.
                    pending = self._transport.poll()
                    if pending is not None:
                        self._remember(pending)
                    if self._source_signature is None:
                        # Initial load may still be running.
                        return None
                    if not self._transport._submit(self._verify_worker):
                        return None
                    self._check_submitted = True
                    return None
                checked = self._transport.poll()
                if checked is None:
                    return None
                if checked != {"session_verified": True}:
                    raise ReplayTimelineError090("Unexpected session verification")
                self._checking = False
                self._check_submitted = False
                self._last_verified = monotonic()
                if self._open_model is not None:
                    self._restore_queue.append(dict(
                        self._open_model, session_restored=True))
                if self._position_model is not None:
                    self._restore_queue.append(dict(
                        self._position_model, session_restored=True))
                return self._restore_queue.pop(0) if self._restore_queue else None
            if self._heartbeat_pending:
                verified = self._transport.poll()
                if verified is None:
                    return None
                if verified != {"session_verified": True}:
                    raise ReplayTimelineError090("Unexpected session heartbeat")
                self._heartbeat_pending = False
                self._last_verified = monotonic()
                return None
            result = self._transport.poll()
            if result is not None:
                self._remember(result)
                return result
            if (self._open_model is not None
                    and monotonic() - self._last_verified >= OWNER_CHECK_INTERVAL_SECONDS
                    and self._transport._submit(self._verify_worker)):
                self._heartbeat_pending = True
            return None
        except Exception:
            self.close()
            raise

    def seek(self, seconds):
        if self._closed or not self._attached or self._checking:
            return False
        return self._transport.seek(seconds)

    def tick(self, dt):
        if self._closed or not self._attached or self._checking:
            return False
        return self._transport.tick(dt)

    def close(self):
        if self._closed:
            return
        self._closed = True
        self._attached = False
        self._restore_queue.clear()
        self._heartbeat_pending = False
        self._open_model = None
        self._position_model = None
        self._source_signature = None
        self.clock.playing = False
        self._transport.close()

    def wait_closed(self, timeout=None):
        """Drain queued cursor.close after shutdown, outside the UI thread."""
        wait = getattr(self._transport, "wait_closed", None)
        if callable(wait):
            wait(timeout=timeout)
