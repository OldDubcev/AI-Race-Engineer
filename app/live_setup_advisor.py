"""Proactive practice analysis on the sole owned UDP feed.

The worker has no socket, DB, Tk, voice, or game writes. A bounded queue
never blocks the recorder. LIVE_RAW cannot authorize archive A/B; exact garage settings require a
fresh independent menu gate. A new generation invalidates old advice.
"""
from dataclasses import dataclass, replace
import math
from collections import Counter, deque
from statistics import median
from queue import Queue, Empty, Full
import struct
from threading import Event, Lock, Thread
import time

from data_core_replay import project_owned_packet
from setup_run_evidence import RunEvidenceCollector, RUN_CHANNELS
from weekend_intelligence import PracticeStintPlanner
from setup_diagnostics import diagnose_run, observe_lap, practice_hypotheses
from setup_telemetry import configuration_id
from setup_traffic import CLEAR, UNKNOWN
from weekend_engineering import PRACTICE, decode_weekend
from weekend_intelligence import practice_program, WeekendMemory, race_resource_observation, time_for_new_experiment
from live_setup_evaluation import LiveEvaluationTracker, LiveEffect, PracticeCycleTracker, practice_review_current
from local_engineer_ai import Decision, CHECK_TEXT, permitted_checks, WAIT_SECONDS, validate_engineering
from local_engineer_ai import practice_question_context
from setup_knowledge import CONTROLS
from setup_corner_phases import TrackLocation, locate, related, locate_laps, track_profile
from weekend_intelligence import start_exit_check, check_exit, local_pace_gap, local_pace_interval
from setup_diagnostics import RULES
from setup_recommendation_gate import (candidate_from_diagnosis, calibration_from_result,
                                       calibrated_candidate, directional_evidence, legacy_trial_ready)

PACKETS=frozenset((0,1,2,4,5,6,7,10,13,16))
MAX_PENDING=4096
KEEP_LAPS=8
MAX_SETUP_MARKS=4096  # compact timeline, independent of the bounded evidence window
MAX_LAP_MARKS=1024
CHECKPOINT_INTERVAL=.25
MAX_CHECKPOINTS=256  # 64 game seconds, bounded prefix copies
MAX_REWIND_RESUME_GAP=.75
FRESH_SECONDS=2.
PLAN_LAPS=2
PLAN_SECONDS=150.
SETUP_UNCERTAIN=frozenset(("setup_missing_or_changed","setup_changed"))


DRIVER_TOPICS=frozenset(("steering_response","loaded_steering_reversal","exit_throttle_lift",
                         "brake_reapplication","vertical_load_change","local_pace"))


def driver_topic(code):
    """One measured driving question across strict and descriptive paths."""
    if code.startswith("progress:"):
        code=code.rsplit(":",1)[-1].removeprefix("driving_")
    return code if code in DRIVER_TOPICS else None


def _landmark(location):
    if location is None:
        return None
    if location.corner:
        return ("corner",location.corner)
    if location.segment:
        return ("segment",location.segment)
    return None


def _driver_rank(advice):
    if not advice.measured_events or not all(e[-1]==CLEAR for e in advice.measured_events):
        return 0
    # A qualified multi-lap diagnostic adds information beyond a descriptive
    # two-lap observation, once. It still does not establish a setup cause.
    return 1 if advice.code.startswith("progress:") else 2


def _driver_identity(setup,aux,topic,region,location,rank):
    # Preserve a previous uncertain report separately from later corroboration
    # so rewinding past the latter does not erase the former.
    return (setup,aux,topic,(_landmark(location),rank),region),("driver",rank)


def _driver_action(text,location):
    """A local check must be actionable even when a numbered anchor is
    unavailable. Never refer to an unidentified 'this section' in radio."""
    if location is not None and location.identified:
        return text
    return (text.replace("на этом участке","на следующем зачётном круге")
            .replace("этот участок","следующий зачётный круг")
            .replace("этот отрезок","следующий зачётный круг")
            .replace("тот же участок","измерения на следующем зачётном круге"))


def _check_already_requested(advice,check):
    text=advice.text.lower()
    # Requires the relevant action in the actual primary text, not merely
    # the same symptom. Distinct Qwen judgements are still available.
    needles={
        "repeat_line":("траектори","скорость входа"),
        "smooth_steering":("плавн","рул"),
        "smooth_throttle":("плавн","газ"),
        "repeat_braking":("точк","тормож","отпуска"),
        "compare_pace":("два зачётных круга","ритм"),
        "observe_wear":("проедь","круга","износ"),
        "observe_temperature":("проедь","круга","температур"),
        "observe_fuel":("проедь","круга","расход"),
        "repeat_conditions":("сетап","три зачётных круга","комплект"),
    }.get(check,())
    return bool(needles and all(n in text for n in needles))


@dataclass(frozen=True)
class LiveSetupAdvice:
    owner: tuple
    setup_id: str | None
    lap: int
    created_at: float
    kind: str
    code: str
    region_m: tuple
    support: tuple
    text: str
    evidence: tuple
    detail: str = ""
    measured_events: tuple = ()
    parameter: str | None = None
    direction: str | None = None
    alternatives: tuple = ()
    phase: str | None = None
    sector: int | None = None
    proof: tuple = ()
    candidate: object = None
    location: TrackLocation | None = None
    live_metrics: tuple = ()  # explicit measured resource facts, no fabricated region

    @property
    def key(self):
        # One proactive call per configuration/symptom in this live generation.
        if self.code=="qualifying_briefing" and self.proof:
            return ("qualifying_briefing",self.proof)
        if self.code.startswith("practice_stint:"):
            return self.owner[:3],self.code
        # A rewind can reconstruct the lap and change the rolling ordinal.
        # The pilot already heard the exact same factual local pace message.
        # Keep a genuinely changed number/location/text deliverable.
        if self.kind=="observation" and self.code.startswith("progress:") and self.code.endswith(":local_pace"):
            return self.owner[:3],self.setup_id,"progress:local_pace",self.region_m,self.text
        topic=self.code
        region=self.region_m
        driving=driver_topic(topic)
        if driving and self.kind=="observation":
            topic=driving+(":"+("uncertain","clear","corroborated")[_driver_rank(self)])
            region=_landmark(self.location) or region
            return self.owner,self.setup_id,self.kind,topic,region
        if self.code.startswith("tyre_wear_"):
            region=()
        elif self.location and (self.location.corner or self.location.segment) and self.kind in ("observation","test"):
            region=self.location.topic
        return self.owner,self.setup_id,self.kind,topic,region


@dataclass(frozen=True)
class LiveSetupStatus:
    owner: tuple
    setup_id: str | None
    lap: int | None
    completed: int
    traffic: str
    traffic_at: float | None
    updated_at: float
    advice: LiveSetupAdvice | None
    program: object = None
    previous_notes: tuple = ()
    session_link: int | None = None
    effect: LiveEffect | None = None
    setup_aux: tuple | None = None
    options: tuple = ()
    analysis_summary: str = ""
    ai_activity: str = ""
    measured_laps: tuple = ()
    ai_advice: LiveSetupAdvice | None = None
    practice_completed: int = 0
    trial_options: tuple = ()
    analysis_context: dict | None = None
    analysis_disposition: str = ""
    selected_trial: LiveSetupAdvice | None = None
    briefing: str = ""
    radio_traffic: str = UNKNOWN
    track_profile: dict | None = None
    garage_laps: tuple = ()
    experiment_questions: tuple = ()
    practice_plan: object = None
    practice_results: tuple = ()
    practice_review: object = None
    previous_experiments: tuple = ()
    previous_laps: tuple = ()
    stint_task: object = None
    stint_budget: object = None
    stint_return_required: bool = False


def practice_owner(snapshot,profile_id):
    """No practice assumptions from a stale or unknown Session packet."""
    if (snapshot is None or getattr(snapshot,"status",None)!="LIVE" or not profile_id
            or not getattr(snapshot,"session_uid",None) or getattr(snapshot,"player_car_index",None) is None):
        return None
    ctx=(getattr(snapshot,"data",None) or {}).get("weekend")
    age=(getattr(snapshot,"data_ages",None) or {}).get("weekend")
    if (not isinstance(ctx,dict) or type(age) not in (int,float) or not 0<=age<=2.5
            or ctx.get("session_uid")!=snapshot.session_uid
            or ctx.get("player_index")!=snapshot.player_car_index
            or ctx.get("spectating")!=0 or ctx.get("session_type") not in PRACTICE):
        return None
    return profile_id,snapshot.session_uid,snapshot.player_car_index,snapshot.generation


