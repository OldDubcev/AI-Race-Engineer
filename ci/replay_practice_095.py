"""Private accelerated QA of a closed F1 25 practice SQLite recording.

Uses original compressed RAW packets, LIVE decoder/core, production fact and
setup gates, actual UI radio dispatcher and RAM journal. The worker is driven
synchronously on a capture clock; simulated inference is explicitly labelled.
Optional installed mode uses actual pinned loopback Qwen and measured latency.
Audio delivery is a probe, not physical Ruslan, queue pressure or UDP timing.
No upload, source writes, game socket or sound playback. Real inference is
only requested explicitly from the verified installed local model.
"""
import argparse
from collections import Counter, deque
from contextlib import closing
import json
import math
from pathlib import Path
import sqlite3
import sys
import struct
import time as wall_time
import http.client
from threading import Lock
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from engineer_conversation import EngineerConversation
from engineer_voice import LocalRadioVoice
from engineer_radio_archive import RadioCapture, read_journal
from live_protocol_090 import LiveAccumulator090, decode_packet
from live_race_context import LiveRaceContext
from live_setup_advisor import LiveSetupCore, LiveSetupWorker, PACKETS, practice_owner, decision_for
from local_engineer_ai import (Selection, WAIT_SECONDS, DECISION_TIMEOUT, permitted_checks,
    practice_reviews, OllamaBackend, Assessment, validate_practice, validate_engineering)
from production_live_090 import ProductionLive090
from setup_qualifying_briefing import snapshot_memory, target_stage
from weekend_engineering import from_live_weekend
from replay_stream_090 import _verified_packet
from ui.live_screens_090 import LiveScreens090
from practice_behavior_trace_095 import BehaviorTrace, lap_record, hypothesis_record, plan_record

PROFILE = "offline-practice-qa"
TICK = .25
MAX_CAPTURE_SECONDS = 24 * 3600
DEFAULT_SIMULATED_LATENCY_S = 3.078


class DecisionProbe:
    """Clock-driven, structured model output; no actual inference."""
    activity = "Simulated local AI assessment"

    def __init__(self, mode, clock, simulated_latency_s=DEFAULT_SIMULATED_LATENCY_S):
        if not math.isfinite(simulated_latency_s) or not 0 <= simulated_latency_s < WAIT_SECONDS:
            raise ValueError("Simulated latency must be finite, nonnegative and below the protection deadline")
        self.mode, self.clock = mode, clock
        self.simulated_latency_s = simulated_latency_s
        self.decision=None
        self.offered_at=0.
        self.practice_offered=0

    def offer(self, decision):
        if decision is not None and self.decision is not None and decision.token==self.decision.token:
            return
        self.decision=decision
        self.offered_at=self.clock.monotonic()
        if decision is not None and decision.context.get("practice_hypotheses"):
            self.practice_offered+=1

    def decision_phase(self, token):
        if self.decision is None or self.decision.token!=token:
            return "not_offered"
        if self.clock.monotonic()-self.offered_at>=WAIT_SECONDS:
            return "timeout"
        return "accepted" if self.resolve(token).assisted else "pending"

    def resolve(self, token):
        if self.decision is None or self.decision.token!=token:
            return Selection()
        age = self.clock.monotonic() - self.offered_at
        latency = self.simulated_latency_s if self.mode == "ready" else float("inf")
        if age < min(latency, WAIT_SECONDS):
            return Selection(pending=True)
        if latency < WAIT_SECONDS:
            practice=self.decision.context.get("practice_hypotheses",())
            if practice:
                rows=tuple(practice_reviews(practice).values())
                # Controlled deterministic probe, not a claim about what Qwen
                # would choose. Prefer an admitted experiment, then baseline.
                preference=("directional_trial","sensitivity_trial","controlled_baseline","insufficient")
                row=min(rows,key=lambda v:preference.index(v.status))
                return Selection(assisted=True,analysis=row)
            hypotheses=self.decision.context.get("analysis_hypotheses",())
            if hypotheses:
                from local_engineer_ai import engineering_reviews
                rows=engineering_reviews(hypotheses)
                row=next((v for v in rows.values() if v.status=="directional_trial"), None)
                row=row or next((v for v in rows.values() if v.status=="inspect"), None)
                if row is None:
                    return Selection()
                return Selection(assisted=True,analysis=row)
            i=min(1,len(self.decision.choices)-1)
            checks=permitted_checks(self.decision.choices[i]["code"])
            return Selection(index=i, assisted=True,check=checks[0])
        return Selection()


