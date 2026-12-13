"""G3-B nonblocking Replay transport; capture timeline only (not Flashback-clean).

SQLite reads/seek/decompression run exclusively on a dedicated worker thread.
The GUI may only poll completed futures. No UDP receiver, SQLite writes,
profile selection or fake game-time telemetry is created by this module.
"""
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from replay_stream_090 import ReplayPacketCursor090, ReplayPlaybackClock090
from live_protocol_090 import LiveAccumulator090
from live_presenters_090 import project_live


class ReplayTransport090:
    def __init__(self, path, *, profile_id, authorize):
        self._cursor = ReplayPacketCursor090(path, profile_id=profile_id,
                                             authorize=authorize)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ARE-G3-transport")
        self._pending_frames = []
        self._future = None
        self._closed = False
        self.clock = ReplayPlaybackClock090()
        self.duration_seconds = 0.0
        self.packet_count = 0
        self._last_frame = None
        self._accumulator = LiveAccumulator090(stale_seconds=2.0, field_ttl=3.0)

    def _open(self):
        self._cursor.open()
        self.duration_seconds = self._cursor.duration_seconds
        self.packet_count = self._cursor.packet_count
        return {"duration": self.duration_seconds, "count": self.packet_count}

    def start(self):
        return self._submit(self._open)

    def _submit(self, fn, *args):
        if self._closed:
            raise RuntimeError("Transport closed")
        if self._future is not None and not self._future.done():
            return False
        self._future = self._executor.submit(fn, *args)
        return True

    def _seek(self, seconds):
        self._cursor.seek(seconds)
        self._pending_frames = []
        self._last_frame = None
        self._accumulator.invalidate()
        return {"position": seconds, "frame": None, "car": {}}

    def seek(self, seconds):
        if self._future is not None and not self._future.done():
            return False
        self.clock.playing = False
        accepted = self._submit(self._seek, seconds)
        if accepted:
            self.clock.seek(seconds)
        return accepted

    def _step(self, to_seconds):
        # Non-destructive 256-frame lookahead: when a batch crosses the
        # requested instant, retain ALL future packets for the next tick.
        # This is essential for dense F1 UDP streams and duplicate timestamps.
        last = self._last_frame
        consumed = 0
        fetched = 0
        eof = False
        while fetched < 4:
            if self._pending_frames:
                rows = self._pending_frames
                self._pending_frames = []
            else:
                rows = self._cursor.next_batch(256)
                fetched += 1
            if not rows:
                eof = True
                break
            for index, frame in enumerate(rows):
                if frame.capture_seconds > to_seconds:
                    self._pending_frames = list(rows[index:])
                    self._last_frame = last
                    return {"position": to_seconds, "frame": last,
                            "consumed": consumed, "end": False,
                            "car": self._car_at(to_seconds)}
                self._accumulator.ingest(frame.packet, now=frame.capture_seconds)
                last = frame
                consumed += 1
        self._last_frame = last
        return {"position": to_seconds, "frame": last,
                "consumed": consumed, "end": eof or (
                    to_seconds >= self.duration_seconds
                    and not self._pending_frames),
                "car": self._car_at(to_seconds)}

    def _car_at(self, seconds):
        # The LIVE accumulator's virtual monotonic clock is driven only by
        # capture offsets. It resets on seek/session UID, and TTL prevents
        # displaying old data as current. This is measured RAW, not an
        # FLBK-cleaned or game-clock reconstruction.
        return project_live(self._accumulator.snapshot(now=seconds))["car"]

    def tick(self, dt):
        if not self.clock.playing:
            return False
        if self._future is not None and not self._future.done():
            return False
        if dt < 0:
            raise ValueError("Invalid elapsed")
        target = min(self.duration_seconds, self.clock.advance(dt))
        return self._submit(self._step, target)

    def poll(self):
        task = self._future
        if task is None or not task.done():
            return None
        self._future = None
        return task.result()

    def close(self):
        if self._closed:
            return
        self._closed = True
        self.clock.playing = False
        # The cursor must be closed on the same thread that owns SQLite IO.
        self._executor.submit(self._cursor.close)
        self._executor.shutdown(wait=False, cancel_futures=False)
