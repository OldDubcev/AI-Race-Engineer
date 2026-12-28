"""Private accelerated QA of a closed F1 25 practice SQLite recording.

Uses original compressed RAW packets, LIVE decoder/core, production fact and
setup gates, actual UI radio dispatcher and RAM journal. The worker is driven
synchronously on a capture clock; inference and audio delivery are probes,
not real Qwen/Ruslan, UDP timing, queue pressure or physical Windows audio.
No upload, source writes, game socket, real inference or sound playback.
"""
import argparse
from collections import Counter, deque
from contextlib import closing
import json
import math
from pathlib import Path
import sqlite3
import sys
from threading import Lock
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from engineer_conversation import EngineerConversation
from engineer_radio_archive import RadioCapture, read_journal
from live_protocol_090 import LiveAccumulator090
from live_race_context import LiveRaceContext
from live_setup_advisor import LiveSetupCore, LiveSetupWorker, PACKETS, practice_owner
from local_engineer_ai import Selection, WAIT_SECONDS
from production_live_090 import ProductionLive090
from replay_stream_090 import _verified_packet
from ui.live_screens_090 import LiveScreens090

PROFILE = "offline-practice-qa"
TICK = .25
MAX_CAPTURE_SECONDS = 24 * 3600


class DecisionProbe:
    """Clock-driven choice/timeout, using the real worker's selection gate."""
    activity = "Simulated local AI decision"

    def __init__(self, mode, clock):
        self.mode, self.clock = mode, clock

    def resolve(self, token):
        age = self.clock.monotonic() - token[-2]
        latency = 2.062 if self.mode == "ready" else float("inf")
        if age < min(latency, WAIT_SECONDS):
            return Selection(pending=True)
        if latency < WAIT_SECONDS:
            return Selection(index=1, assisted=True)
        return Selection()


class SynchronousSetup:
    """Same core as LIVE, no worker scheduling or real model."""
    latest = LiveSetupWorker.latest

    def __init__(self, mode, clock):
        self.core = LiveSetupCore()
        self.ai = None if mode == "off" else DecisionProbe(mode, clock)
        self._lock = Lock()
        self._latest = self._owner = None
        self._timeline = None
        self._rewind_count = self._ordinal = 0

    def ingest(self, packet, t, snap):
        owner = practice_owner(snap, PROFILE)
        if owner is None:
            self._owner = None
            self._latest = None
            return
        if owner != self.core.owner:
            rewind = tuple((ordinal, target) for ordinal, target in snap.setup_rewinds
                           if ordinal > self._ordinal)
            native = (self.core.owner is not None and owner[:3] == self.core.owner[:3]
                      and snap.setup_timeline_epoch == self._timeline
                      and snap.flashback_count > self._rewind_count
                      and len(rewind) == snap.flashback_count - self._rewind_count
                      and all(n == self._ordinal + i and math.isfinite(target) and target >= 0
                              for i, (n, target) in enumerate(rewind, 1)))
            if native:
                self.core.rewind(owner, min(target for _, target in rewind))
            else:
                self.core.reset(owner, invalidate=True)
        self._owner = owner
        self._timeline = snap.setup_timeline_epoch
        self._rewind_count = snap.flashback_count
        self._ordinal = snap.setup_rewinds[-1][0] if snap.setup_rewinds else 0
        self.core.ingest(packet, t, owner)

    def sample(self, snap):
        self._owner = practice_owner(snap, PROFILE)
        self._latest = self.core.state() if self._owner == self.core.owner else None


class QAContext(LiveRaceContext):
    def reset(self, reason="unavailable"):
        if reason == "host-error":
            raise AssertionError("LIVE UI dispatch failed during replay")
        super().reset(reason)


class VoiceProbe:
    """Counts unique validated queue submissions, not physical playback."""
    def __init__(self):
        self.submitted = {}

    def submit(self, entry, validator=None):
        if validator is not None and validator() is not True:
            return False
        self.submitted[(entry.session_key, entry.sequence)] = entry
        return True

    def setup_delivery(self, entry):
        return "played" if (entry.session_key, entry.sequence) in self.submitted else None

    def refresh(self, facts):
        pass

    def cancel_pending(self):
        pass