class MeasuredDecisionProbe:
    """Use the actual pinned local model; replay its measured availability.

    Inference executes synchronously on the host and becomes visible on the
    capture clock after measured wall latency. This is NOT a concurrency,
    network queue, GPU or physical radio timing qualification.
    """
    activity = "Actual local model; measured inference, simulated capture clock"

    def __init__(self, clock, backend):
        self.clock, self.backend = clock, backend
        self.decision = None
        self.offered_at = 0.
        self.practice_offered = 0
        self.requests = []
        self._result = Selection()
        self._phase = "not_offered"
        self._latency = 0.
        if backend.model_status() != "installed":
            raise RuntimeError("Pinned local Qwen3 model is not installed/accessible")
        backend.warmup()

    def offer(self, decision):
        if self.decision is not None and decision is not None and self.decision.token == decision.token:
            return
        self.decision = decision
        self.offered_at = self.clock.monotonic()
        self._result, self._phase, self._latency = Selection(), "not_offered", 0.
        if decision is None:
            return
        practice = decision.context.get("practice_hypotheses", ())
        deep = decision.context.get("analysis_hypotheses", ())
        self.practice_offered += bool(practice)
        outcome = "runtime_error"
        attempted = response_received = False
        start = wall_time.perf_counter()
        try:
            if self.backend.model_status() != "installed":
                raise OSError("Pinned local model unavailable")
            attempted = True
            result = self.backend.choose(decision, timeout=DECISION_TIMEOUT)
            response_received = True
            if practice:
                r = validate_practice(result, practice)
                selection = Selection(assisted=True, analysis=r)
            elif deep:
                r = validate_engineering(result, deep)
                selection = Selection(assisted=True, analysis=r)
            else:
                index = result.index if isinstance(result, Assessment) else result
                check = result.check if isinstance(result, Assessment) else "none"
                if (type(index) is not int or not 0 <= index < len(decision.choices)
                        or check not in permitted_checks(decision.choices[index]["code"])):
                    raise ValueError("Invalid choice")
                selection = Selection(index=index, assisted=True, check=check)
            outcome = "accepted"
            self._result = selection
        except TimeoutError:
            outcome = "timeout"
        except (ValueError, TypeError, KeyError):
            outcome = "rejected"
        except (OSError, RuntimeError, http.client.HTTPException):
            outcome = "runtime_error"
        self._latency = wall_time.perf_counter() - start
        if self._latency >= WAIT_SECONDS:
            outcome, self._result = "expired", Selection()
        self._phase = outcome
        self.requests.append({"offered_at": round(self.offered_at, 3),
            "topic": "practice" if practice else "engineering" if deep else "observation",
            "hypotheses": [h.get("parameter") for h in practice or deep],
            "backend_outcome": outcome, "inference_attempted": attempted,
            "model_response_received": response_received,
            "latency_s": round(self._latency, 3),
            "selected_status": getattr(self._result.analysis, "status", None),
            "model_timing_ms": list(getattr(self.backend, "last_timing", ())) if attempted else [],
            "model_counts": list(getattr(self.backend, "last_counts", ())) if attempted else []})

    def decision_phase(self, token):
        if self.decision is None or self.decision.token != token:
            return "not_offered"
        if self.clock.monotonic() - self.offered_at < min(self._latency, WAIT_SECONDS):
            return "pending"
        return self._phase

    def resolve(self, token):
        phase = self.decision_phase(token)
        return self._result if phase == "accepted" else Selection(pending=phase == "pending")


