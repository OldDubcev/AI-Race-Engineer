"""G3-B nonblocking Replay transport; capture timeline only (not Flashback-clean).

SQLite reads/seek/decompression run exclusively on a dedicated worker thread.
The GUI may only poll completed futures. No UDP receiver, SQLite writes,
profile selection or fake game-time telemetry is created by this module.
"""
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from replay_stream_090 import ReplayPacketCursor090, ReplayPlaybackClock090


class ReplayTransport090:
    def __init__(self, path, *, profile_id, authorize):
        self._cursor = ReplayPacketCursor090(path, profile_id=profile_id,
                                             authorize=authorize)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ARE-G3-transport")
        self._pending_frame = None
        self._future = None
        self._closed = False
        self.clock = ReplayPlaybackClock090()
        self.duration_seconds = 0.0
        self.packet_count = 0
        self._last_frame = None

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
        self._pending_frame = None
        self._last_frame = None
        return {"position": seconds, "frame": None}

    def seek(self, seconds):
        self.clock.playing = False
        self.clock.seek(seconds)
        return self._submit(self._seek, seconds)

    def _step(self, to_seconds):
        # Seek/order is defined by source capture time, not F1 session clock.
        last = self._last_frame
        batch_count = 0
        consumed = 0
        while batch_count < 4:
            if self._pending_frame is not None:
                rows = (self._pending_frame,)
                self._pending_frame = None
            else:
                rows = self._cursor.next_batch(256)
                batch_count += 1
            if not rows:
                break
            for index, frame in enumerate(rows):
                if frame.capture_seconds > to_seconds:
                    # Preserve the first future frame, not the entire batch.
                    # Remaining frames require a fresh cursor read, so rewind
                    # to this frame without scanning the full recording.
                    self._cursor.seek(frame.capture_seconds)
                    self._pending_frame = None
                    return {"position": to_seconds, "frame": last,
                            "consumed": consumed, "end": False}
                last = frame
                consumed += 1
        self._last_frame = last
        return {"position": to_seconds, "frame": last,
                "consumed": consumed, "end": to_seconds >= self.duration_seconds}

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