class LiveSetupCore:
    def __init__(self):
        self.defer_practice_reviews=False
        self.memory=WeekendMemory()
        self.reset(None)

    def reset(self,owner,*,invalidate=False):
        previous=getattr(self,"owner",None)
        if previous is not None and owner is not None:
            if previous[0]!=owner[0] or previous[2]!=owner[2]:
                self.memory=WeekendMemory()
            elif previous[1]==owner[1] and invalidate:
                self.memory.invalidate_session(previous[1],getattr(self,"context",{}).get("session_link"))
        self.owner=owner
        self.context={}
        self.program=None
        self.memory_ready=False
        self._memory_plan=self._memory_review=None
        self.seq=0
        self.last_game=None
        self.last_frame=None
        self.last_at=None
        self.collector=None
        self._checkpoints=deque(maxlen=MAX_CHECKPOINTS)
        self._resume_checkpoint=None
        self.stint=PracticeStintPlanner()
        self.setup_id=None
        self.setup_aux=None
        self.evaluation=LiveEvaluationTracker()
        self.advice=None
        self.options=()
        self.measured_laps=()
        self.trial_options=()
        self.experiment_questions=()
        self.experiment_window=()
        self.practice_cycle=PracticeCycleTracker()
        self.analysis_context=None
        self.calibrations=()
        self.last_quality_text=None
        self.progress_seen={}
        self.progress_regions={}
        self.driver_check=None
        self.briefing=""
        self.briefing_sent=False
        self.lap=None
        self.completed=0
        self.lap_marks=[]  # (end sequence, game time, counted for its active setup)
        self.setup_marks=[]  # (sequence, game time, setup ID, auxiliary setup)
        self.traffic=UNKNOWN
        self.radio_traffic=UNKNOWN
        self.radio_previous=None
        self.traffic_at=None
        if owner is not None:
            profile,uid,player,generation=owner
            self.recording_id=f"live:{uid}:{generation}"
            self.collector=RunEvidenceCollector(profile_id=profile,recording_id=self.recording_id,
                session_uid=uid,player_index=player,source="LIVE_RAW")

    def rewind(self,owner,target):
        """Preserve completed observations strictly before the native FLBK target.

        Only a bounded checkpoint strictly before the target may restore the
        interrupted lap prefix, after an observed near forward resume. Old
        decisions and high-rate trend detectors are never transferred.
        """
        if (self.owner is None or owner[:3]!=self.owner[:3]
                or not math.isfinite(target) or target<0):
            self.reset(owner,invalidate=True)
            return
        prior_evaluation=self.evaluation
        prior_calibrations=self.calibrations
        prior_practice_cycle=self.practice_cycle
        self.lap_marks=[m for m in self.lap_marks if m[1]<target]
        self.setup_marks=[m for m in self.setup_marks if m[1]<target]
        keep={m[0] for m in self.lap_marks}
        self.progress_seen={k:v for k,v in self.progress_seen.items() if v[1] in keep}
        self.progress_regions={k:v for k,v in self.progress_regions.items() if v[1] in keep}
        self.memory.rewind(owner[1],self.context.get("session_link"),keep,target=target)
        if self.driver_check and self.driver_check.opening_sequence not in keep:
            self.driver_check=None
        self.briefing=""
        self.briefing_sent=False
        retained=[l for l in self.collector.laps if l.end_sequence in keep]
        # Discard the abandoned suffix, including its caches, reasons and
        # resource samples. The first resumed datagram must prove continuity.
        self._checkpoints=deque((c for c in self._checkpoints if c[0]<target),
                                maxlen=MAX_CHECKPOINTS)
        checkpoint=self._checkpoints[-1] if self._checkpoints else None
        self.owner=owner
        self._resume(retained)
        self._resume_checkpoint=(target,checkpoint) if checkpoint and target-checkpoint[0]<=MAX_REWIND_RESUME_GAP else None
        self.stint=self.stint.rewind(target,retained)
        self.practice_cycle.retain_results(prior_practice_cycle,keep,{m[0] for m in self.setup_marks})
        self.calibrations=tuple(replace(c,owner=owner) for c in prior_calibrations
            if c.source_end in keep and all(r.end_sequence in keep for r in c.source_refs))
        if self.setup_marks:
            start,_,self.setup_id,self.setup_aux=self.setup_marks[-1]
            self.completed=sum(counted for seq,_,counted in self.lap_marks if seq>start)
            effect=prior_evaluation.effect
            if (effect is not None and effect.status=="observed"
                    and effect.change_sequence==start and effect.setup_id==self.setup_id
                    and effect.source_ranges and all(end in keep for _,_,end in effect.source_ranges)):
                # Full observed result survived the native target. Preserve
                # measured effect, not the obsolete radio command/generation.
                self.evaluation=prior_evaluation
            # Retain a still-valid original series when the actual setup edit
            # survived; discard the old result and recalculate after fresh laps.
            if (effect is not None and effect.change_sequence==start
                    and effect.setup_id==self.setup_id and prior_evaluation.baseline
                    and all(l.end_sequence in keep for l in prior_evaluation.baseline)
                    and (effect.status=="collecting" or
                         (effect.status=="observed" and any(end not in keep
                          for _,_,end in effect.source_ranges)))):
                self.evaluation.change(prior_evaluation.baseline[0].setup_id,
                    self.setup_id,prior_evaluation.baseline,None,start,prior_evaluation.changed_at)
                self.evaluation.region=prior_evaluation.region
                for i,lap in enumerate(retained):
                    if lap.start_sequence>=start and lap.setup_id==self.setup_id:
                        self.evaluation.advance(retained[:i+1],prior_evaluation.changed_at)
        else:
            self.setup_id=self.setup_aux=None
            self.completed=0

    def _resume(self,retained):
        """Discard in-flight evidence, not verified completed laps."""
        profile,uid,player,_=self.owner
        self.collector=RunEvidenceCollector(profile_id=profile,recording_id=self.recording_id,
            session_uid=uid,player_index=player,source="LIVE_RAW")
        self.collector.laps=list(retained)
        self.last_game=self.last_frame=self.last_at=None
        self.lap=None
        self.traffic=UNKNOWN
        self.radio_traffic=UNKNOWN
        self.radio_previous=None
        self.traffic_at=None
        self.program=practice_program(self.context)
        self.memory_ready=False
        self._memory_plan=self._memory_review=None
        self.evaluation=LiveEvaluationTracker()
        self.advice=None
        self.options=()
        self.measured_laps=self._measured_laps()
        self.trial_options=()
        self.experiment_questions=()
        self.experiment_window=()
        self.practice_cycle=PracticeCycleTracker()
        self.analysis_context=None
        self.calibrations=()
        self.last_quality_text=None

    def resume_gap(self):
        self._checkpoints.clear()
        self._resume_checkpoint=None
        self.stint.invalidate()
        evaluation,calibrations=self.evaluation,self.calibrations
        prior_practice_cycle=self.practice_cycle
        proposed=prior_practice_cycle.plan
        retained=self.collector.laps
        self._resume(retained)
        self.practice_cycle.retain_results(prior_practice_cycle)
        # Returning to the garage from the game menu can advance the clock
        # without streaming an inlap. Discard the unmeasured lap and queued
        # speech, but retain the pinned unconfirmed invitation/control
        # sortie if its entire factual baseline is still present. A finished
        # trial awaiting rollback retains its immutable measured result when
        # source lap marks survive (the short measurement ring may evict its
        # first baseline lap). Never extend its original deadline. Fresh
        # owner, setup and stationary garage still gate the instruction.
        refs={(l.lap,l.start_sequence,l.end_sequence) for l in retained}
        if (proposed is not None and proposed.owner==self.owner
                and ((not proposed.confirmed and proposed.key[0]==self.setup_id and
                      (proposed.stage=="baseline" or proposed.stage=="box" and proposed.garage_sequence is None))
                     or (proposed.stage=="result" and proposed.rollback_status=="requested"
                         and proposed.variant_id==self.setup_id))
                and (all(ref in refs for ref in proposed.source_ranges)
                     or proposed.rollback_status=="requested" and
                        all(end in {m[0] for m in self.lap_marks} for _,_,end in proposed.source_ranges))):
            self.practice_cycle.plan=proposed
        elif proposed is not None and proposed.rollback_status=="requested" and self.practice_cycle.results:
            last=self.practice_cycle.results[-1]
            if last.rollback_status=="requested":
                self.practice_cycle.results=self.practice_cycle.results[:-1]+(replace(last,rollback_status="not_confirmed"),)
        self.evaluation,self.calibrations=evaluation,calibrations

    def ingest(self,packet,now,owner,*,confirmed_setup_change=False):
        if owner!=self.owner:
            self.reset(owner)
        if owner is None or len(packet)<29 or packet[6] not in PACKETS:
            return
        profile,uid,player,_=owner
        if packet[7:15].hex()!=uid or packet[27]!=player:
            return
        game=struct.unpack_from("<f",packet,15)[0]
        frame=struct.unpack_from("<I",packet,23)[0]
        if not math.isfinite(game) or game<0:
            return
        if self.last_game is None and self.lap_marks and game<self.lap_marks[-1][1]:
            # A resumed clock earlier than the recorded target cannot keep
            # evidence from its future, even if a datagram arrived late.
            self.rewind(owner,game)
        if self.last_game is not None:
            if game<self.last_game:
                if self.last_game-game<=.25:
                    return  # out-of-order UDP, no future facts
                self.reset(owner,invalidate=True)
            elif game-self.last_game>1 or (now-self.last_at>FRESH_SECONDS and game-self.last_game>.25):
                # Unobserved progression can hide missing measurements.
                self.resume_gap()
            elif now-self.last_at>FRESH_SECONDS:
                # A paused simulation can have a long capture-time gap with
                # essentially no game-time progression. Keep the measured
                # prefix/checkpoints; never keep a queued decision alive.
                self.advice=None
                self.options=()
                self.trial_options=()
                self.analysis_context=None
                self.practice_cycle.cancel_review()
                self.stint.invalidate()
                self.collector.rotation.reset()
                self.collector.brake_rotation.reset()
                self.collector.traffic_previous=None
                self.radio_previous=None
        if frame and self.last_frame is not None and frame<self.last_frame:
            return
        if self._resume_checkpoint is not None:
            target,(clock,prefix,stint)=self._resume_checkpoint
            self._resume_checkpoint=None
            # Do not join a late/earlier branch or bridge an unobserved
            # interval. Old sequence IDs remain valid; new ones only grow.
            if clock<=game and 0<=game-clock<=MAX_REWIND_RESUME_GAP and game>=target-.10:
                restored=prefix.checkpoint()
                restored.laps=self.collector.laps
                restored.previous=None
                self.collector=restored
                self.stint=stint.checkpoint()
                self.stint.invalidate()
            else:
                self._checkpoints.clear()
        self.last_game,self.last_at=game,now
        if frame:
            self.last_frame=frame
        self.seq+=1
        if packet[6]==1:
            context=decode_weekend(packet)
            if context is not None:
                old_sectors=self.context.get("sector_starts_m")
                new_sectors=context.get("sector_starts_m")
                old_length=self.context.get("track_length_m")
                new_length=context.get("track_length_m")
                layout_changed=((old_length is not None and new_length is not None and old_length!=new_length)
                    or (old_sectors is not None and new_sectors is not None and
                    max(abs(a-b) for a,b in zip(old_sectors,new_sectors))>2))
                if self.context and any(context.get(k)!=self.context.get(k) for k in
                        ("session_type","session_link","weekend_link","season_link","circuit_id","game_build",
                         "game_mode","rule_set","formula","equal_car","network_game","steering_assist","braking_assist")):
                    # A reused UID with a new session link cannot inherit an open lap.
                    self.reset(owner,invalidate=context.get("session_link")==self.context.get("session_link"))
                    self.last_game,self.last_at,self.last_frame=game,now,frame
                    self.seq=1
                elif layout_changed:
                    self._checkpoints.clear()
                    self._resume_checkpoint=None
                    # A changed split invalidates old location-dependent
                    # advice but must not fabricate a new setup version.
                    self.advice=None; self.options=(); self.trial_options=()
                    self.experiment_questions=(); self.experiment_window=()
                    self.practice_cycle=PracticeCycleTracker()
                    self.analysis_context=None; self.driver_check=None
                    self.evaluation=LiveEvaluationTracker(); self.calibrations=()
                self.context=context
                if self.collector.team_id is None:
                    self.memory_ready=False
                if self.program is None:
                    self.program=practice_program(self.context)
        row=project_owned_packet(packet,recording_id=self.recording_id,profile_id=profile,
            session_uid=uid,player_index=player,sequence=self.seq,
            capture_seconds=now,game_seconds=game,channels=RUN_CHANNELS.get(packet[6],()),
            source="LIVE_RAW")
        if row.packet_id==5:
            observed=configuration_id(row.setup.as_dict()) if row.setup is not None else None
            aux=(row.setup.engine_braking_percent,row.setup.ballast) if row.setup is not None else None
            resolved_rollback=False
            if confirmed_setup_change and row.setup is not None:
                resolved_rollback=self.practice_cycle.confirmed_setup_change(now,self.seq,observed,row.setup.values,aux)
            if aux!=self.setup_aux and self.setup_id is not None:
                # Hidden setup changes invalidate the current comparison.
                self.evaluation=LiveEvaluationTracker()
                self.calibrations=()
                self.advice=None
                self.options=()
                self.trial_options=()
            if observed!=self.setup_id or aux!=self.setup_aux:
                self.practice_cycle.cancel_review()
                if observed!=self.setup_id and aux==self.setup_aux:
                    hint=self.advice
                    previous_values=self.collector.setup_values
                    if previous_values is not None and row.setup is not None:
                        from setup_telemetry import FIELDS
                        edits=[(k,x,y) for k,x,y in zip(FIELDS,previous_values,row.setup.values) if x!=y]
                        if len(edits)==1:
                            k,x,y=edits[0]
                            hint=next((a for a in self.trial_options if a.parameter==k and
                                a.direction==("increase" if y>x else "decrease")),hint)
                    if not resolved_rollback and (self.practice_cycle.plan is None or self.practice_cycle.plan.stage=="result"):
                        self.evaluation.change(self.setup_id,observed,self.collector.laps,
                                               self.lap,self.seq,now,hint)
                self.setup_id=observed
                self.advice=None
                self.options=()
                self.completed=0
                self.driver_check=None
                self.briefing=""
                self.briefing_sent=False
                self.measured_laps=()
                self.trial_options=()
                self.experiment_questions=()
                self.experiment_window=()
                self.analysis_context=None
                self.program=practice_program(self.context)
                self.setup_marks.append((self.seq,game,observed,aux))
                del self.setup_marks[:-MAX_SETUP_MARKS]
            self.setup_aux=aux
        old_count=len(self.collector.laps)
        self.collector.feed((row,))
        # LapData is the authoritative driver phase. Observe a garage only
        # at its own sample, with contemporaneous speed and setup; unrelated
        # packet arrival order must not reset a valid dwell interval.
        if self.practice_cycle.plan is not None and row.packet_id==2:
            speed=self.collector._get(6,game).get("speed")
            status=self.collector._get(2,game).get("driver_status")
            setup_cache=self.collector.cache.get(5)
            fresh=setup_cache is not None and 0<=game-setup_cache[0]<=1.
            self.practice_cycle.observe_garage(now,self.seq,
                fresh and speed==0 and status==0,self.setup_id,self.collector.setup_values,self.setup_aux)
        roster=self.collector.roster
        team=self.collector.team_id
        from setup_traffic import ROSTER_TTL
        old_memory_key=self.memory.key
        was_memory_ready=self.memory_ready
        self.memory_ready=self.memory.bind(profile,self.context,team if roster and
            0<=game-roster[0]<=ROSTER_TTL else None)
        if (was_memory_ready and not self.memory_ready) or old_memory_key!=self.memory.key:
            self.analysis_context=None
            self.practice_cycle.cancel_review()
        current=self.collector.current
        if current is not None and row.packet_id==2:
            self.lap=current["lap"]
            from setup_traffic import classify,local_proximity,ROSTER_TTL
            roster=self.collector.roster
            roster_count=roster[1] if roster and 0<=game-roster[0]<=ROSTER_TTL else None
            self.traffic=classify(row.traffic_slots,player,self.collector.length,roster_count)
            self.radio_traffic=local_proximity(row.traffic_slots,player,self.collector.length,
                roster_count,game,self.radio_previous,strict=self.traffic)
            self.radio_previous=(game,row.traffic_slots)
            self.traffic_at=now
        if len(self.collector.laps)>old_count:
            lap=self.collector.laps[-1]
            counted=(self.setup_id is not None and lap.setup_id==self.setup_id
                     and not SETUP_UNCERTAIN.intersection(lap.exclusions))
            self.lap_marks.append((lap.end_sequence,game,counted))
            del self.lap_marks[:-MAX_LAP_MARKS]
            if self.memory_ready:
                self.memory.remember_lap(self.owner[1],self.context,lap)
            self._completed_lap(now)
            # For production C, direct and exploratory questions compete in
            # one review. Keep independently calibrated legacy A/B targets
            # and existing result reporting on their verified path.
            defer=self.defer_practice_reviews and not any(
                a.candidate is not None and a.candidate.target is not None for a in self.trial_options)
            enough_time=time_for_new_experiment(self.context,self.collector.laps) and not (self.stint.task and self.stint.task.mandatory)
            if not enough_time and self.practice_cycle.plan is None:
                self.trial_options=()
                if self.advice and self.advice.kind=="test":
                    self.advice=None
                    self.options=()
            history=self._weekend_history()
            self.practice_cycle.completed_lap(self.collector.laps,self.experiment_questions,
                self.owner,self.context,now,allow_open=enough_time and not (
                    self.evaluation.effect and self.evaluation.effect.status=="collecting")
                and (defer or not self.trial_options)
                and not (self.advice and (self.advice.kind=="result" or
                    self.advice.kind=="test" and not defer)),
                defer=defer,focus=self.program.focus if self.program else "combined",
                programme=self.program,history=history,allow_probe=enough_time,
                legacy_available=bool(self.trial_options),
                history_priority=(lambda h:self.memory.hypothesis_history_priority(
                    self.owner[1],self.context,self.setup_id,self.setup_aux,h)) if self.memory_ready else None)
            del self.collector.laps[:-KEEP_LAPS]
        if row.packet_id==2:
            fresh_context=self.context if self.collector._get(1,game) else {}
            self.stint.observe(now=now,sequence=self.seq,lapdata=self.collector._get(2,game),
                speed=self.collector._get(6,game).get("speed"),fuel=self.collector._get(7,game).get("fuel"),
                context=fresh_context,laps=self.collector.laps,plan=self.practice_cycle.plan,
                review=self.practice_cycle.pending,game=game)
            if self.collector.current is not None and (
                    not self._checkpoints or game-self._checkpoints[-1][0]>=CHECKPOINT_INTERVAL):
                self._checkpoints.append((game,self.collector.checkpoint(),self.stint.checkpoint()))
        self.evaluation.expire(now)
        self.practice_cycle.expire(now)
        if self.trial_options and not time_for_new_experiment(self.context,self.collector.laps):
            # A legacy recommendation must not start a fresh test near session
            # end either. Existing owned B experiment remains intact.
            self.trial_options=()
            if self.advice and self.advice.kind=="test":
                self.advice=None; self.options=()
        self.sync_practice_memory()
        if self.advice and (now-self.advice.created_at>PLAN_SECONDS
                 or self.lap is None or self.lap>self.advice.lap+PLAN_LAPS+1):
            self.advice=None
            self.options=()
            self.trial_options=()

    def _weekend_history(self):
        return (self.memory.context_for(self.owner[1],self.context,self.setup_id,self.setup_aux)
                if self.memory_ready else {})

    def sync_practice_memory(self):
        # Single analysis writer. Do not record every packet, only transitions.
        if not self.memory_ready or self.last_game is None:
            return
        p=self.practice_cycle.plan
        review=self.practice_cycle.pending
        if review is not self._memory_review:
            self.memory.remember_review(self.owner,self.context,review,self.last_game)
            self._memory_review=review
        if p is not self._memory_plan:
            self.memory.remember_experiment(self.owner,self.context,p,self.last_game)
            self._memory_plan=p

    def current_practice_review(self,now):
        review=self.practice_cycle.pending
        if review is None:
            return None
        # Both the modelling source and the actual current configuration
        # must be fresh. Do not recover a revoked answer after a later return.
        if (self.stint.task is not None and self.stint.task.mandatory
                or self.collector is None or self.last_game is None
                or any(k not in self.collector.cache or not 0<=self.last_game-self.collector.cache[k][0]<=1.
                       for k in (1,5))
                or not self.collector.roster
                or not 0<=self.last_game-self.collector.roster[0]<=15.
                or not time_for_new_experiment(self.context,review.baseline)
                or not practice_review_current(review,self.owner,self.setup_id,self.setup_aux,
                            self.context,self.collector.environment,self.collector.team_id,self.lap,now)):
            self.practice_cycle.cancel_review()
            return None
        return review

    def _calibrated_options(self,window,now):
        qualified=[]
        for calibration in reversed(self.calibrations):
            current=calibrated_candidate(calibration,window,self.owner)
            if current is None:
                continue
            c,rows=current
            if not legacy_trial_ready(c,self.context):
                continue
            text=(self._where(c.region_m,rows[0].phase,rows[0].sector,laps=window)+" "+c.rationale+" Если разрешено, в гараже повторим прежний вариант.")
            refs=("live_raw_setup","calibrated_ab")+tuple(
                f"lap:{r.lap}@{r.start_sequence}-{r.end_sequence}" for r in c.source_refs)
            measured=tuple((r.lap,round(r.distance_m,1),round(dict(r.metrics).get("speed_kph",0),1),
                      tuple((k,round(v,5)) for k,v in r.metrics),CLEAR) for r in rows)
            rule=RULES[c.parameter]
            qualified.append(LiveSetupAdvice(self.owner,self.setup_id,window[-1].lap,now,
                "test","calibrated:"+c.parameter,c.region_m,tuple(l.lap for l in window),text,refs,
                c.rationale,measured,c.parameter,c.direction,rule.alternatives,rows[0].phase,rows[0].sector,
                ("calibrated-ab",rule.metric,rule.guard),c,self._location(c.region_m,rows[0].phase,rows[0].sector,laps=window)))
        return tuple(qualified[:4])

    def _completed_lap(self,now):
        lap=self.collector.laps[-1]
        self.experiment_questions=()
        self.experiment_window=()
        # An inlap/garage arrival is the requested next action, not new
        # counterevidence. Preserve the exact outstanding decision until the
        # garage gate can run; a new setup/owner or old evidence still revokes.
        if (self.trial_options and self.advice is not None and
                lap.setup_id in (None,self.setup_id) and "pit_or_non_flying" in lap.exclusions
                and "setup_changed" not in lap.exclusions
                and now-self.advice.created_at<=PLAN_SECONDS
                and lap.lap<=self.advice.lap+PLAN_LAPS+1):
            if lap.setup_id==self.setup_id and not SETUP_UNCERTAIN.intersection(lap.exclusions):
                self.completed+=1
            return
        self.measured_laps=self._measured_laps()
        self.analysis_context=self._analysis_context()
        self.trial_options=()
        if (self.setup_id is not None and lap.setup_id==self.setup_id
                and not SETUP_UNCERTAIN.intersection(lap.exclusions)):
            self.completed+=1
        if (self.setup_id is None or lap.setup_id!=self.setup_id
                or SETUP_UNCERTAIN.intersection(lap.exclusions)):
            # A stale setup-specific plan must not suppress the independent
            # practice report. Preserve the strict tracker for later evidence.
            if self.advice is not None and not independent_practice_advice(self.advice):
                self.advice=None
                self.options=()
            self._progress_report(now)
            return
        window=tuple(self.collector.laps[-3:])
        complete_window=len(window)==3 and all(
            l.setup_id==self.setup_id and not SETUP_UNCERTAIN.intersection(l.exclusions)
            for l in window)
        if complete_window:
            self.experiment_questions=practice_hypotheses(window)
            self.experiment_window=tuple((l.setup_id,l.end_sequence) for l in window)
            self.program=practice_program(self.context,window)
            self.trial_options=self._calibrated_options(window,now)
        outcome=self.evaluation.advance(self.collector.laps,now)
        if outcome is not None:
            self.analysis_context=self._analysis_context()
        if outcome is not None and outcome.status=="observed" and len(outcome.changes)==1:
            # Even a new inconclusive result supersedes a previous claim for
            # this exact pair. Do not cherry-pick the earlier favourable one.
            pair={self.evaluation.baseline[0].setup_id,window[-1].setup_id}
            parameter=outcome.changes[0][0]
            self.calibrations=tuple(c for c in self.calibrations if not (
                c.parameter==parameter and {c.worse_id,c.preferred_id}==pair))
            calibration=calibration_from_result(self.owner,self.evaluation.baseline,window,outcome)
            if calibration is not None:
                self.calibrations=self.calibrations[-7:]+(calibration,)
            self.trial_options=self._calibrated_options(window,now)
        if outcome and outcome.radio_text:
            text=outcome.radio_text
            if self.memory_ready:
                self.memory.remember_effect(self.owner[1],self.context,self.setup_id,outcome)
            self.advice=LiveSetupAdvice(self.owner,self.setup_id,lap.lap,now,"result",
                f"effect:{outcome.change_sequence}",(),outcome.variant_laps,text,
                ("live_setup_effect",outcome.status)+tuple(
                    f"lap:{n}@{a}-{b}" for n,a,b in outcome.source_ranges))
            self.options=()
            if outcome.parameter_effect is not None:
                m=outcome.parameter_effect
                location=self._location(m.region_m)
                if location:
                    text=location.text+" "+text
                self.advice=replace(self.advice,region_m=m.region_m,parameter=m.parameter,
                    text=text,location=location,
                    detail=f"{m.metric}: {m.status}; guard {m.guard_metric}.",
                    measured_events=tuple((o.lap,round(o.distance_m,1),0,
                         tuple((k,round(v,5)) for k,v in o.metrics[:3]),CLEAR)
                         for o in m.baseline_inputs+m.variant_inputs))
            if outcome.status=="observed" and (outcome.parameter_effect is not None or outcome.pace_status in ("observed_faster","observed_slower")):
                self.options=(self.advice,)
            return
        if self.driver_check:
            if lap.lap>self.driver_check.opening_lap+4:
                self.driver_check=None
            elif self.setup_id==self.driver_check.setup_id:
                checked=check_exit(self.driver_check,self.collector.laps)
                if checked:
                    text,rows,measured=checked
                    region=self.driver_check.region
                    location=self._location(region,phase="turn_exit",laps=rows)
                    self.advice=LiveSetupAdvice(self.owner,self.setup_id,lap.lap,now,"observation",
                        "driver_check:exit_throttle_lift",region,tuple(l.lap for l in rows),
                        (location.text+" " if location else "")+text,
                        ("live_raw_setup","driver_check")+tuple(f"lap:{l.lap}@{l.start_sequence}-{l.end_sequence}" for l in rows),
                        "Two measured clear acceleration opportunities; no causal claim.",measured,location=location)
                    self.options=(self.advice,)
                    self.driver_check=None
                    return
        if self._maybe_briefing(now):
            return
        if not complete_window or self.program is None:
            self._progress_report(now)
            return
        if self.advice and self.advice.kind=="result":
            # Give the completed evaluation a full delivery window.
            if now-self.advice.created_at<=PLAN_SECONDS and lap.lap<=self.advice.lap+PLAN_LAPS:
                return
            self.advice=None
        if self.evaluation.effect and self.evaluation.effect.status=="collecting":
            self.trial_options=()
            # A factual progress report does not request another setup change.
            self._progress_report(now)
            return
        # LIVE observations can span normal fuel burn and other regions with
        # traffic; this is NOT an A/B result or a numerical setup instruction.
        try:
            report=diagnose_run(window,local_traffic=True,live_observation=True)
        except (ValueError,TypeError):
            self._progress_report(now)
            return
        if self.advice and self.advice.kind=="test":
            # Keep the invitation only while supported in the current window.
            if not any(d.code==self.advice.code and d.corroboration for d in report.diagnoses):
                self.advice=None
        ordered=sorted(report.diagnoses,key=self.program.diagnosis_order)
        self.trial_options=(self.trial_options+tuple(a for d in ordered if d.engineering_trial
            if (a:=self._engineering_advice(d,window,now,trial=True)) is not None
            and legacy_trial_ready(a.candidate,self.context)))[:4]
        strong=next((d for d in ordered if d.corroboration),None)
        if strong is not None:
            # Never ask a language model to decide whether an intervention is justified.
            current=self._diagnostic_advice(strong,window,now,strong=True)
            self.advice=current
            self.options=(current,)
            # Preserve the independently verified traction invitation; deep
            # analysis can review competing hypotheses when richer data exists.
            if strong.possible_tests:
                h=strong.possible_tests[0]
                enriched=replace(self.advice,kind="test",parameter=h.parameter,direction=h.direction,
                    alternatives=strong.alternatives,phase="turn_exit",
                    proof=("rear_rotation_and_lift",),
                    candidate=candidate_from_diagnosis(window,strong,h.parameter,owner=self.owner))
                if legacy_trial_ready(enriched.candidate,self.context):
                    self.trial_options=(enriched,)+self.trial_options[:3]
            return

        if self.advice and self.advice.kind=="test":
            return
        choices=[]
        if self.program.nominal=="race" or self.program.focus=="race":
            from setup_corner_phases import matched_run
            clean=matched_run(window,live_observation=True,local_traffic=True)
            resource=race_resource_observation(clean)
            if resource:
                code,text=resource
                choices.append(LiveSetupAdvice(self.owner,self.setup_id,lap.lap,now,"observation",
                    code,(),tuple(l.lap for l in clean),text,("live_raw_setup",code)+tuple(
                    f"lap:{l.lap}@{l.start_sequence}-{l.end_sequence}" for l in clean),
                    "Repeated measured axle wear-rate imbalance on this stint."))
        for d in ordered[:4]:
            advice=(self._engineering_advice(d,window,now,trial=False) if d.engineering_trial
                    else self._diagnostic_advice(d,window,now))
            if advice is not None:
                choices.append(advice)
        novel=[]
        for a in choices:
            cumulative=a.code.startswith("tyre_wear_")
            driving=driver_topic(a.code)
            if driving:
                key,signature=_driver_identity(a.setup_id,self.setup_aux,driving,a.region_m,a.location,
                    _driver_rank(a))
            else:
                key=(a.setup_id,self.setup_aux,a.code,() if cumulative else a.region_m)
                signature=(a.kind,a.direction,None if cumulative else a.phase,
                           () if cumulative else tuple(sorted({e[-1] for e in a.measured_events})))
            if cumulative:
                deltas=[abs(v) for e in a.measured_events for k,v in e[3] if k=="wear_delta_pp"]
                signature+=(round(median(deltas)/2) if deltas else None,)
            if not self._already_seen(key,signature):
                novel.append((a,key,signature))
        if not novel:
            self._progress_report(now)
            return
        self.advice,key,signature=novel[0]
        self._remember_observation(key,signature)
        # Rotate verified strict observations as well as the ordinary
        # progress report; one persistent symptom must not monopolize radio.
        self.options=tuple(a for a,_,_ in novel[:6])

    def _already_seen(self,key,signature):
        def same(old):
            if old is None:
                return False
            if signature==old:
                return True
            # More certain local evidence warrants one update; a later
            # return to traffic or unknown quality does not.
            if isinstance(signature,tuple) and signature and signature[0]=="driver":
                return isinstance(old,tuple) and len(old)==2 and old[0]=="driver" and old[1]>=signature[1]
            if isinstance(signature,tuple) and signature and signature[0]=="metric" and isinstance(old,tuple) and old[:2]==signature[:2]:
                limits={"pace":(.10,.30),"fuel":(.10,),"wear":(.20,),"setup_pace":(.20,)}
                changes=limits.get(signature[1],())
                if signature[1]=="pace":
                    if old[2]!=signature[2]:
                        return False  # first lone lap vs a measured series
                    left,right=old[3:],signature[3:]
                else:
                    left,right=old[2:],signature[2:]
                return len(left)==len(right)==len(changes) and all(abs(a-b)<tol-1e-9
                    for a,b,tol in zip(left,right,changes))
            return False
        if same(self.progress_seen.get(key,(None,None))[0]):
            return True
        if not key[-1]:
            return False
        # A numbered landmark can span many bins. A small adjacent-bin
        # drift also represents the same issue even if a label gets better.
        def same_place(k):
            if len(k)==len(key)==5:
                a,b=k[3][0],key[3][0]
                if a is not None and b is not None:
                    if a==b:
                        return True
                    # Adjacent numbered corners are distinct driving tasks.
                    # A localized single corner and its containing group may
                    # still describe the same nearby measured region.
                    if a[0]==b[0]=="corner":
                        left,right=(tuple(map(int,x[1].split("–"))) for x in (a,b))
                        return (max(left[0],right[0])<=min(left[-1],right[-1])
                                and related(k[-1],key[-1]))
                    # Distinct named gap/turn labels still require spatial
                    # corroboration; do not merge unrelated broad windows.
                return related(k[-1],key[-1])
            return related(k[-1],key[-1])
        return any(k[:3]==key[:3] and same_place(k) and same(v[0])
                   for k,v in self.progress_regions.items())

    def _remember_observation(self,key,signature):
        # Store the completed lap boundary, not an in-progress sample.
        # The native rewind can retain the observations that survived it.
        if self.collector.laps:
            self.progress_seen[key]=(signature,self.collector.laps[-1].end_sequence)
            if key[-1]:
                self.progress_regions[key]=self.progress_seen[key]
                if len(self.progress_regions)>128:
                    self.progress_regions.pop(next(iter(self.progress_regions)))
            if len(self.progress_seen)>256:
                self.progress_seen.pop(next(iter(self.progress_seen)))

    def _stint_laps(self):
        start=self.setup_marks[-1][0] if self.setup_marks else 0
        return tuple(l for l in self.collector.laps if l.end_sequence>start)

    def _measured_laps(self):
        """Bounded real measurements, no profile/session identifiers or raw stream."""
        result=[]
        for l in self.collector.laps[-3:]:
            r=l.resources
            result.append(dict(lap=l.lap,lap_time_ms=l.lap_time_ms,
                same_setup=(self.setup_id is not None and l.setup_id==self.setup_id
                    and not SETUP_UNCERTAIN.intersection(l.exclusions)),coverage=round(l.coverage,3),
                exclusions=list(l.exclusions),game_completed=l.game_completed,game_valid=l.game_valid,compound=l.compound,weather=l.weather,
                fuel_start_kg=round(l.fuel_start_kg,3) if l.fuel_start_kg is not None else None,tyre_age=l.tyre_age_start,
                fuel_used_kg=round(r.fuel_used_kg,3) if r and r.fuel_used_kg is not None else None,
                wear_delta_pp=[round(x,3) for x in r.wear_delta_pp] if r and r.wear_delta_pp is not None else None))
        return tuple(result)

    def _quality_summary(self):
        laps=self.collector.laps[-3:]
        if not laps:
            return ""
        reasons=Counter(r for l in laps for r in l.exclusions)
        labels={"traffic_unknown":"трафик не подтверждён", "traffic_near":"машины рядом",
                "coverage":"неполное покрытие", "tyre_or_fuel_unknown":"неполные данные шин/топлива",
                "partial_start":"неполное начало", "partial_finish":"неполный конец",
                "pit_or_non_flying":"выезд/заезд в боксы", "invalid_or_unknown":"круг невалиден",
                "setup_missing_or_changed":"сетап не подтверждён", "controls_unknown":"неполные данные управления",
                "damage_or_unknown":"повреждения не подтверждены", "distance_gap":"пропуск участков",
                "weather_missing_or_changed":"погода не подтверждена", "lap_time":"нет времени круга"}
        clean=sum(l.eligible for l in laps)
        detail=", ".join(f"{labels.get(k,'другие условия сравнения')} ({n})" for k,n in reasons.most_common(3))
        game_done=sum(l.game_completed for l in laps)
        valid=sum(l.game_valid is True for l in laps)
        return f"Последние {len(laps)}: завершены в игре — {game_done}, флаг валидности наблюдался — {valid}, для строгого сравнения — {clean}."+(" Причины: "+detail+"." if detail else "")

    def _progress_report(self,now):
        # A healthy ordinary stint must not be silent. Timing statements are
        # descriptive and require valid complete timed laps, not clean A/B
        # conditions. Never infer an optimal setup from traffic or lap times.
        if self.program is None:
            return
        start=self.setup_marks[-1][0] if self.setup_marks else 0
        count=max(0,len(self.lap_marks)-1)  # omit initial transition observation
        if count<1 or (self.advice and self.advice.kind in ("test","result")):
            return
        if count>2 and count%2 and self.advice is not None:
            return
        laps=self.collector.laps[-3:]
        if not laps:
            return
        blocked={"partial_start","partial_finish","distance_regression",
                 "pit_or_non_flying","invalid_or_unknown","lap_time","caution","caution_or_unknown"}
        # LapData is independent of CarSetup. The uncertainty still vetoes
        # setup comparisons and recommendations below, never a measured time.
        timed=[l for l in laps if l.lap_time_ms is not None
               and not blocked.intersection(l.exclusions)]
        # A single completed valid time is useful even when strict A/B
        # matching fails. Unknown damage/control coverage cannot erase timing.
        resource=[l for l in laps if l.resources is not None
                  and not {"pit_or_non_flying","caution","caution_or_unknown"}.intersection(l.exclusions)]
        game_times=[l for l in laps if l.game_completed and l.game_valid is True
                    and l.lap_time_ms is not None and
                    not {"pit_or_non_flying","caution","caution_or_unknown","invalid_or_unknown","lap_time"}.intersection(l.exclusions)]
        if count==1 and not timed and not game_times and not any(
                l.resources.fuel_used_kg is not None or l.resources.wear_delta_pp is not None
                for l in resource):
            return
        choices=[]
        report_signatures={}
        def add(code,text,detail,support,region=(),events=(),location=None,signature=None):
            refs=("live_stint_report",code)+((f"region:{region[0]}-{region[1]}m",) if region else ())+tuple(
                f"lap:{l.lap}@{l.start_sequence}-{l.end_sequence}" for l in support)
            choices.append(LiveSetupAdvice(self.owner,self.setup_id,laps[-1].lap,now,"observation",
                f"progress:{count}:{code}",region,tuple(l.lap for l in support),text,refs,detail,events,location=location))
            if signature is not None:
                report_signatures[code]=signature
        # Traffic obscures causation, not the driver's measured inputs.
        # When strict recurrence is unavailable, surface a repeated driving
        # observation as a check, NEVER as a mechanical diagnosis or setup edit.
        descriptions={
            "steering_response":("повторяется увеличение угла руля", "Повтори скорость входа и траекторию."),
            "loaded_steering_reversal":("повторяются встречные коррекции рулём", "Повтори траекторию, проверим стабильность."),
            "exit_throttle_lift":("повторяется сброс газа после начала разгона", "Повтори выход с плавным открытием газа, если позволяет траектория."),
            "brake_reapplication":("повторяется второе нажатие тормоза", "Повтори точку торможения и отпускание педали.")}
        groups=[]
        # A locally measured pedal/steering input is still a fact when a
        # lap is invalid elsewhere. Never infer a cause or pace from that lap.
        # Pit/outlaps and caution remain blocked; a flag may explain lifting.
        local_laps=[l for l in laps if not
            {"pit_or_non_flying","caution","caution_or_unknown"}.intersection(l.exclusions)]
        for l in local_laps:
            for symptom in observe_lap(l):
                if symptom.code not in descriptions:
                    continue
                # Adjacent distance bins can describe the exact same corner.
                # Require same symptom, measured phase and sector; max 100 m.
                match=next((g for g in groups if g[0].code==symptom.code
                    and g[0].phase==symptom.phase and g[0].sector==symptom.sector
                    and max(e.bin_index for e in (*g,symptom))-min(e.bin_index for e in (*g,symptom))<=1),None)
                if match is None:
                    groups.append([symptom])
                elif not any(e.lap==symptom.lap for e in match):
                    match.append(symptom)
        groups.sort(key=lambda g:(-len({e.lap for e in g}),
                                  -sum(e.traffic_state==CLEAR for e in g),
                                  0 if g[0].code=="exit_throttle_lift" else 1,g[0].bin_index))
        for events in groups:
            code=events[0].code
            support={e.lap for e in events}
            if len(support)<2:
                continue
            selected=[l for l in local_laps if l.lap in support]
            region=(min(e.bin_index for e in events)*50,(max(e.bin_index for e in events)+1)*50)
            clear=all(e.traffic_state==CLEAR for e in events)
            topic="driving_"+code
            # A new rolling 3-lap window is not a new finding. Allow a
            # substantially changed traffic state, but rotate away from an
            # unchanged region/topic rather than starving all other facts.
            observation,check=descriptions[code]
            phases={e.phase for e in events if e.phase}
            sectors={e.sector for e in events if e.sector}
            location=self._location(region,next(iter(phases)) if len(phases)==1 else None,
                             next(iter(sectors)) if len(sectors)==1 else None,laps=selected)
            key,signature=_driver_identity(self.setup_id,self.setup_aux,code,region,location,int(clear))
            if self._already_seen(key,signature):
                continue
            if not location.identified:
                check={
                    "steering_response":"На следующем круге сохраняй привычную скорость входа и траекторию.",
                    "loaded_steering_reversal":"На следующем круге веди машину плавно, без встречных корректировок, если позволяет траектория.",
                    "exit_throttle_lift":"На следующем круге открывай газ плавно на выходах из поворотов, если позволяет траектория.",
                    "brake_reapplication":"На следующем круге повторяй привычные точки торможения и плавно отпускай педаль.",
                }[code]
            text=location.text+" "+observation.capitalize()+"."
            if code=="exit_throttle_lift":
                drops=[dict(e.metrics).get("throttle_drop") for e in events]
                if all(v is not None for v in drops):
                    text+=f" Снижение газа примерно на {round(median(drops)*100)} процентных пунктов."
            text+=" Причина пока не установлена."
            if any("damage_or_unknown" in l.exclusions for l in selected):
                text+=" Состояние машины требует проверки."
            if any("invalid_or_unknown" in l.exclusions for l in selected):
                text+=" Часть кругов незачётная."
            if not clear:
                if all(e.local_traffic_state==CLEAR for e in events):
                    text+=" Близкая машина позади не доказывает помеху. "+check
                else:
                    text+=" Трафик не исключён. "+("На следующем свободном круге: "+check if location.identified else check.replace("На следующем круге","На следующем свободном круге"))
            else:
                text+=" "+check
            measured=tuple((e.lap,round(e.distance_m,1),round(e.speed_kph,1),
                            tuple((k,round(v,3)) for k,v in e.metrics if math.isfinite(v)),e.traffic_state)
                           for e in events[:6])
            if len(text)>400:
                text=location.text+" "+observation.capitalize()+". Причина не установлена. "+("Трафик не исключён. " if not clear else "")+check
            add(topic,_driver_action(text,location),f"Repeated measured driver input near {region[0]} m; no causal diagnosis.",
                selected,region,measured,location)
            if code=="exit_throttle_lift" and self.driver_check is None:
                self.driver_check=start_exit_check(laps,self.setup_id,region,events)
            break
        if not choices and count>=2:
            gap=local_pace_gap(timed)
            descriptive=gap is None
            if descriptive:
                gap=local_pace_gap(timed,descriptive=True)
            if gap:
                delta,region,phase,old,new,a,b=gap
                # The timing comparison ends at the last sampled position,
                # not at the far edge of its 50 m bin.
                location=self._location(local_pace_interval(region,(a,b)),phase,laps=(a,b))
                action=("Повтори точку торможения и плавно отпусти тормоз." if phase in ("approach_braking","turn_entry")
                        else "Повтори траекторию и скорость входа." if phase=="cornering"
                        else "Повтори плавное открытие газа на выходе." if phase in ("turn_exit","exit_acceleration")
                        else "Проедь следующий зачётный круг в стабильном ритме.")
                zone="этот участок" if location.identified else "измеренный отрезок"
                text=f"{location.text} На последнем круге {zone} медленнее на {delta:.2f} секунды. "
                if descriptive:
                    text+="Причина не установлена: трафик и условия не исключены. "
                if not location.identified:
                    action=("На следующем зачётном круге повторяй привычные точки торможения и плавно отпускай тормоз." if phase in ("approach_braking","turn_entry")
                            else "На следующем зачётном круге плавно открывай газ на выходах из поворотов." if phase in ("turn_exit","exit_acceleration")
                            else "На следующем зачётном круге сохраняй привычную траекторию и скорость входа." if phase=="cornering"
                            else action)
                if descriptive and location.identified:
                    action="На свободной трассе "+action[0].lower()+action[1:]
                text+=action
                from setup_traffic import event_state,PRIORITY
                events=tuple((l.lap,float(region[0]),next(p.speed_kph for p in l.samples if p.bin_index==region[0]//50),
                    (("elapsed_s",round(elapsed,3)),),
                    max((event_state(l.traffic_bins,i,radius=1) for i in range(region[0]//50,region[1]//50)),
                        key=PRIORITY.__getitem__)) for l,elapsed in ((a,old),(b,new)))
                add("local_pace",text,"Two elapsed-time measurements in the same window; conditions may differ, not setup causality."
                    if descriptive else "Two elapsed-time measurements in the same locally clear window, not setup causality.",
                    (a,b),region,events,location)
        # Different setups can have measured times even if not causally
        # comparable. Report the observed difference, explicitly non-A/B.
        prior=[l for l in self.collector.laps if l.setup_id is not None and l.setup_id!=self.setup_id
               and l.end_sequence<=start and l.lap_time_ms is not None
               and not (blocked|SETUP_UNCERTAIN).intersection(l.exclusions)]
        if self.setup_id is not None and prior and len(timed)>=2:
            prior=[l for l in prior if l.setup_id==prior[-1].setup_id][-3:]
            current=[l for l in timed if l.setup_id==self.setup_id
                     and l.start_sequence>=start and not SETUP_UNCERTAIN.intersection(l.exclusions)]
            if len(prior)>=2 and len(current)>=2:
                diff=(median(l.lap_time_ms for l in current)-median(l.lap_time_ms for l in prior))/1000
                phrase="практически одинаков" if abs(diff)<.05 else f"на {abs(diff):.2f} сек. "+("медленнее" if diff>0 else "быстрее")
                add("setup_pace",f"Замеренный темп серии {phrase} по сравнению с предыдущим сетапом. "
                    "Условия не сопоставлены. Проедь три зачётных круга с тем же сетапом и комплектом, прежде чем менять настройки.",
                    "Median lap-time difference; traffic, fuel and tyres may differ, no causal claim.",prior+current,
                    signature=("metric","setup_pace",diff))
        if timed:
            best=min(l.lap_time_ms for l in timed)
            mins,ms=divmod(best,60000)
            seconds=ms/1000
            text=f"Лучший из последних замеренных кругов — {mins} мин. {seconds:.2f} сек."
            spread=0.
            if len(timed)>1:
                spread=(max(l.lap_time_ms for l in timed)-best)/1000
                text+=f" Разброс времени — {spread:.2f} сек."
            if len(timed)>1 and spread>=.7:
                text+=" Проедь следующие два зачётных круга в одном ритме, сравним разброс."
            elif len(timed)==1:
                text+=" Это первый замер серии, сравним со следующим кругом."
            else:
                text+=" Темп ровный. Продолжай этот выезд с теми же настройками."
            add("pace",text,"Measured valid lap times, not a causal setup comparison.",timed,
                signature=("metric","pace",len(timed)==1,best/1000,spread))
        elif game_times:
            best=min(l.lap_time_ms for l in game_times)
            mins,ms=divmod(best,60000)
            add("game_time",f"Зачётный круг по данным игры — {mins} мин. {ms/1000:.2f} сек. Часть измерений неполная.",
                "Game-valid timing only; incomplete analytical coverage.",game_times,
                signature=("metric","pace",len(game_times)==1,best/1000,0.))
        fuel=[l for l in resource if l.resources.fuel_used_kg is not None]
        if fuel:
            burn=median(l.resources.fuel_used_kg for l in fuel)
            add("fuel",f"По замеренным кругам расход топлива — {burn:.2f} кг на круг.",
                "Median measured fuel use per lap.",fuel,signature=("metric","fuel",burn))
        wear=[l for l in resource if l.resources.wear_delta_pp is not None]
        if wear:
            delta=median(sum(l.resources.wear_delta_pp)/4 for l in wear)
            add("wear",f"Средний износ шин по замеренным кругам — {delta:.1f} процента за круг.",
                "Measured mean four-tyre wear gain, median across laps.",wear,signature=("metric","wear",delta))
        if not choices:
            reasons={r for l in laps for r in l.exclusions}
            detail=[]
            if "invalid_or_unknown" in reasons:
                detail.append("валидность кругов не подтверждена")
            if {"partial_start","partial_finish","distance_regression"} & reasons:
                detail.append("неполные измерения")
            if {"caution","caution_or_unknown"} & reasons:
                detail.append("флаги или режим безопасности")
            if "pit_or_non_flying" in reasons:
                detail.append("выезд или заезд в боксы")
            if not detail:
                detail.append("нет проверенного времени круга")
            text="Для оценки темпа пока недостаточно замеров: "+", ".join(detail)+"."
            if self.last_quality_text==text:
                return
            self.last_quality_text=text
            add("quality",text,self._quality_summary(),laps)
            # A model need not be asked when no measured alternatives exist.
        else:
            self.last_quality_text=None
        # Stable content/region, not the rolling report ordinal, determines
        # if a factual message adds information. Do not create a new radio
        # event solely because two more laps passed. Keep alternative topics.
        novel=[]
        for a in choices:
            topic=a.code.rsplit(":",1)[-1]
            driving=driver_topic(a.code)
            if driving:
                key,signature=_driver_identity(a.setup_id,self.setup_aux,driving,a.region_m,a.location,
                    _driver_rank(a))
            else:
                key=(a.setup_id,self.setup_aux,topic,a.region_m)
                signature=report_signatures.get(topic,a.text)
            if not self._already_seen(key,signature):
                novel.append((a,key,signature))
        if not novel:
            return
        if count>2:
            # After the initial timed benchmark, rotate into previously
            # unreported fuel/tyre facts. Measured local findings and a real
            # setup comparison still outrank ordinary stint summaries.
            def priority(item):
                a,key,_=item
                topic=a.code.rsplit(":",1)[-1]
                if topic=="setup_pace":
                    return (-1,0)
                return (key in self.progress_seen,self.program.progress_priority(topic))
            novel.sort(key=priority)
        self.advice,key,signature=novel[0]
        self._remember_observation(key,signature)
        # The factual report remains immediately available during inference.
        self.options=tuple(a for a,_,_ in novel[:6]) if self.advice.code.rsplit(":",1)[-1]!="quality" else ()

    def _analysis_context(self):
        """Anonymous bounded game context, emitted only with real spatial
        evidence. Old/missing channels fall back to simple factual radio."""
        laps=self.collector.laps[-3:]
        if not laps:
            return None
        coords=set()
        for l in laps:
            for s in l.samples[:20]:
                for block in s.sensor_blocks:
                    if block.packet==0:
                        v=dict(block.values)
                        if "world_x" in v and "world_z" in v:
                            coords.add((round(v["world_x"],1),round(v["world_z"],1)))
        if len(coords)<2:
            return None
        l=laps[-1]
        c=l.conditions
        from setup_telemetry import FIELDS
        values=dict(zip(FIELDS,c.setup_values)) if c is not None and l.setup_id==self.setup_id else None
        return dict(setup=values,build=self.context.get("game_build"),formula=self.context.get("formula"),
                    circuit=self.context.get("circuit_id"),track_profile=track_profile(self.context,self.collector.length),
                    assist=[self.context.get("steering_assist"),
                    self.context.get("braking_assist")],track_temp=c.environment[0] if c else None,
                    air_temp=c.environment[1] if c else None,menu_verified=False,
                    schema="analysis-context-v1",setup_identity=(self.setup_id if values is not None else None),
                    weekend_history=self._weekend_history(),
                    prior_effect=(dict(status=self.evaluation.effect.status,
                        changes=self.evaluation.effect.changes,pace=self.evaluation.effect.pace_status,
                        wear=self.evaluation.effect.wear_status) if self.evaluation.effect else None),
                    previous_hypotheses=[dict(code=n.code,region=n.region_m,support=n.support,effect=n.effect,stage=n.stage)
                      for n in self.memory.notes[-4:] if n.setup_id==self.setup_id] if self.memory_ready else [])

    def _location(self,region,phase=None,sector=None,*,laps=None):
        return locate_laps(self.context,self.collector.length,region,phase,sector,
                           self.collector.laps[-3:] if laps is None else laps)

    def _where(self,region,phase=None,sector=None,*,laps=None):
        loc=self._location(region,phase,sector,laps=laps)
        return loc.text if loc else ""

    def _maybe_briefing(self,now):
        """Automatic concise last-practice briefing from measured retained laps."""
        schedule=self.context.get("schedule",())
        stage=self.context.get("session_type")
        from weekend_engineering import QUALIFYING, SPRINT_QUALIFYING
        if (stage not in schedule or schedule.count(stage)!=1
                or schedule.index(stage)+1>=len(schedule)
                or schedule[schedule.index(stage)+1] not in QUALIFYING|SPRINT_QUALIFYING):
            return False
        laps=[l for l in self.collector.laps[-3:] if l.lap_time_ms and not
              {"invalid_or_unknown","pit_or_non_flying","partial_start","partial_finish",
               "caution","caution_or_unknown"}.intersection(l.exclusions)]
        if len(laps)<2:
            return False
        best=min(l.lap_time_ms for l in laps)/1000
        spread=(max(l.lap_time_ms for l in laps)-min(l.lap_time_ms for l in laps))/1000
        text=f"Перед квалификацией: в последних замерах лучший круг {best:.2f} секунды, разброс {spread:.2f}."
        if self.evaluation.effect and self.evaluation.effect.status=="observed":
            text+=" "+("Есть измеренный эффект последнего изменения; проверь вывод в SETUP LAB."
                        if self.evaluation.effect.parameter_effect else "Эффект сетапа ещё требует проверки.")
        else:
            text+=" Преимущество другого сетапа не подтверждено."
        self.briefing=text
        if not 0<self.context.get("time_left_s",99999)<=180 or self.briefing_sent:
            return False
        self.briefing_sent=True
        self.advice=LiveSetupAdvice(self.owner,self.setup_id,laps[-1].lap,now,"observation",
            "practice_briefing",(),tuple(l.lap for l in laps),text,
            ("live_stint_report","briefing")+tuple(f"lap:{l.lap}@{l.start_sequence}-{l.end_sequence}" for l in laps))
        self.options=(self.advice,)
        return True

    def _engineering_advice(self,d,window,now,*,trial):
        t=d.engineering_trial
        rule=RULES[t.parameter]
        title=CONTROLS[t.parameter].title.lower()
        action="увеличить" if t.direction=="increase" else "уменьшить"
        where=self._where(t.region_m,t.phase,t.sector,laps=window)
        # Test text is a conditional invitation: physical editability and
        # numeric grid are not implied by UDP. No automatic game write.
        text=where+" "+t.rationale
        if trial:
            text+=f" В конце круга вернись в боксы: если разрешено, попробуем {action} {title}. Затем три зачётных круга."
        else:
            text+=" На следующем зачётном круге повтори траекторию и скорость входа, не меняя настройки."
        support=tuple(o.lap for o in t.observations)
        refs=("live_raw_setup",d.code,t.code,f"region:{t.region_m[0]}-{t.region_m[1]}m")+tuple(
            f"lap:{l.lap}@{l.start_sequence}-{l.end_sequence}" for l in window)
        measured=tuple((o.lap,round(o.distance_m,1),round(dict(o.metrics)["speed_kph"],1),
                        tuple((k,round(v,5)) for k,v in o.metrics),CLEAR) for o in t.observations)
        if self.memory_ready:
            self.memory.remember(self.owner[1],self.context,self.setup_id,d.code,t.region_m,support,source_end=window[-1].end_sequence)
        return LiveSetupAdvice(self.owner,self.setup_id,window[-1].lap,now,
            "test" if trial else "observation",d.code,t.region_m,support,text,refs,t.rationale,
            measured,t.parameter,t.direction if trial else None,t.alternatives,t.phase,t.sector,(t.code,rule.metric,rule.guard),
            candidate_from_diagnosis(window,d,t.parameter,owner=self.owner) if trial else None,
            self._location(t.region_m,t.phase,t.sector,laps=window))

    def _diagnostic_advice(self,d,window,now,*,strong=False):
        if strong:
            kind="observation"
            text=("На разгоне повторяется раскрутка заднего колеса, следом сброс газа. "
                  "Повтори плавное открытие газа. Проверяем причины и допустимый эксперимент.")
        else:
            kind="observation"
            texts={"steering_response":"Повторяется рост угла руля без роста боковой нагрузки. На следующем круге повтори скорость входа и траекторию.",
                   "loaded_steering_reversal":"Повторяются коррекции рулём под нагрузкой. На следующем круге повтори траекторию с плавным рулением.",
                   "exit_throttle_lift":"Повторяется сброс газа на разгоне. На следующем свободном круге плавно открывай газ на выходе.",
                   "brake_reapplication":"Повторяется второе нажатие тормоза. На следующем круге повтори точку торможения и плавное отпускание педали.",
                   "vertical_load_change":"Повторяется резкое изменение вертикальной нагрузки. На следующем круге повтори траекторию без лишнего наезда на поребрики."}
            if d.code.startswith(("tyre_surface_","tyre_wear_")):
                axle,side=d.code.split("_")[-2:]
                side_word={"left":"Левая","right":"Правая"}[side]
                axle_word={"front":"передняя","rear":"задняя"}[axle]
                surface=d.code.startswith("tyre_surface_")
                metric="surface_delta_c" if surface else "wear_delta_pp"
                deltas=[abs(value) for e in d.evidence for key,value in e.metrics
                        if key==metric and math.isfinite(value)]
                if not deltas:
                    return None
                delta=round(median(deltas))
                opposite="правой" if side=="left" else "левой"
                form=0 if delta%10==1 and delta%100!=11 else 1 if 2<=delta%10<=4 and not 12<=delta%100<=14 else 2
                if surface:
                    unit=("градус","градуса","градусов")[form]
                    text=(f"{side_word} {axle_word} шина на одном участке горячее "
                          f"{opposite} примерно на {delta} {unit}. Проедь ещё два зачётных круга на том же комплекте, сравним температуру.")
                else:
                    unit=("процентный пункт","процентных пункта","процентных пунктов")[form]
                    text=(f"{side_word} {axle_word} шина изношена сильнее "
                          f"{opposite} примерно на {delta} {unit}. Проедь ещё три зачётных круга на том же комплекте и сетапе, сравним темп износа.")
            elif d.code.startswith("wheel_rotation_drop_"):
                text="Повторяется падение скорости вращения колеса при торможении. На следующем круге повтори точку торможения и плавное отпускание педали."
            elif d.code.startswith("rear_rotation_excess_"):
                text="Повторяется ускоренное вращение заднего колеса. На следующем свободном круге плавно открывай газ на выходах; причину ещё проверяем."
            else:
                text=texts.get(d.code)
            if not text:
                return None
        support=tuple(sorted({e.lap for e in d.evidence}))
        region=(50*d.first_bin,50*(max((d.last_bin,*(e.bin_index for e in d.corroboration)))+1))
        phases={e.phase for e in d.evidence if e.phase}
        sectors={e.sector for e in d.evidence if e.sector}
        phase=next(iter(phases)) if len(phases)==1 else None
        sector=next(iter(sectors)) if len(sectors)==1 else None
        if not d.code.startswith("tyre_wear_"):
            text=self._where(region,phase,sector,laps=window)+" "+text
        refs=("live_raw_setup",d.code,f"region:{region[0]}-{region[1]}m")+tuple(
            f"lap:{l.lap}@{l.start_sequence}-{l.end_sequence}" for l in window)
        if d.corroboration:
            refs+=("exit_throttle_lift",)
        if self.memory_ready:
            if any(n.setup_id==self.setup_id and n.code==d.code
                    and n.region_m and n.region_m[0]<region[1] and n.region_m[1]>region[0]
                    for n in self.memory.previous(self.owner[1],self.context)):
                text+=" Это повторялось на прошлой практике."
            self.memory.remember(self.owner[1],self.context,self.setup_id,d.code,region,support,
                                 source_end=window[-1].end_sequence)
        measured=tuple((e.lap,round(e.distance_m,1),round(e.speed_kph,1),
                        tuple((k,round(v,3)) for k,v in e.metrics if math.isfinite(v)),e.traffic_state)
                       for e in (d.evidence+d.corroboration)[:6])
        return LiveSetupAdvice(self.owner,self.setup_id,window[-1].lap,now,kind,d.code,region,support,text,refs,
                               d.interpretation,measured,alternatives=d.alternatives,phase=phase,sector=sector,
                               location=None if d.code.startswith("tyre_wear_") else self._location(region,phase,sector,laps=window))

    def state(self):
        if self.owner is None or self.last_at is None:
            return None
        return LiveSetupStatus(self.owner,self.setup_id,self.lap,self.completed,
            self.traffic,self.traffic_at,self.last_at,self.advice,self.program,
            self.memory.previous(self.owner[1],self.context) if self.memory_ready else (),
            self.context.get("session_link"),self.evaluation.effect,self.setup_aux,
            self.options if self.advice and self.options and self.options[0]==self.advice else (),
            self._quality_summary(), measured_laps=self.measured_laps,
            practice_completed=max(0,len(self.lap_marks)-1),trial_options=self.trial_options,
            analysis_context=self.analysis_context,briefing=self.briefing,radio_traffic=self.radio_traffic,
            track_profile=track_profile(self.context,self.collector.length),
            practice_plan=self.practice_cycle.plan,practice_results=self.practice_cycle.results,
            practice_review=self.practice_cycle.pending,
            stint_task=self.stint.task,stint_budget=self.stint.budget,stint_return_required=self.stint.return_required,
            previous_experiments=self.memory.previous_experiments(self.owner[1],self.context) if self.memory_ready else (),
            previous_laps=self.memory.previous_laps(self.owner[1],self.context) if self.memory_ready else (),
            experiment_questions=self.experiment_questions if self.setup_id is not None
                and not (self.evaluation.effect and self.evaluation.effect.status=="collecting")
                and self.experiment_window==tuple((l.setup_id,l.end_sequence) for l in self.collector.laps[-3:])
                and all(l.setup_id==self.setup_id for l in self.collector.laps[-3:]) else (),
            garage_laps=tuple((l.lap,l.lap_time_ms,l.start_sequence,l.end_sequence)
                for l in self.collector.laps if l.lap_time_ms and not
                {"partial_start","partial_finish","distance_regression","pit_or_non_flying",
                 "invalid_or_unknown","lap_time","caution","caution_or_unknown"}.intersection(l.exclusions))[-3:])


def independent_practice_advice(advice):
    """Measured session facts survive missing setup packets, not owner changes."""
    return (advice is not None and len(advice.evidence)>=2
            and advice.evidence[0]=="live_stint_report"
            and advice.evidence[1]!="setup_pace")


def _analysis_options(state):
    """Build a bounded, owner-local set of trial/inspection options. No raw
    identity, packet stream or ready-made radio text is sent in deep requests."""
    candidates=[]
    if not state.analysis_context:
        return ()
    # Qualified engineering trials first; observations remain real competing
    # explanations. Don't pass both duplicate forms of the same hypothesis.
    for a in (*state.trial_options,*state.options):
        if a.owner!=state.owner or a.setup_id!=state.setup_id or any(
                p.code==a.code and p.region_m==a.region_m for p,_ in candidates):
            continue
        if a.kind not in ("test","observation","result"):
            continue
        i=len(candidates)
        ident=f"H{i}"
        evidence=[]
        for event in a.measured_events:
            lap,distance,speed,metrics,traffic=event
            if not metrics or any(e["lap"]==lap for e in evidence):
                continue
            # Only a bounded subset of actual metrics. Source references stay
            # in the locally retained advice and validator; IDs link the reply.
            important=dict(metrics[:10])
            evidence.append(dict(id=f"{ident}E{len(evidence)}",lap=lap,
                distance_m=distance,speed_kph=speed,metrics=important,traffic=traffic))
            if len(evidence)>=3:
                break
        if len(evidence)<2:
            for lap in state.measured_laps:
                if lap["lap"] not in a.support or any(e["lap"]==lap["lap"] for e in evidence):
                    continue
                fields={k:lap.get(k) for k in ("lap_time_ms","fuel_used_kg","wear_delta_pp",
                        "coverage","exclusions","compound","weather","tyre_age") if lap.get(k) is not None}
                if not fields:
                    continue
                evidence.append(dict(id=f"{ident}E{len(evidence)}",lap=lap["lap"],metrics=fields))
                if len(evidence)>=3:
                    break
        if len(evidence)<2:
            continue
        direct=(a.kind=="test" and a.parameter in RULES and a.direction in ("increase","decrease")
                and a.proof and directional_evidence(a.candidate)
                and a.candidate.live_owner==state.owner and a.candidate.setup_id==state.setup_id
                and a.candidate.parameter==a.parameter and a.candidate.direction==a.direction
                and len({e["lap"] for e in evidence})>=3
                and all(e.get("traffic")==CLEAR for e in evidence))
        alternatives=a.alternatives or ("другой ввод пилота или траектория","условия трассы и качество данных")
        alts=[dict(id=f"{ident}A{j}",text=word) for j,word in enumerate(alternatives[:3])]
        checks=permitted_checks(a.code)
        checks=tuple(k for k in checks if k!="none") or ("repeat_conditions",)
        test_id=f"{ident}T" if direct else checks[0]
        h=dict(id=ident,parameter=a.parameter,direction=a.direction if direct else None,
            directional_allowed=bool(direct),region_m=a.region_m,phase=a.phase,sector=a.sector,
            observation=a.detail[:220],evidence=evidence[:3],alternatives=alts,
            test_id=test_id,test_ids=(test_id,*checks) if direct else checks)
        if a.location:
            h["phase"]=a.location.phase or h["phase"]
            h["sector"]=a.location.sector or h["sector"]
            if a.location.corner:
                h["corner"]=a.location.corner
                h["corner_name"]=a.location.name
                h["location_confidence"]=a.location.confidence
            if a.location.measured:
                h["measured_region"]=dict(a.location.measured)
        if a.parameter in RULES:
            rule=RULES[a.parameter]
            h.update(primary_metric=rule.metric,guard_metric=rule.guard,tradeoff=CONTROLS[a.parameter].tradeoff[:160])
        if a.proof:
            h["proof"]=a.proof
        if direct and a.candidate.target is not None and a.candidate.comparison:
            h["ab"]=dict(a.candidate.comparison,previously_tested_value=a.candidate.target,
                recurrence_confirmed=True)
        candidates.append((a,h))
        if len(candidates)>=3:
            break
    return tuple(candidates)


def decision_for(state):
    if state is None or state.program is None:
        return None
    if state.practice_review is not None:
        review=state.practice_review
        return Decision(review.token,practice_question_context(review),())
    if state.advice is None:
        return None
    deep=_analysis_options(state)
    if not deep and (not 1<=len(state.options)<=6 or state.options[0]!=state.advice or state.advice.kind=="test"):
        return None
    # These structures are internal, not user- or model-authored.
    if any(a.owner!=state.owner or a.setup_id!=state.setup_id or a.kind!=state.advice.kind
           or a.kind not in ("observation","result") or len(a.text)>400 for a in state.options):
        return None
    context=dict(stage=state.program.stage,focus=state.program.focus,programme=state.program.nominal,
                 observed_run=state.program.observed_run,previous_practice_notes=len(state.previous_notes),
                 evidence_quality=state.analysis_summary,
                 measured_laps=state.measured_laps)
    if state.effect:
        e=state.effect
        context.update(pace=e.pace_status,delta_ms=e.delta_ms,wear=e.wear_status,
                       local_counts=e.local_counts,changes=len(e.changes))
        if e.parameter_effect is not None:
            m=e.parameter_effect
            context["previous_effect"]=dict(parameter=m.parameter,status=m.status,metric=m.metric,
                baseline=m.baseline,variant=m.variant,guard=m.guard_metric,
                guard_baseline=m.guard_baseline,guard_variant=m.guard_variant)
    options=state.options or (state.advice,)
    choices=tuple(dict(index=i,code=a.code,repeat_laps=len(a.support),region_m=a.region_m,
                       observation=a.detail,measured_events=a.measured_events,
                       radio=a.text) for i,a in enumerate(options))
    a=state.advice
    if deep:
        context.update(state.analysis_context)
        context["analysis_hypotheses"]=tuple(h for _,h in deep)
    signature=tuple((x.code,x.region_m,x.parameter,x.direction,x.support,x.evidence,x.created_at) for x,_ in deep)
    if deep:
        # Match the complete semantic context while allowing an unrelated
        # rolling pace/fuel report to advance without reusing changed facts.
        import hashlib,json
        material={k:context.get(k) for k in ("stage","focus","build","formula","circuit",
                    "setup","assist","track_temp","air_temp","track_profile","prior_effect","previous_effect",
                    "analysis_hypotheses","programme","weekend_history")}
        signature+=(hashlib.sha256(json.dumps(material,sort_keys=True,ensure_ascii=False,
                                   allow_nan=False).encode("utf-8")).hexdigest(),)
    token=(a.owner,a.setup_id,a.lap,signature,a.created_at,a.kind) if deep else (
        a.owner,a.setup_id,a.lap,a.created_at,a.kind)
    return Decision(token,context,() if deep else choices)


def _fallback_trial(state):
    state=replace(state,analysis_disposition="fallback",selected_trial=None)
    if not state.trial_options or state.advice is None or state.advice.kind in ("result","test"):
        return state
    selected=next((a for a in state.trial_options if a.owner==state.owner and a.setup_id==state.setup_id
                   and directional_evidence(a.candidate)),None)
    if selected is None:
        return state
    return replace(state,ai_advice=replace(selected,evidence=selected.evidence+("deterministic_trial",)))


def _deep_advice(state,selection,decision):
    deep=_analysis_options(state)
    result=getattr(selection,"analysis",None)
    if result is None:
        return state
    try:
        # Exact immutable decision source must match current evidence. A result
        # against a different rolling set cannot reuse its H/E slot numbers.
        hypotheses=tuple(h for _,h in deep)
        if hypotheses!=tuple(decision.context.get("analysis_hypotheses",())):
            return state
        result=validate_engineering(result,hypotheses)
    except (ValueError,TypeError):
        return state
    selected,h=next((a,h) for a,h in deep if h["id"]==result.hypothesis_id)
    alternative=next(a["text"] for a in h["alternatives"] if a["id"]==result.alternative_id)
    proof=("local_ai_analysis",result.hypothesis_id,result.status,result.alternative_id,
           result.test_id,"lead:"+result.evidence_ids[0])+result.evidence_ids
    state=replace(state,analysis_disposition=result.status,
                  selected_trial=selected if result.status=="directional_trial" else None)
    if result.status=="directional_trial":
        extra=replace(selected,evidence=selected.evidence+proof)
        # The engineer may choose a different qualified mechanism: preserve
        # exact telemetry and communicate the alternative to rule out.
        state=replace(state,selected_trial=extra)
        if selected.key==state.advice.key:
            return state
        addition=f" Проверим альтернативу: {alternative}."
        if len(extra.text)+len(addition)<=400:
            extra=replace(extra,text=extra.text+addition)
        return replace(state,ai_advice=extra)
    # Non-edit judgement is meaningful: it inhibits the numerical branch
    # for this current decision, not the independently observed facts.
    action=CHECK_TEXT.get(result.test_id) or CHECK_TEXT["repeat_conditions"]
    loc=selected.location or locate({},None,selected.region_m,selected.phase,selected.sector)
    where=loc.text+" " if loc and "tyre_wear_" not in selected.code else ""
    reason=(f"Причина пока не подтверждена. Проверим: {alternative}. " if result.status=="insufficient"
            else f"Возможная причина — {alternative.lower()}. ")
    if selected.code==state.advice.code and (action in state.advice.text
            or _check_already_requested(state.advice,result.test_id)
            or (selected.code.endswith(":local_pace") and result.test_id in ("repeat_conditions","compare_pace"))):
        return state  # preserve the AI judgement without repeating the factual driving check
    text=where+reason+action
    if selected.code!=state.advice.code and selected.kind not in ("test","result") and len(selected.text)+len(reason)+len(action)<=400:
        text=selected.text+" "+reason+action
    if len(text)>400:
        text=where+"Причина пока не подтверждена. "+action
    if len(text)>400:
        return state
    extra=replace(selected,kind="observation",direction=None,candidate=None,
        code="ai:"+selected.code.rsplit(":",1)[-1]+":"+result.test_id,text=_driver_action(text,loc),
        evidence=selected.evidence+proof)
    return replace(state,ai_advice=extra)


class LiveSetupWorker:
    def __init__(self,*,capacity=MAX_PENDING,ai=None):
        self.ai=ai
        self._queue=Queue(maxsize=capacity)
        self._lock=Lock()
        self._stop=Event()
        self._epoch=0
        self._owner=None
        self._latest=None
        self._weekend_snapshot=None
        self._decision=None
        self._practice_committed=self._practice_fallback=0
        self.error=None
        self._thread=Thread(target=self._loop,name="ARE-setup-live",daemon=True)
        self._thread.start()

    def offer(self,packet,now,owner,*,rewind_count=0,timeline_epoch=None,rewinds=(),confirmed_setup_change=False):
        if self._stop.is_set():
            return
        with self._lock:
            if owner!=self._owner:
                previous=self._owner or (self._weekend_snapshot.owner if self._weekend_snapshot else None)
                if (owner is not None and previous is not None and
                        (owner[0]!=previous[0] or owner[2]!=previous[2] or owner[1]==previous[1])):
                    self._weekend_snapshot=None
                self._owner=owner
                self._epoch+=1
                self._latest=None
                self._decision=None
                self._practice_committed=self._practice_fallback=0
                if self.ai is not None:
                    self.ai.prepare(None)
            epoch=self._epoch
        if owner is None or len(packet)<29 or packet[6] not in PACKETS:
            return
        try:
            self._queue.put_nowait((epoch,packet,now,owner,rewind_count,timeline_epoch,rewinds,confirmed_setup_change))
        except Full:
            # Lose analysis rather than UDP/recording. All pending old epoch
            # packets become unusable; next successful offer starts afresh.
            with self._lock:
                if epoch==self._epoch:
                    self._epoch+=1
                    self._latest=None
                    self._decision=None
                    self._weekend_snapshot=None
                    self.error="Перегрузка анализа; сбор начат заново."
                    if self.ai is not None:
                        self.ai.prepare(None)

    def weekend_snapshot(self):
        # Immutable compact projection; no raw samples or mutable collector.
        with self._lock:
            return self._weekend_snapshot

    def latest(self,now,owner):
        with self._lock:
            state=self._latest
            if (owner is None or owner!=self._owner or state is None
                    or not 0<=now-state.updated_at<=FRESH_SECONDS):
                return None
            if self.ai is None:
                return _fallback_trial(state)
            activity=self.ai.activity
            committed=getattr(self,"_practice_committed",0)
            fallback=getattr(self,"_practice_fallback",0)
            if committed or fallback:
                activity+=(f" Эксперименты: решений ИИ {committed}, резервных {fallback}.")
            state=replace(state,ai_activity=activity)
            if state.practice_review is not None:
                return replace(state,analysis_disposition="pending",selected_trial=None,ai_advice=None)
            if state.practice_plan is not None:
                return state
            decision=self._decision if hasattr(self,"_decision") else decision_for(state)
            if decision is None:
                return _fallback_trial(state)
            selection=self.ai.resolve(decision.token)
            if decision.context.get("analysis_hypotheses"):
                if selection.assisted and getattr(selection,"analysis",None) is not None:
                    return _deep_advice(state,selection,decision)
                if selection.pending:
                    return replace(state,analysis_disposition="pending")
                phase_fn=getattr(self.ai,"decision_phase",None)
                phase=phase_fn(decision.token) if callable(phase_fn) else ""
                # Terminal invalid/timeout/unavailable answers immediately use
                # the independent rule; no second arbitrary delay after failure.
                status=getattr(self.ai,"status",None)
                unavailable=isinstance(status,tuple) and (status[0] is False or status[1] not in ("ready",))
                if phase in ("rejected","runtime_error","timeout","expired","not_offered") or unavailable:
                    return _fallback_trial(state)
                return _fallback_trial(state) if now-state.advice.created_at>=WAIT_SECONDS else state
            if not selection.assisted or not 0<=selection.index<len(state.options):
                return state  # immediately available even during model inference
            selected=state.options[selection.index]
            check=getattr(selection,"check","none")
            if check not in permitted_checks(selected.code):
                return state
            action=CHECK_TEXT[check]
            # Keep the factual primary stable while queued/playing. A model
            # may add a distinct follow-up, never replace or revoke it.
            if selected.code==state.advice.code:
                if _check_already_requested(state.advice,check):
                    return state
                where=selected.location.text+" " if selected.location and selected.region_m else ""
                text=where+_driver_action(action,selected.location) if action else ""
            else:
                text=selected.text+(" "+action if action and action not in selected.text else "")
            if not text or text in state.advice.text:
                return state
            # The rolling report number must not make an identical AI check
            # eligible for repeated playback on the same topic and region.
            extra=replace(selected,code="ai:"+selected.code.rsplit(":",1)[-1]+":"+check,
                text=text if len(text)<=400 else selected.text,
                evidence=selected.evidence+("local_ai_selection","local_ai_check:"+check))
            return replace(state,ai_advice=extra)

    def _loop(self):
        core=LiveSetupCore()
        epoch=None
        last_owner=None
        last_rewind=0
        last_link=None
        last_timeline=None
        last_ordinal=0
        last_ai_check=-float("inf")
        previous_decision=None
        previous_advice=None
        previous_trials=None
        previous_context=None
        previous_review=None
        previous_plan=None
        while not self._stop.is_set():
            try:
                token,packet,now,owner,rewind_count,timeline_epoch,rewinds,confirmed_setup_change=self._queue.get(timeout=.1)
            except Empty:
                continue
            with self._lock:
                if token!=self._epoch:
                    continue
            if token!=epoch:
                pending=tuple((ordinal,target) for ordinal,target in rewinds if ordinal>last_ordinal)
                native_rollback=(last_owner is not None and owner[:3]==last_owner[:3]
                    and timeline_epoch is not None and timeline_epoch==last_timeline
                    and rewind_count>last_rewind and len(pending)==rewind_count-last_rewind
                    and all(ordinal==last_ordinal+i and math.isfinite(target) and target>=0
                            for i,(ordinal,target) in enumerate(pending,1)))
                if native_rollback:
                    core.rewind(owner,min(target for _,target in pending))
                elif (owner==last_owner and timeline_epoch is not None and timeline_epoch==last_timeline
                      and rewind_count==last_rewind and core.collector is not None):
                    core.resume_gap()
                else:
                    # Missing/unknown target, new profile/stage or overflow:
                    # do not carry potentially abandoned completed evidence.
                    if last_owner is not None and owner!=last_owner:
                        if owner[0]!=last_owner[0] or owner[2]!=last_owner[2]:
                            core.memory=WeekendMemory()
                        elif owner[1]==last_owner[1] and rewind_count>last_rewind:
                            core.memory.invalidate_session(owner[1],last_link)
                    if last_owner==owner:
                        core.memory.invalidate_session(owner[1],last_link)
                    core.reset(owner)
                    if last_owner!=owner:
                        last_link=None
                last_owner=owner
                epoch=token
                previous_decision=None
                previous_advice=None
                previous_trials=None
                previous_context=None
                previous_review=None
                previous_plan=None
                last_ai_check=-float("inf")
            applied=fallback=False
            try:
                # Qwen is optional. Do not wait for installation/warm-up to
                # dispatch deterministic evidence-grounded tasks.
                ai_ready=(self.ai is not None and self.ai.status[:2]==(True,"ready"))
                core.defer_practice_reviews=ai_ready
                core.ingest(packet,now,owner,confirmed_setup_change=confirmed_setup_change)
                review=core.current_practice_review(now)
                if review is not None and self.ai is not None:
                    # Only the packet worker can commit a plan. The read/UI
                    # path cannot select or replace the active experiment.
                    selection=self.ai.resolve(review.token)
                    phase=self.ai.decision_phase(review.token)
                    if selection.assisted:
                        applied=core.practice_cycle.resolve_review(review,selection.analysis,now)
                        if not applied:
                            fallback=core.practice_cycle.resolve_review(review,None,now,fallback=True)
                    elif not ai_ready or (previous_decision==review.token and
                            phase in ("rejected","runtime_error","timeout","expired")):
                        fallback=core.practice_cycle.resolve_review(review,None,now,fallback=True)
                core.sync_practice_memory()
                state=core.state()
                if core.context.get("session_link") is not None:
                    last_link=core.context["session_link"]
                last_rewind=rewind_count
                last_timeline=timeline_epoch
                last_ordinal=rewinds[-1][0] if rewinds else 0
            except (ValueError,TypeError,RuntimeError,OverflowError,struct.error):
                core.reset(owner,invalidate=True)
                state=None
                self.error="Анализ сброшен: неполная или несогласованная телеметрия."
            with self._lock:
                if token==self._epoch:
                    if self.ai is not None:
                        # No prompt reconstruction on every telemetry packet.
                        advice=state.advice if state is not None else None
                        poll_ai=now-last_ai_check>=1.
                        if poll_ai:
                            self.ai.prepare(owner)
                            last_ai_check=now
                        trials=state.trial_options if state is not None else ()
                        context=state.analysis_context if state is not None else None
                        review=state.practice_review if state is not None else None
                        plan=state.practice_plan if state is not None else None
                        # Pending review stays pinned across rolling lap
                        # reports. Active experiment needs no unrelated AI
                        # phrase selection. Rebuild only when ownership changes.
                        changed=(review is not previous_review or (plan is None)!=(previous_plan is None)
                                 or (review is None and plan is None and
                                     (self._latest is None or advice is not previous_advice
                                      or trials!=previous_trials or context is not previous_context)))
                        if changed:
                            try:
                                self._decision=None if plan is not None else decision_for(state)
                            except (ValueError,TypeError,KeyError,IndexError):
                                # A malformed analytical projection must not
                                # kill the packet worker or block a valid rule.
                                self._decision=None
                                if review is not None and core.current_practice_review(now) is review:
                                    fallback=core.practice_cycle.resolve_review(review,None,now,fallback=True)
                                    core.sync_practice_memory()
                                    state=core.state()
                                    review,plan=state.practice_review,state.practice_plan
                        phase_fn=getattr(self.ai,"decision_phase",None)
                        if (poll_ai and previous_decision is not None and callable(phase_fn)
                                and phase_fn(previous_decision)=="not_offered"):
                            # Toggle/reconnect may clear the worker token even
                            # while the same measured advice remains current.
                            previous_decision=None
                        if changed or (poll_ai and previous_decision is None):
                            decision=self._decision
                            if decision is not None and decision.token!=previous_decision:
                                previous_decision=decision.token if self.ai.offer(decision) else None
                            elif decision is None and previous_decision is not None:
                                self.ai.cancel_decision()
                                previous_decision=None
                            previous_advice=advice
                            previous_trials=trials
                            previous_context=context
                            previous_review=review
                            previous_plan=plan
                    self._practice_committed+=int(applied)
                    self._practice_fallback+=int(fallback)
                    self._latest=state
                    from setup_qualifying_briefing import snapshot_memory
                    self._weekend_snapshot=snapshot_memory(core) if state is not None else None

    def close(self):
        self._stop.set()
        with self._lock:
            self._epoch+=1
            self._latest=None
            self._decision=None
            self._owner=None
            self._weekend_snapshot=None
        self._thread.join(timeout=1.5)
        if self.ai is not None:
            self.ai.close()

def practice_radio_context(state,facts,now):
    """Current owned practice; speech may queue before the next straight."""
    if state is None or state.advice is None or not facts:
        return False
    profile,uid,player,generation=state.owner
    if {(f.profile_key,f.session_key) for f in facts}!={(profile,f"{uid}:{player}:{generation}")}:
        return False
    v={f.channel:f.value for f in facts}
    if state.advice.code=="qualifying_briefing":
        from weekend_engineering import QUALIFYING,SPRINT_QUALIFYING
        if (v.get("session_type_id") not in PRACTICE|QUALIFYING|SPRINT_QUALIFYING
                or not 0<=v.get("speed",-1)<=2 or v.get("driver_status")!=0):
            return False
    elif v.get("session_type_id") not in PRACTICE:
        return False
    if v.get("safety_car")!=0:
        return False
    controls={"speed","driver_status","steer","brake","throttle"}
    if any(not 0<=now-f.observed_at<=.35 for f in facts if f.channel in controls):
        return False
    return True


def safe_radio_window(state,facts,now):
    """Wait for garage or a straight, not braking/steering in traffic."""
    if not practice_radio_context(state,facts,now):
        return False
    v={f.channel:f.value for f in facts}
    if 0<=v.get("speed",-1)<=2 and v.get("driver_status")==0:
        return True
    traffic_ok=(state.traffic==CLEAR or state.radio_traffic==CLEAR or state.advice.kind!="test")
    return (traffic_ok and state.traffic_at is not None
            and 0<=now-state.traffic_at<=.5 and v.get("pit_status")==0
            and v.get("driver_status") in (1,4) and v.get("speed",0)>=80
            and abs(v.get("steer",1))<=.08 and v.get("brake",1)<=.1
            and v.get("throttle",0)>=.35)