class SynchronousSetup:
    """Same core as LIVE, without concurrent worker scheduling."""
    latest = LiveSetupWorker.latest

    def __init__(self, mode, clock, trace=None, backend=None, core=None, simulated_latency_s=DEFAULT_SIMULATED_LATENCY_S):
        self.core = core if core is not None else LiveSetupCore()
        self._weekend_snapshot = snapshot_memory(self.core)
        self.trace = trace
        self.ai = (None if mode == "off" else MeasuredDecisionProbe(clock, backend)
                   if mode == "installed" else DecisionProbe(mode, clock, simulated_latency_s))
        self._lock = Lock()
        self._latest = self._owner = None
        self._timeline = None
        self._rewind_count = self._ordinal = 0
        self._decision=None
        self._practice_committed=self._practice_fallback=0
        self.transitions=[]
        self._plan_marker=None
        self._previous_review=self._previous_advice=self._previous_context=None
        self._previous_trials=()
        self._previous_plan=None
        self.core.defer_practice_reviews=self.ai is not None

    def ingest(self, packet, t, snap, *, confirmed_setup_change=False):
        owner = practice_owner(snap, PROFILE)
        if owner is None:
            self._owner = None
            self._latest = None
            self._decision=None
            if self.ai is not None:
                self.ai.offer(None)
            return
        if owner != self.core.owner:
            previous = self.core.owner
            if previous is not None and (previous[0]!=owner[0] or previous[2]!=owner[2] or previous[1]==owner[1]):
                self._weekend_snapshot=None
            rewind = tuple((ordinal, target) for ordinal, target in snap.setup_rewinds
                           if ordinal > self._ordinal)
            native = (self.core.owner is not None and owner[:3] == self.core.owner[:3]
                      and snap.setup_timeline_epoch == self._timeline
                      and snap.flashback_count > self._rewind_count
                      and len(rewind) == snap.flashback_count - self._rewind_count
                      and all(n == self._ordinal + i and math.isfinite(target) and target >= 0
                              for i, (n, target) in enumerate(rewind, 1)))
            if native:
                target = min(target for _, target in rewind)
                if self.trace is not None:
                    self.trace.emit("native_rewind", t, target_game_s=target)
                self.core.rewind(owner, target)
            else:
                self.core.reset(owner, invalidate=True)
            if self.ai is not None:
                self.ai.offer(None)
            self._decision=None
            self._previous_review=self._previous_advice=self._previous_context=None
            self._previous_trials=()
            self._previous_plan=None
            self._plan_marker=None
        self._owner = owner
        self._timeline = snap.setup_timeline_epoch
        self._rewind_count = snap.flashback_count
        self._ordinal = snap.setup_rewinds[-1][0] if snap.setup_rewinds else 0
        previous = self.core.collector.laps[-1] if self.core.collector and self.core.collector.laps else None
        self.core.ingest(packet, t, owner, confirmed_setup_change=confirmed_setup_change)
        latest = self.core.collector.laps[-1] if self.core.collector and self.core.collector.laps else None
        if self.trace is not None and latest is not None and latest is not previous:
            self.trace.emit("analytical_lap_completed", t,
                game_s=self.core.last_game, evidence=lap_record(latest),
                hypotheses=[hypothesis_record(h) for h in self.core.experiment_questions],
                plan=plan_record(self.core.practice_cycle.plan))
        if self.ai is not None:
            review=self.core.current_practice_review(t)
            if review is not None:
                selection=self.ai.resolve(review.token)
                if selection.assisted:
                    applied=self.core.practice_cycle.resolve_review(review,selection.analysis,t)
                    self._practice_committed+=int(applied)
                    fallback = not applied and self.core.practice_cycle.resolve_review(review,None,t,fallback=True)
                    self._practice_fallback+=int(fallback)
                    if self.trace is not None and (applied or fallback):
                        self.trace.emit("practice_review_resolved", t, applied=applied,
                            fallback=bool(fallback), selected_status=getattr(selection.analysis,"status",None))
                elif self.ai.decision_phase(review.token) in ("timeout", "rejected", "expired", "runtime_error"):
                    fallback = self.core.practice_cycle.resolve_review(review,None,t,fallback=True)
                    self._practice_fallback+=int(fallback)
                    if self.trace is not None and fallback:
                        self.trace.emit("practice_review_resolved", t, applied=False, fallback=True,
                            phase=self.ai.decision_phase(review.token))
        self.core.sync_practice_memory()
        p=self.core.practice_cycle.plan
        marker=(p.tag,p.stage) if p is not None else None
        if marker!=self._plan_marker:
            self._plan_marker=marker
            if self.trace is not None:
                self.trace.emit("practice_plan_transition", t, plan=plan_record(p))
            if p is not None:
                self.transitions.append(dict(t=round(t,2),stage=p.stage,parameter=p.hypothesis.parameter,
                    outcome=p.outcome,confirmed=p.confirmed,model="practice_model_v3" in p.review_evidence))

    weekend_snapshot = LiveSetupWorker.weekend_snapshot

    def sample(self, snap):
        self._owner = practice_owner(snap, PROFILE)
        self._latest = self.core.state() if self._owner == self.core.owner else None
        if self._owner is not None:
            self._weekend_snapshot = snapshot_memory(self.core) if self._latest is not None else None
        if self.ai is not None:
            state=self._latest
            review=state.practice_review if state is not None else None
            plan=state.practice_plan if state is not None else None
            advice=state.advice if state is not None else None
            trials=state.trial_options if state is not None else ()
            context=state.analysis_context if state is not None else None
            changed=(review is not self._previous_review or
                     (plan is None)!=(self._previous_plan is None)
                     or (review is None and plan is None and (advice is not self._previous_advice
                         or trials!=self._previous_trials or context is not self._previous_context)))
            if plan is not None:
                self._decision=None
            elif changed:
                self._decision=decision_for(state)
            if changed and self.trace is not None and self._decision is not None:
                questions = self._decision.context.get("practice_hypotheses", ())
                if questions:
                    self.trace.emit("practice_review_offered", self.ai.clock.monotonic(),
                        options=[{k:h[k] for k in ("parameter","status","actions","directions",
                            "primary_metric","guard_metric") if k in h} for h in questions])
            self.ai.offer(self._decision)
            self._previous_review,self._previous_advice=review,advice
            self._previous_trials,self._previous_context=trials,context
            self._previous_plan=plan