def replay(path, *, ai_mode="timeout"):
    if ai_mode not in ("off", "ready", "timeout"):
        raise ValueError("Unsupported simulated AI mode")
    clock = SimpleNamespace(now=0.)
    clock.monotonic = lambda: clock.now
    acc = LiveAccumulator090()
    worker = SynchronousSetup(ai_mode, clock)
    capture = RadioCapture(PROFILE)
    voice = VoiceProbe()
    identity = SimpleNamespace(profile_id=PROFILE)
    ctx = SimpleNamespace(identity=identity, store=SimpleNamespace(active=lambda: identity),
                          is_recording=lambda: False)
    service = ProductionLive090(context=ctx, ai_factory=lambda: None)
    service.receiver = SimpleNamespace(latest=lambda: acc.snapshot(clock.now), error=None)
    service.setup_worker = worker
    service.capture_radio = capture.submit
    host = LiveScreens090.__new__(LiveScreens090)
    host.service, host.simulation, host._closed = service, False, False
    host._radio, host._race_context, host._voice = EngineerConversation(), QAContext(), voice
    host._setup_announced, host._setup_pending = deque(maxlen=128), None
    host._voice_owner, host._timer = None, None
    host._engineer_views, host._widgets = [], []
    host.interval_ms = int(TICK * 1000)
    host.shell = SimpleNamespace(after=lambda *args: None)

    counts = Counter()
    start_identity = None
    last, tick = 0., 0.
    max_completed = 0
    latest_quality = (0, 0)
    def poll(t):
        nonlocal max_completed, latest_quality
        clock.now = t
        worker.sample(acc.snapshot(t))
        if worker._latest is not None:
            max_completed = max(max_completed, worker._latest.completed)
            recent = worker.core._stint_laps()[-3:]
            if recent:
                latest_quality = (sum(lap.eligible for lap in recent), len(recent))
        host._tick()

    # Patch only modules needing the virtual clock; no process-wide time warp.
    with (closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db,
          patch("production_live_090.time", clock),
          patch("ui.live_screens_090.time", clock)):
        for t, blob in db.execute("SELECT t,b FROM packets ORDER BY rowid"):
            if not isinstance(t, (int, float)) or not math.isfinite(t) or not last <= t <= MAX_CAPTURE_SECONDS:
                raise ValueError("Invalid capture chronology")
            while tick < t:
                poll(tick)
                tick += TICK
            packet = _verified_packet(blob)
            raw_owner = (packet[7:15], packet[27])
            if start_identity is None:
                start_identity = raw_owner
                capture.begin(*raw_owner, 0.)
            elif raw_owner != start_identity:
                raise ValueError("Expected a single owned recording")
            counts[packet[6]] += 1
            accepted = acc.ingest(packet, t)
            if accepted and packet[6] in PACKETS:
                worker.ingest(packet, t, acc.snapshot(t))
            last = t
        if not counts:
            raise ValueError("Recording is empty")
        poll(last)
        journal = capture.seal(last)
        original = read_journal(db, last)
    generated = [{"t": round(row.capture_seconds, 2), "lap": row.lap,
                  "code": row.code, "text": row.text,
                  "simulated_ai_assisted": "local_ai_selection" in row.evidence}
                 for row in journal]
    return {
        "packets": sum(counts.values()), "duration_s": round(last, 2),
        "flashbacks_recognized": acc.flashback_count,
        "max_processed_laps_current_setup": max_completed,
        "last_window_strict": list(latest_quality),
        "original_radio_counts": dict(Counter(row.code for row in original.get("entries", ()))),
        "generated_radio_counts": dict(Counter(row["code"] for row in generated)),
        "analytical_voice_submissions": sum(e.code == "SETUP_CHECK" for e in voice.submitted.values()),
        "simulated_ai_mode": ai_mode, "physical_audio_tested": False,
        "messages": generated,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", help="Explicit local closed practice SQLite")
    parser.add_argument("--ai", choices=("off", "ready", "timeout"), default="timeout",
                        help="Simulated AI outcome; no actual model loaded")
    args = parser.parse_args()
    print(json.dumps(replay(args.recording, ai_mode=args.ai), ensure_ascii=False, indent=2))
