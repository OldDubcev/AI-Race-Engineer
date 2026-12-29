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
from engineer_voice import LocalRadioVoice
from engineer_radio_archive import RadioCapture, read_journal
from live_protocol_090 import LiveAccumulator090
from live_race_context import LiveRaceContext
from live_setup_advisor import LiveSetupCore, LiveSetupWorker, PACKETS, practice_owner, decision_for
from local_engineer_ai import Selection, WAIT_SECONDS, permitted_checks
from production_live_090 import ProductionLive090
from replay_stream_090 import _verified_packet
from ui.live_screens_090 import LiveScreens090

PROFILE = "offline-practice-qa"
TICK = .25
MAX_CAPTURE_SECONDS = 24 * 3600


class DecisionProbe:
    """Clock-driven, structured model output; no actual inference."""
    activity = "Simulated local AI assessment"

    def __init__(self, mode, clock):
        self.mode, self.clock = mode, clock
        self.decision=None

    def offer(self, decision):
        self.decision=decision

    def resolve(self, token):
        if self.decision is None or self.decision.token!=token:
            return Selection()
        age = self.clock.monotonic() - token[-2]
        latency = 3.078 if self.mode == "ready" else float("inf")
        if age < min(latency, WAIT_SECONDS):
            return Selection(pending=True)
        if latency < WAIT_SECONDS:
            hypotheses=self.decision.context.get("analysis_hypotheses",())
            if hypotheses:
                from local_engineer_ai import EngineeringAssessment
                h=hypotheses[0]
                direct=h["directional_allowed"]
                row=EngineeringAssessment(h["id"],"directional_trial" if direct else "inspect",
                    tuple(e["id"] for e in h["evidence"]),h["alternatives"][0]["id"],
                    h["parameter"] if direct else None,h["direction"] if direct else None,h["test_id"])
                return Selection(assisted=True,analysis=row)
            i=min(1,len(self.decision.choices)-1)
            checks=permitted_checks(self.decision.choices[i]["code"])
            return Selection(index=i, assisted=True,check=checks[0])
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
        if self.ai is not None:
            self.ai.offer(decision_for(self._latest))


class QAContext(LiveRaceContext):
    def reset(self, reason="unavailable"):
        if reason == "host-error":
            raise AssertionError("LIVE UI dispatch failed during replay")
        super().reset(reason)


class VoiceProbe:
    """Virtual timing of synth/play with production voice predicates.

    Does not invoke a real voice or audio device. A queue submission alone
    is never counted as even a simulated playback acknowledgement.
    """
    def __init__(self,clock):
        self.clock=clock
        self.submitted={}
        self.delivery={}
        self.waiting={}
        self._setup_validators={}
        self._values=None

    def submit(self,entry,validator=None):
        key=(entry.profile_key,entry.session_key,entry.sequence)
        if entry.code!="SETUP_CHECK":
            return True
        if self.delivery.get(key) in ("queued","started","played","uncertain"):
            return False
        if not callable(validator) or validator() is not True:
            return False
        self._setup_validators[key]=validator
        if not LocalRadioVoice._valid(self,entry,self.clock.now,active=True):
            self._setup_validators.pop(key,None)
            return False
        self.submitted[key]=entry
        self.delivery[key]="queued"
        self.waiting[key]=(entry,self.clock.now+.5)
        return True

    def setup_delivery(self,entry):
        return self.delivery.get((entry.profile_key,entry.session_key,entry.sequence))

    def refresh(self,facts):
        self._values={f.channel:f.value for f in facts}
        now=self.clock.now
        for key,(entry,at) in list(self.waiting.items()):
            status=self.delivery[key]
            if not LocalRadioVoice._valid(self,entry,entry.created_at if status=="started" else now,active=True):
                self.delivery[key]="uncertain" if status=="started" else "dropped"
                del self.waiting[key]
                self._setup_validators.pop(key,None)
            elif now>=at:
                if status=="started":
                    self.delivery[key]="played"
                    del self.waiting[key]
                    self._setup_validators.pop(key,None)
                elif LocalRadioVoice._valid(self,entry,now):
                    self.delivery[key]="started"
                    self.waiting[key]=(entry,now+3.)

    def cancel_pending(self):
        for key in self.waiting:
            self.delivery[key]="uncertain" if self.delivery[key]=="started" else "dropped"
        self.waiting.clear()
        self._setup_validators.clear()


def replay(path, *, ai_mode="timeout"):
    if ai_mode not in ("off", "ready", "timeout"):
        raise ValueError("Unsupported simulated AI mode")
    clock = SimpleNamespace(now=0.)
    clock.monotonic = lambda: clock.now
    acc = LiveAccumulator090()
    worker = SynchronousSetup(ai_mode, clock)
    capture = RadioCapture(PROFILE)
    voice = VoiceProbe(clock)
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
    by_sequence={key[-1]:status for key,status in voice.delivery.items()}
    generated = [{"t": round(row.capture_seconds, 2), "lap": row.lap,
                  "code": row.code, "text": row.text,
                  "simulated_ai_assisted": any(code in row.evidence for code in ("local_ai_selection","local_ai_analysis")),
                  "simulated_delivery":by_sequence.get(row.sequence)}
                 for row in journal]
    return {
        "packets": sum(counts.values()), "duration_s": round(last, 2),
        "flashbacks_recognized": acc.flashback_count,
        "max_processed_laps_current_setup": max_completed,
        "last_window_strict": list(latest_quality),
        "original_radio_counts": dict(Counter(row.code for row in original.get("entries", ()))),
        "generated_radio_counts": dict(Counter(row["code"] for row in generated)),
        "analytical_voice_submissions": len(voice.submitted),
        "simulated_playback_confirmed": sum(v=="played" for v in voice.delivery.values()),
        "simulated_delivery_states": dict(Counter(voice.delivery.values())),
        "simulated_ai_mode": ai_mode, "physical_audio_tested": False,
        "messages": generated,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", help="Explicit local closed practice SQLite")
    parser.add_argument("--ai", choices=("off", "ready", "timeout"), default="timeout",
                        help="Simulated AI outcome (ready: 3078 ms); no actual model loaded")
    args = parser.parse_args()
    print(json.dumps(replay(args.recording, ai_mode=args.ai), ensure_ascii=False, indent=2))