def worker_snapshot(acc, now):
    """Read the exact owner-only snapshot projection on this single thread.

    The production callback uses a deep-copied LIVE snapshot because it
    crosses threads. This synchronous harness needs only these routing
    fields on every packet; full snapshots still drive the production UI
    poll. Do not bypass the accumulator or its setup confirmation gate.
    """
    status=acc.health.status(now)["state"]
    data,ages={},{}
    if status=="LIVE" and "weekend" in acc.data:
        age=now-acc.data_at["weekend"]
        if 0<=age<acc.field_ttl:
            data["weekend"]=acc.data["weekend"]
            ages["weekend"]=age
    return SimpleNamespace(status=status,session_uid=acc.uid.hex() if acc.uid else None,
        player_car_index=acc.player,data=data,data_ages=ages,generation=acc.generation,
        flashback_count=acc.flashback_count,setup_timeline_epoch=acc.setup_timeline_epoch,
        setup_rewinds=tuple(acc.setup_rewinds))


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


def replay(path, *, ai_mode="timeout", ollama_port=11434, backend=None, progress=None, core=None,
           simulated_latency_s=None):
    if ai_mode not in ("off", "ready", "timeout", "installed"):
        raise ValueError("Unsupported AI mode")
    if simulated_latency_s is not None and ai_mode != "ready":
        raise ValueError("Explicit simulated latency is only valid in ready mode")
    latency = DEFAULT_SIMULATED_LATENCY_S if simulated_latency_s is None else simulated_latency_s
    real_backend = ai_mode == "installed" and backend is None
    if real_backend:
        backend = OllamaBackend(port=ollama_port, warmup_timeout=120.)
    clock = SimpleNamespace(now=0.)
    clock.monotonic = lambda: clock.now
    acc = LiveAccumulator090()
    trace = BehaviorTrace()
    worker = SynchronousSetup(ai_mode, clock, trace=trace, backend=backend, core=core,
                              simulated_latency_s=latency)
    capture = RadioCapture(PROFILE)
    voice = VoiceProbe(clock)
    identity = SimpleNamespace(profile_id=PROFILE)
    ctx = SimpleNamespace(identity=identity, store=SimpleNamespace(active=lambda: identity),
                          is_recording=lambda: False)
    service = ProductionLive090(context=ctx, ai_factory=lambda: None)
    service.receiver = SimpleNamespace(latest=lambda: acc.snapshot(clock.now), error=None)
    service.setup_worker = worker
    def record_radio(entry):
        if capture.submit(entry):
            trace.radio(entry, acc, worker.core, clock.now)
            return True
        return False
    service.capture_radio = record_radio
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
    briefing = None
    def poll(t):
        nonlocal max_completed, latest_quality, briefing
        clock.now = t
        worker.sample(acc.snapshot(t))
        if worker._latest is not None:
            max_completed = max(max_completed, worker._latest.completed)
            recent = worker.core._stint_laps()[-3:]
            if recent:
                latest_quality = (sum(lap.eligible for lap in recent), len(recent))
        host._tick()
        # Preserve the last evidence actually available during a fresh
        # qualifying/last-practice snapshot, not an invented end-of-session.
        view=from_live_weekend(acc.snapshot(t),profile_id=PROFILE)
        if target_stage(view) is not None:
            current=service.latest_weekend_briefing()
            if current.status=="evidence":
                briefing={"t":round(t,2),"status":current.status,"text":current.text,
                          "radio":current.radio,"evidence":list(current.evidence)}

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
            if packet[6] == 2:
                decoded = decode_packet(packet)
                if decoded is not None:
                    trace.observe_lapdata(decoded[3], t, struct.unpack_from("<f", packet, 15)[0])
            elif packet[6] == 3 and packet[29:33] == b"FLBK":
                trace.emit("raw_flashback", t, target_game_s=struct.unpack_from("<f", packet, 37)[0])
            accepted = acc.ingest(packet, t)
            if accepted and packet[6] in PACKETS:
                worker.ingest(packet, t, worker_snapshot(acc,t), confirmed_setup_change=acc.last_confirmed_setup_change)
            last = t
            if progress is not None and sum(counts.values()) % 100000 == 0:
                progress(sum(counts.values()), t)
        if not counts:
            raise ValueError("Recording is empty")
        poll(last)
        journal = capture.seal(last)
        original = read_journal(db, last)
    by_sequence={key[-1]:status for key,status in voice.delivery.items()}
    def journal_row(row):
        return {"t": round(row.capture_seconds, 2), "lap": row.lap, "sequence": row.sequence,
                "code": row.code, "text": row.text, "evidence": list(row.evidence),
                "measurements": list(row.measurements)}
    generated = [dict(journal_row(row),
                 model_assisted=any(code in row.evidence for code in ("local_ai_selection","local_ai_analysis")),
                 simulated_ai_assisted=not real_backend and any(code in row.evidence for code in ("local_ai_selection","local_ai_analysis")),
                 simulated_delivery=by_sequence.get(row.sequence))
                 for row in journal]
    originals = [journal_row(row) for row in original.get("entries", ())]
    memory=worker.weekend_snapshot()
    return {
        "weekend_memory_laps_by_stage":dict(Counter(l.stage for l in memory.laps)) if memory else {},
        "weekend_briefing":briefing,
        "packets": sum(counts.values()), "duration_s": round(last, 2),
        "flashbacks_recognized": acc.flashback_count,
        "max_processed_laps_current_setup": max_completed,
        "last_window_strict": list(latest_quality),
        "original_radio_counts": dict(Counter(row.code for row in original.get("entries", ()))),
        "generated_radio_counts": dict(Counter(row["code"] for row in generated)),
        "analytical_voice_submissions": len(voice.submitted),
        "simulated_playback_confirmed": sum(v=="played" for v in voice.delivery.values()),
        "simulated_delivery_states": dict(Counter(voice.delivery.values())),
        "inference_mode": ai_mode,
        "simulated_latency_s": latency if ai_mode == "ready" else None,
        "simulated_ai_mode": ai_mode if ai_mode != "installed" else ("injected_test_backend" if not real_backend else None),
        "pinned_local_backend": real_backend,
        "actual_model_inference_attempted": real_backend and any(
            row["inference_attempted"] for row in worker.ai.requests),
        "actual_model_inference": real_backend and any(
            row["model_response_received"] for row in worker.ai.requests),
        "actual_model_validated_responses": sum(
            row["backend_outcome"] == "accepted" for row in worker.ai.requests) if real_backend else 0,
        "physical_audio_tested": False,
        "model_requests": worker.ai.requests if ai_mode == "installed" else [],
        "original_journal_status": original.get("status"),
        "original_messages": originals,
        "behavior": trace.summary(generated, originals, worker.transitions),
        "behavior_timeline": trace.events,
        "practice_reviews_offered":worker.ai.practice_offered if worker.ai else 0,
        "practice_reviews_committed":worker._practice_committed,
        "practice_reviews_fallback":worker._practice_fallback,
        "practice_transitions":worker.transitions,
        "messages": generated,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", help="Explicit local closed practice SQLite")
    parser.add_argument("--ai", choices=("off", "ready", "timeout", "installed"), default="timeout",
                        help="Simulated off/ready/timeout, or actual pinned model on loopback (installed)")
    parser.add_argument("--simulated-latency-s", type=float, default=None,
                        help="Explicit structured test-response delay; ready mode only, not real inference")
    parser.add_argument("--ollama-port", type=int, default=11434,
                        help="Explicit local runtime port for --ai installed; no download")
    parser.add_argument("--next-practice", action="append", default=[],
                        help="Explicit next owned session archive (same weekend); retains LIVE memory, not A/B authority")
    parser.add_argument("--progress", action="store_true", help="Packet progress to stderr")
    args = parser.parse_args()
    progress = (lambda n, t: print(f"{n} packets, capture {t:.1f}s", file=sys.stderr, flush=True)) if args.progress else None
    if args.simulated_latency_s is not None and (args.ai != "ready" or not math.isfinite(args.simulated_latency_s)
            or not 0 <= args.simulated_latency_s < WAIT_SECONDS):
        parser.error("--simulated-latency-s requires ready mode and a finite delay below the protection deadline")
    if args.next_practice:
        core=LiveSetupCore()
        results=[replay(path,ai_mode=args.ai,ollama_port=args.ollama_port,progress=progress,core=core,
                        simulated_latency_s=args.simulated_latency_s)
                 for path in (args.recording,*args.next_practice)]
        out={"mode":"sequential_owned_sessions","sessions":results}
    else:
        out=replay(args.recording,ai_mode=args.ai,ollama_port=args.ollama_port,progress=progress,
                   simulated_latency_s=args.simulated_latency_s)
    print(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False))
