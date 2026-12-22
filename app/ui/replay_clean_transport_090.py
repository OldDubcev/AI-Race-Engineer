"""G3-C4: read-only Flashback-cleaned game-time replay transport.

Only retained reference IDs from a verified clean index are replayed.
A single worker owns SQLite; UI may only poll resulting models.
"""
from bisect import bisect_left, bisect_right
from concurrent.futures import ThreadPoolExecutor
from math import isfinite
from time import perf_counter

from aero_telemetry_090 import AeroTransitionTracker090, decode_active_aero_2026
from live_presenters_090 import project_live
from live_protocol_090 import LiveAccumulator090
from replay_index_cache_090 import load_clean_index_cached_090
from replay_traces_090 import sample_indices_090, decode_trace_090
from replay_events_090 import build_clean_event_markers_090
from replay_session_context_090 import select_context_refs_090, decode_context_090
from replay_stream_090 import ReplayPacketCursor090, ReplayPlaybackClock090, ReplayTimelineError090


class CleanReplayTransport090:
    def __init__(self, path, *, profile_id, authorize):
        self.cursor = ReplayPacketCursor090(path, profile_id=profile_id, authorize=authorize)
        self._path, self._profile_id, self._authorize = path, profile_id, authorize
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ARE-G3-clean")
        self.future = None
        self.closed = False
        self.clock = ReplayPlaybackClock090()
        self.duration_seconds = 0.0
        self.packet_count = 0
        self.refs = ()
        self.times = ()
        self.first = 0.0
        self.index = 0
        self.last = None
        self.previous_sequence = None
        self.acc = LiveAccumulator090(stale_seconds=2.0, field_ttl=3.0)
        self.aero = None
        self.aero_tracker = AeroTransitionTracker090()
        self.seek_partial = False
        self.event_markers = None
        self._chart_window = None
        self._chart_anchor = None

    def _submit(self, task, *args):
        if self.closed:
            raise RuntimeError("Replay closed")
        # A completed Future is still unconsumed until poll() clears it.
        # Never overwrite an owner-heartbeat result with a rapid seek.
        if self.future is not None:
            return False
        self.future = self.executor.submit(task, *args)
        return True

    def start(self):
        return self._submit(self._open)

    def _open(self):
        # G3.1: strictly monotonic elapsed measurements. No profiler output
        # is written into user SQLite or global logs, and no content is sent
        # off-device. This baseline guides evidence-based cache decisions.
        t0 = perf_counter()
        # Opening the actual SQLite and checking its profile comes before any
        # untrusted cache access; a cache hit is never an ownership bypass.
        self.cursor.open()
        t_cursor = perf_counter()
        result, cache_status = load_clean_index_cached_090(
            self._path, profile_id=self._profile_id,
            authorize=self._authorize, cursor=self.cursor)
        t_index = perf_counter()
        if result.unresolved_flashback or result.unresolved_restart or not result.references:
            raise ReplayTimelineError090("Clean Replay cannot be verified")
        # Decode a bounded trusted identity snapshot before rendering event
        # details. Missing #4 yields explicit car indices, never fake names.
        context_refs = select_context_refs_090(result.references)
        context_frames = (self.cursor.read_sequences([r.sequence for r in context_refs])
                          if context_refs else ())
        self.session_context = decode_context_090(context_refs, context_frames)
        uid = self.session_context["session_uid"]
        race_uid = (bytes.fromhex(uid) if uid and
                    self.session_context["session_type_id"] in (15, 16, 17) else None)
        self.event_markers = build_clean_event_markers_090(
            result, self.cursor,
            participants=self.session_context.get("participant_names", {}),
            race_session_uid=race_uid)
        t_events = perf_counter()
        self.refs = result.references
        self.times = self.refs.game_times
        self.first = self.times[0]
        self.duration_seconds = self.times[-1] - self.first
        self.packet_count = len(self.refs)
        # Populate the first verified 12-second chart viewport on the SAME
        # worker. The original source and G3.1 cached index remain untouched.
        initial_trace = self._trace_at(0.0)
        radio_journal = self.cursor.read_radio_journal()
        t_done = perf_counter()
        timings = {
            "index_ms": (t_index - t_cursor) * 1000.0,
            "cursor_ms": (t_cursor - t0) * 1000.0,
            "events_ms": (t_events - t_index) * 1000.0,
            "setup_ms": (t_done - t_events) * 1000.0,
            "total_ms": (t_done - t0) * 1000.0,
        }
        return {"duration": self.duration_seconds, "count": self.packet_count,
                "mode": "clean", "flashbacks": result.flashback_count,
                "restarts": result.game_clock_restarts,
                "event_messages": len(self.event_markers.markers),
                "event_catalog": self.event_markers,
                "session_context": self.session_context,
                "radio_journal": radio_journal,
                "trace": initial_trace,
                "game_origin": self.first,
                "load_timings_ms": timings,
                "cache_status": cache_status}

    def _clear(self):
        self.acc.invalidate()
        self.aero = None
        self.aero_tracker.reset()
        self.last = None
        self.previous_sequence = None
        self.seek_partial = False

    def _frames(self, start, end):
        selected = self.refs[start:end]
        ids = [r.sequence for r in selected]
        frames = self.cursor.read_sequences(ids)
        for frame, expected in zip(frames, selected):
            if (frame.sequence != expected.sequence or
                    frame.capture_seconds != expected.capture_seconds or
                    frame.packet[6] != expected.packet_id):
                raise ReplayTimelineError090("Replay archive differs from clean index")
        return frames

    def _ingest(self, frame):
        # The clean index intentionally joins two disjoint original RAW
        # branches around each FLBK. That seam is NOT a driver button
        # action and must never generate a fake Active Aero edge or
        # carry cached data across an abandoned chronology.
        if (self.previous_sequence is not None
                and frame.sequence != self.previous_sequence + 1):
            self.acc.invalidate()
            self.aero = None
            self.aero_tracker.reset()
        self.previous_sequence = frame.sequence
        sample = decode_active_aero_2026(
            frame.packet, capture_seconds=frame.capture_seconds)
        transition = None
        if sample is not None:
            transition = self.aero_tracker.observe(sample)
            self.aero = sample
        self.acc.ingest(frame.packet, now=frame.capture_seconds)
        self.last = frame
        return transition

    def _trace_at(self, seconds):
        """All trace sampling stays on the authorized Replay SQLite worker."""
        if (self._chart_anchor is not None
                and abs(seconds - self._chart_anchor) < 2.0):
            return self._chart_window
        start, end, selected = sample_indices_090(
            self.times, self.refs._ids, origin=self.first,
            seconds=seconds, duration=self.duration_seconds)
        references = tuple(self.refs[i] for i in selected)
        frames = (self.cursor.read_sequences([r.sequence for r in references])
                  if references else ())
        # Since the clean index retains all valid RAW packet IDs, a gap in
        # retained sequence numbers proves an erased branch or other missing
        # provenance. Never connect chart lines across that boundary.
        seams = tuple(
            pos > 0 and
            references[pos].sequence - references[pos-1].sequence >
            selected[pos] - selected[pos-1]
            for pos in range(len(references)))
        chart = decode_trace_090(references, frames,
                                 origin=self.first, start=start, end=end,
                                 seams=seams)
        self._chart_anchor = seconds
        self._chart_window = chart
        return chart

    def _view(self, seconds, transitions=(), consumed=0):
        capture = self.last.capture_seconds if self.last else 0.0
        car = project_live(self.acc.snapshot(now=capture))["car"]
        aero = None
        if self.aero is not None and self.last is not None:
            if 0 <= capture - self.aero.capture_seconds < 3:
                aero = {"mode": self.aero.mode,
                        "available": self.aero.available,
                        "activation_distance_m": self.aero.activation_distance_m}
        chart = self._trace_at(seconds)
        return {"position": seconds, "frame": self.last, "car": car,
                "trace": chart,
                "aero": aero, "aero_transitions": tuple(transitions),
                "consumed": consumed, "mode": "clean",
                "seek_partial": self.seek_partial,
                "events": self.event_markers.recent(seconds) if self.event_markers else (),
                "end": self.index >= len(self.refs) and
                seconds >= self.duration_seconds}

    def _seek(self, seconds):
        self._clear()
        at = self.first + seconds
        stop = bisect_right(self.times, at)
        start = bisect_left(self.times, at - 2)
        # Large real race UDP bursts can exceed 2,048 packets per 2-second
        # seek window. Keep the LAST 2,048 verified packets rather than
        # fail or read an unbounded interval. Missing earlier fields are
        # naturally absent, and the UI discloses the truncated history.
        self.seek_partial = stop - start > 2048
        start = max(start, stop - 2048)
        for i in range(start, stop, 256):
            for frame in self._frames(i, min(i + 256, stop)):
                self._ingest(frame)
        self.index = stop
        self.aero_tracker.reset()  # seek itself cannot generate an aero edge
        return self._view(seconds)

    def seek(self, seconds):
        if (type(seconds) not in (int, float) or not isfinite(seconds)
                or seconds < 0 or seconds > self.duration_seconds):
            raise ValueError("Invalid game-time seek")
        if self.future is not None:
            return False
        ok = self._submit(self._seek, seconds)
        if ok:
            self.clock.playing = False
            self.clock.seek(seconds)
        return ok

    def _step(self, target):
        end = bisect_right(self.times, self.first + target)
        stop = min(end, self.index + 1024)
        switches = []
        n = 0
        for i in range(self.index, stop, 256):
            for frame in self._frames(i, min(i + 256, stop)):
                switch = self._ingest(frame)
                if switch is not None:
                    switches.append(switch)
                n += 1
        self.index = stop
        shown = self.times[stop-1] - self.first if stop < end and stop else target
        return self._view(shown, switches, n)

    def tick(self, dt):
        if not self.clock.playing:
            return False
        if type(dt) not in (int, float) or not isfinite(dt) or dt < 0:
            raise ValueError("Invalid elapsed real time")
        if self.future is not None:
            return False
        return self._submit(self._step,
                            min(self.duration_seconds, self.clock.advance(dt)))

    def poll(self):
        if self.future is None or not self.future.done():
            return None
        future, self.future = self.future, None
        return future.result()

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.clock.playing = False
        self._close_future = self.executor.submit(self.cursor.close)
        self.executor.shutdown(wait=False, cancel_futures=False)

    def wait_closed(self, timeout=None):
        """For deterministic shutdown gates/tests only, never on a Tk callback."""
        future = getattr(self, "_close_future", None)
        if future is not None:
            future.result(timeout=timeout)

