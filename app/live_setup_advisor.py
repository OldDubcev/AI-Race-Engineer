"""Proactive practice analysis on the sole owned UDP feed.

The worker has no socket, DB, Tk, voice, or game writes. A bounded queue
never blocks the recorder. Evidence from LIVE_RAW cannot authorize archive
A/B or an exact garage setting. A new generation invalidates old advice.
"""
from dataclasses import dataclass, replace
import math
from collections import Counter
from statistics import median
from queue import Queue, Empty, Full
import struct
from threading import Event, Lock, Thread
import time

from data_core_replay import project_owned_packet
from setup_run_evidence import RunEvidenceCollector, RUN_CHANNELS
from setup_diagnostics import diagnose_run, observe_lap
from setup_telemetry import configuration_id
from setup_traffic import CLEAR, UNKNOWN
from weekend_engineering import PRACTICE, decode_weekend
from weekend_intelligence import practice_program, WeekendMemory, race_resource_observation
from live_setup_evaluation import LiveEvaluationTracker, LiveEffect
from local_engineer_ai import Decision, CHECK_TEXT, permitted_checks

PACKETS=frozenset((0,1,2,4,5,6,7,10,13))
MAX_PENDING=4096
KEEP_LAPS=8
MAX_SETUP_MARKS=4096  # compact timeline, independent of the bounded evidence window
MAX_LAP_MARKS=1024
FRESH_SECONDS=2.
PLAN_LAPS=2
PLAN_SECONDS=150.
SETUP_UNCERTAIN=frozenset(("setup_missing_or_changed","setup_changed"))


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

    @property
    def key(self):
        # One proactive call per configuration/symptom in this live generation.
        return self.owner,self.setup_id,self.kind,self.code,self.region_m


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
        self.seq=0
        self.last_game=None
        self.last_frame=None
        self.last_at=None
        self.collector=None
        self.setup_id=None
        self.setup_aux=None
        self.evaluation=LiveEvaluationTracker()
        self.advice=None
        self.options=()
        self.measured_laps=()
        self.last_quality_text=None
        self.progress_seen={}
        self.lap=None
        self.completed=0
        self.lap_marks=[]  # (end sequence, game time, counted for its active setup)
        self.setup_marks=[]  # (sequence, game time, setup ID, auxiliary setup)
        self.traffic=UNKNOWN
        self.traffic_at=None
        if owner is not None:
            profile,uid,player,generation=owner
            self.recording_id=f"live:{uid}:{generation}"
            self.collector=RunEvidenceCollector(profile_id=profile,recording_id=self.recording_id,
                session_uid=uid,player_index=player,source="LIVE_RAW")

    def rewind(self,owner,target):
        """Preserve completed observations strictly before the native FLBK target.

        The interrupted lap, packet caches, old decisions and A/B result are
        not transferable. The live sequence stays monotonic; matching still
        requires contiguous fully measured laps and never joins a broken lap.
        """
        if (self.owner is None or owner[:3]!=self.owner[:3]
                or not math.isfinite(target) or target<0):
            self.reset(owner,invalidate=True)
            return
        prior_evaluation=self.evaluation
        self.memory.invalidate_session(owner[1],self.context.get("session_link"))
        self.lap_marks=[m for m in self.lap_marks if m[1]<target]
        self.setup_marks=[m for m in self.setup_marks if m[1]<target]
        keep={m[0] for m in self.lap_marks}
        self.progress_seen={k:v for k,v in self.progress_seen.items() if v[1] in keep}
        retained=[l for l in self.collector.laps if l.end_sequence in keep]
        self.owner=owner
        self._resume(retained)
        if self.setup_marks:
            start,_,self.setup_id,self.setup_aux=self.setup_marks[-1]
            self.completed=sum(counted for seq,_,counted in self.lap_marks if seq>start)
            effect=prior_evaluation.effect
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
        self.traffic_at=None
        self.program=practice_program(self.context)
        self.memory_ready=False
        self.evaluation=LiveEvaluationTracker()
        self.advice=None
        self.options=()
        self.measured_laps=()
        self.last_quality_text=None

    def ingest(self,packet,now,owner):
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
            elif game-self.last_game>1 or now-self.last_at>FRESH_SECONDS:
                # Forward-only interruption proves no new complete lap, but
                # does not erase already measured laps in the same session.
                self._resume(self.collector.laps)
        if frame and self.last_frame is not None and frame<self.last_frame:
            return
        self.last_game,self.last_at=game,now
        if frame:
            self.last_frame=frame
        self.seq+=1
        if packet[6]==1:
            context=decode_weekend(packet)
            if context is not None:
                if self.context and any(context.get(k)!=self.context.get(k) for k in
                        ("session_type","session_link","weekend_link","season_link","circuit_id","game_build",
                         "game_mode","rule_set","formula","equal_car","network_game","steering_assist","braking_assist")):
                    # A reused UID with a new session link cannot inherit an open lap.
                    self.reset(owner)
                    self.last_game,self.last_at,self.last_frame=game,now,frame
                    self.seq=1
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
            if aux!=self.setup_aux and self.setup_id is not None:
                # Hidden setup changes invalidate the current comparison.
                self.evaluation=LiveEvaluationTracker()
                self.advice=None
                self.options=()
            if observed!=self.setup_id or aux!=self.setup_aux:
                if observed!=self.setup_id and aux==self.setup_aux:
                    self.evaluation.change(self.setup_id,observed,self.collector.laps,
                                           self.lap,self.seq,now,self.advice)
                self.setup_id=observed
                self.advice=None
                self.options=()
                self.completed=0
                self.measured_laps=()
                self.program=practice_program(self.context)
                self.setup_marks.append((self.seq,game,observed,aux))
                del self.setup_marks[:-MAX_SETUP_MARKS]
            self.setup_aux=aux
        old_count=len(self.collector.laps)
        self.collector.feed((row,))
        if self.context and self.collector.team_id is not None:
            self.memory.bind(profile,self.context,self.collector.team_id)
            self.memory_ready=self.memory.key is not None
        current=self.collector.current
        if current is not None and row.packet_id==2:
            self.lap=current["lap"]
            from setup_traffic import classify,ROSTER_TTL
            roster=self.collector.roster
            roster_count=roster[1] if roster and 0<=game-roster[0]<=ROSTER_TTL else None
            self.traffic=classify(row.traffic_slots,player,self.collector.length,roster_count)
            self.traffic_at=now
        if len(self.collector.laps)>old_count:
            lap=self.collector.laps[-1]
            counted=(self.setup_id is not None and lap.setup_id==self.setup_id
                     and not SETUP_UNCERTAIN.intersection(lap.exclusions))
            self.lap_marks.append((lap.end_sequence,game,counted))
            del self.lap_marks[:-MAX_LAP_MARKS]
            self._completed_lap(now)
            del self.collector.laps[:-KEEP_LAPS]
        self.evaluation.expire(now)
        if self.advice and (now-self.advice.created_at>PLAN_SECONDS
                 or self.lap is None or self.lap>self.advice.lap+PLAN_LAPS+1):
            self.advice=None
            self.options=()

    def _completed_lap(self,now):
        lap=self.collector.laps[-1]
        self.measured_laps=self._measured_laps()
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
            self.program=practice_program(self.context,window)
        outcome=self.evaluation.advance(self.collector.laps,now)
        if outcome and outcome.radio_text:
            text=outcome.radio_text
            self.advice=LiveSetupAdvice(self.owner,self.setup_id,lap.lap,now,"result",
                f"effect:{outcome.change_sequence}",(),outcome.variant_laps,text,
                ("live_setup_effect",outcome.status)+tuple(
                    f"lap:{n}@{a}-{b}" for n,a,b in outcome.source_ranges))
            self.options=()
            if outcome.status=="observed" and outcome.pace_status in ("observed_faster","observed_slower"):
                self.options=(self.advice,)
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
        strong=next((d for d in ordered if d.corroboration),None)
        if strong is not None:
            # Never ask a language model to decide whether an intervention is justified.
            self.advice=self._diagnostic_advice(strong,window,now,strong=True)
            self.options=()
            return

        if self.advice and self.advice.kind=="test":
            return
        choices=[]
        if self.program.focus=="race":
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
            advice=self._diagnostic_advice(d,window,now)
            if advice is not None:
                choices.append(advice)
        novel=[]
        for a in choices:
            key=(a.setup_id,self.setup_aux,a.code,a.region_m)
            if self.progress_seen.get(key,(None,None))[0]!=a.text:
                novel.append((a,key))
        if not novel:
            self._progress_report(now)
            return
        self.advice,key=novel[0]
        self._remember_observation(key,self.advice.text)
        # Rotate verified strict observations as well as the ordinary
        # progress report; one persistent symptom must not monopolize radio.
        self.options=tuple(a for a,_ in novel[:6])

    def _remember_observation(self,key,signature):
        # Store the completed lap boundary, not an in-progress sample.
        # The native rewind can retain the observations that survived it.
        if self.collector.laps:
            self.progress_seen[key]=(signature,self.collector.laps[-1].end_sequence)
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
                exclusions=list(l.exclusions),compound=l.compound,weather=l.weather,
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
        return f"Последние {len(laps)}: для строгого сравнения — {clean}."+(" Причины: "+detail+"." if detail else "")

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
        if count==1 and not timed and not any(
                l.resources.fuel_used_kg is not None or l.resources.wear_delta_pp is not None
                for l in resource):
            return
        choices=[]
        def add(code,text,detail,support,region=(),events=()):
            refs=("live_stint_report",code)+((f"region:{region[0]}-{region[1]}m",) if region else ())+tuple(
                f"lap:{l.lap}@{l.start_sequence}-{l.end_sequence}" for l in support)
            choices.append(LiveSetupAdvice(self.owner,self.setup_id,laps[-1].lap,now,"observation",
                f"progress:{count}:{code}",region,tuple(l.lap for l in support),text,refs,detail,events))
        # Traffic obscures causation, not the driver's measured inputs.
        # When strict recurrence is unavailable, surface a repeated driving
        # observation as a check, NEVER as a mechanical diagnosis or setup edit.
        descriptions={
            "steering_response":("повторяется увеличение угла руля", "Повтори скорость входа и траекторию."),
            "loaded_steering_reversal":("повторяются встречные коррекции рулём", "Повтори траекторию, проверим стабильность."),
            "exit_throttle_lift":("повторяется сброс газа после начала разгона", "Повтори выход с плавным открытием газа, если позволяет траектория."),
            "brake_reapplication":("повторяется второе нажатие тормоза", "Повтори точку торможения и отпускание педали.")}
        groups={}
        for l in timed:
            if "damage_or_unknown" in l.exclusions:
                continue
            for symptom in observe_lap(l):
                if symptom.code in descriptions:
                    groups.setdefault((symptom.code,symptom.bin_index),[]).append(symptom)
        for (code,bin_index),events in sorted(groups.items()):
            support={e.lap for e in events}
            if len(support)<2:
                continue
            selected=[l for l in timed if l.lap in support]
            region=(bin_index*50,(bin_index+1)*50)
            clear=all(e.traffic_state==CLEAR for e in events)
            topic="driving_"+code
            # A new rolling 3-lap window is not a new finding. Allow a
            # substantially changed traffic state, but rotate away from an
            # unchanged region/topic rather than starving all other facts.
            key=(self.setup_id,self.setup_aux,topic,region)
            if self.progress_seen.get(key,(None,None))[0]==clear:
                continue
            observation,check=descriptions[code]
            text=f"На отметке {region[0]} метров от линии старта {observation}."
            if code=="exit_throttle_lift":
                drops=[dict(e.metrics).get("throttle_drop") for e in events]
                if all(v is not None for v in drops):
                    text+=f" Снижение газа примерно на {round(median(drops)*100)} процентных пунктов."
            text+=" Причина пока не установлена."
            if not clear:
                text+=" Трафик не исключён, повтори на свободной трассе."
            else:
                text+=" "+check
            measured=tuple((e.lap,round(e.distance_m,1),round(e.speed_kph,1),
                            tuple((k,round(v,3)) for k,v in e.metrics if math.isfinite(v)),e.traffic_state)
                           for e in events[:6])
            add(topic,text,f"Repeated measured driver input near {region[0]} m; no causal diagnosis.",
                selected,region,measured)
            break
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
                    "Условия не сопоставлены. Повтори серию, прежде чем менять настройки.",
                    "Median lap-time difference; traffic, fuel and tyres may differ, no causal claim.",prior+current)
        if timed:
            best=min(l.lap_time_ms for l in timed)
            mins,ms=divmod(best,60000)
            seconds=ms/1000
            text=f"Лучший из последних замеренных кругов — {mins} мин. {seconds:.2f} сек."
            if len(timed)>1:
                spread=(max(l.lap_time_ms for l in timed)-best)/1000
                text+=f" Разброс времени — {spread:.2f} сек."
            if len(timed)>1 and spread>=.7:
                text+=" Проедь следующие два зачётных круга в одном ритме, сравним разброс."
            elif len(timed)==1:
                text+=" Это первый замер серии, сравним со следующим кругом."
            else:
                text+=" Продолжай в том же ритме, проверим следующую серию."
            add("pace",text,"Measured valid lap times, not a causal setup comparison.",timed)
        fuel=[l for l in resource if l.resources.fuel_used_kg is not None]
        if fuel:
            burn=median(l.resources.fuel_used_kg for l in fuel)
            add("fuel",f"По замеренным кругам расход топлива — {burn:.2f} кг на круг.",
                "Median measured fuel use per lap.",fuel)
        wear=[l for l in resource if l.resources.wear_delta_pp is not None]
        if wear:
            delta=median(sum(l.resources.wear_delta_pp)/4 for l in wear)
            add("wear",f"Средний износ шин по замеренным кругам — {delta:.1f} процента за круг.",
                "Measured mean four-tyre wear gain, median across laps.",wear)
        if not choices:
            reasons={r for l in laps for r in l.exclusions}
            detail=[]
            if "invalid_or_unknown" in reasons:
                detail.append("валидность кругов не подтверждена")
            if {"partial_start","partial_finish","distance_regression"} & reasons:
                detail.append("неполные круги")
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
            key=(a.setup_id,self.setup_aux,topic,a.region_m)
            signature=(all(e[-1]==CLEAR for e in a.measured_events)
                       if topic.startswith("driving_") else a.text)
            if self.progress_seen.get(key,(None,None))[0]!=signature:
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
                if topic.startswith("driving_") or topic=="setup_pace":
                    return 0
                return 1 if key not in self.progress_seen else 2
            novel.sort(key=priority)
        self.advice,key,signature=novel[0]
        self._remember_observation(key,signature)
        # The factual report remains immediately available during inference.
        self.options=tuple(a for a,_,_ in novel[:6]) if self.advice.code.rsplit(":",1)[-1]!="quality" else ()

    def _diagnostic_advice(self,d,window,now,*,strong=False):
        if strong:
            kind="test"
            text=("На разгоне повторяется раскрутка заднего колеса, следом сброс газа. "
                  "Когда будет удобно, вернись в боксы. Предлагаю проверить меньший дифференциал под газом.")
        else:
            kind="observation"
            texts={"steering_response":"Повторяется рост угла руля без роста боковой нагрузки. Пока продолжай, проверим баланс на следующем выезде.",
                   "loaded_steering_reversal":"Повторяются коррекции рулём под нагрузкой. Пока продолжай, проверим стабильность.",
                   "exit_throttle_lift":"Повторяется сброс газа на разгоне. Пока продолжай, причину ещё проверяем.",
                   "brake_reapplication":"Повторяется дополнительное нажатие тормоза в одной зоне. Проверим торможение.",
                   "vertical_load_change":"В одной зоне повторяется резкое изменение вертикальной нагрузки. Проверим траекторию."}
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
                          f"{opposite} примерно на {delta} {unit}. Проверим, сохраняется ли разница по кругу.")
                else:
                    unit=("процентный пункт","процентных пункта","процентных пунктов")[form]
                    text=(f"{side_word} {axle_word} шина изношена сильнее "
                          f"{opposite} примерно на {delta} {unit}. Проверим состояние в гараже.")
            elif d.code.startswith("wheel_rotation_drop_"):
                text="Повторяется падение скорости вращения колеса при торможении. Проверим торможение."
            elif d.code.startswith("rear_rotation_excess_"):
                text="Повторяется ускоренное вращение заднего колеса. Пока продолжай, проверим причину."
            else:
                text=texts.get(d.code)
            if not text:
                return None
        support=tuple(sorted({e.lap for e in d.evidence}))
        region=(50*d.first_bin,50*(max((d.last_bin,*(e.bin_index for e in d.corroboration)))+1))
        text=f"Участок {region[0]}–{region[1]} метров от линии старта. "+text
        refs=("live_raw_setup",d.code,f"region:{region[0]}-{region[1]}m")+tuple(
            f"lap:{l.lap}@{l.start_sequence}-{l.end_sequence}" for l in window)
        if d.corroboration:
            refs+=("exit_throttle_lift",)
        if self.memory_ready:
            if any(n.setup_id==self.setup_id and n.code==d.code
                    and n.region_m[0]<region[1] and n.region_m[1]>region[0]
                    for n in self.memory.previous(self.owner[1],self.context)):
                text+=" Это повторялось на прошлой практике."
            self.memory.remember(self.owner[1],self.context,self.setup_id,d.code,region,support)
        measured=tuple((e.lap,round(e.distance_m,1),round(e.speed_kph,1),
                        tuple((k,round(v,3)) for k,v in e.metrics if math.isfinite(v)),e.traffic_state)
                       for e in d.evidence[:6])
        return LiveSetupAdvice(self.owner,self.setup_id,window[-1].lap,now,kind,d.code,region,support,text,refs,
                               d.interpretation,measured)

    def state(self):
        if self.owner is None or self.last_at is None:
            return None
        return LiveSetupStatus(self.owner,self.setup_id,self.lap,self.completed,
            self.traffic,self.traffic_at,self.last_at,self.advice,self.program,
            self.memory.previous(self.owner[1],self.context) if self.memory_ready else (),
            self.context.get("session_link"),self.evaluation.effect,self.setup_aux,
            self.options if self.advice and self.options and self.options[0]==self.advice else (),
            self._quality_summary(), measured_laps=self.measured_laps,
            practice_completed=max(0,len(self.lap_marks)-1))


def independent_practice_advice(advice):
    """Measured session facts survive missing setup packets, not owner changes."""
    return (advice is not None and len(advice.evidence)>=2
            and advice.evidence[0]=="live_stint_report"
            and advice.evidence[1]!="setup_pace")


def decision_for(state):
    if (state is None or state.program is None or state.advice is None
            or not 1<=len(state.options)<=6 or state.options[0]!=state.advice
            or state.advice.kind=="test"):
        return None
    # These structures are internal, not user- or model-authored.
    if any(a.owner!=state.owner or a.setup_id!=state.setup_id or a.kind!=state.advice.kind
           or a.kind not in ("observation","result") or len(a.text)>400 for a in state.options):
        return None
    context=dict(stage=state.program.stage,focus=state.program.focus,
                 observed_run=state.program.observed_run,previous_practice_notes=len(state.previous_notes),
                 evidence_quality=state.analysis_summary,
                 measured_laps=state.measured_laps)
    if state.advice.kind=="result" and state.effect:
        e=state.effect
        context.update(pace=e.pace_status,delta_ms=e.delta_ms,wear=e.wear_status,
                       local_counts=e.local_counts,changes=len(e.changes))
    choices=tuple(dict(index=i,code=a.code,repeat_laps=len(a.support),region_m=a.region_m,
                       observation=a.detail,measured_events=a.measured_events,
                       radio=a.text) for i,a in enumerate(state.options))
    a=state.advice
    return Decision((a.owner,a.setup_id,a.lap,a.created_at,a.kind),context,choices)


class LiveSetupWorker:
    def __init__(self,*,capacity=MAX_PENDING,ai=None):
        self.ai=ai
        self._queue=Queue(maxsize=capacity)
        self._lock=Lock()
        self._stop=Event()
        self._epoch=0
        self._owner=None
        self._latest=None
        self.error=None
        self._thread=Thread(target=self._loop,name="ARE-setup-live",daemon=True)
        self._thread.start()

    def offer(self,packet,now,owner,*,rewind_count=0,timeline_epoch=None,rewinds=()):
        if self._stop.is_set():
            return
        with self._lock:
            if owner!=self._owner:
                self._owner=owner
                self._epoch+=1
                self._latest=None
                if self.ai is not None:
                    self.ai.prepare(None)
            epoch=self._epoch
        if owner is None or len(packet)<29 or packet[6] not in PACKETS:
            return
        try:
            self._queue.put_nowait((epoch,packet,now,owner,rewind_count,timeline_epoch,rewinds))
        except Full:
            # Lose analysis rather than UDP/recording. All pending old epoch
            # packets become unusable; next successful offer starts afresh.
            with self._lock:
                if epoch==self._epoch:
                    self._epoch+=1
                    self._latest=None
                    self.error="Перегрузка анализа; сбор начат заново."
                    if self.ai is not None:
                        self.ai.prepare(None)

    def latest(self,now,owner):
        with self._lock:
            state=self._latest
            if (owner is None or owner!=self._owner or state is None
                    or not 0<=now-state.updated_at<=FRESH_SECONDS):
                return None
            if self.ai is None:
                return state
            state=replace(state,ai_activity=self.ai.activity)
            decision=decision_for(state)
            if decision is None:
                return state
            selection=self.ai.resolve(decision.token)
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
                text=action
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
        while not self._stop.is_set():
            try:
                token,packet,now,owner,rewind_count,timeline_epoch,rewinds=self._queue.get(timeout=.1)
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
                else:
                    # Missing/unknown target, new profile/stage or overflow:
                    # do not carry potentially abandoned completed evidence.
                    if last_owner is not None and owner!=last_owner:
                        if owner[0]!=last_owner[0] or owner[2]!=last_owner[2]:
                            core.memory=WeekendMemory()
                        elif owner[1]==last_owner[1] and rewind_count>last_rewind:
                            core.memory.invalidate_session(owner[1],last_link)
                    core.reset(owner)
                    if last_owner!=owner:
                        last_link=None
                last_owner=owner
                epoch=token
                previous_decision=None
                previous_advice=None
                last_ai_check=-float("inf")
            try:
                core.ingest(packet,now,owner)
                state=core.state()
                if core.context.get("session_link") is not None:
                    last_link=core.context["session_link"]
                last_rewind=rewind_count
                last_timeline=timeline_epoch
                last_ordinal=rewinds[-1][0] if rewinds else 0
            except (ValueError,TypeError,RuntimeError,OverflowError,struct.error):
                core.reset(owner)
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
                        if self._latest is None or advice is not previous_advice or (poll_ai and previous_decision is None):
                            decision=decision_for(state)
                            if decision is not None and decision.token!=previous_decision:
                                previous_decision=decision.token if self.ai.offer(decision) else None
                            elif decision is None and previous_decision is not None:
                                self.ai.cancel_decision()
                                previous_decision=None
                            previous_advice=advice
                    self._latest=state

    def close(self):
        self._stop.set()
        with self._lock:
            self._epoch+=1
            self._latest=None
            self._owner=None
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
    if v.get("session_type_id") not in PRACTICE or v.get("safety_car")!=0:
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
    traffic_ok=(state.traffic==CLEAR or state.advice.kind!="test")
    return (traffic_ok and state.traffic_at is not None
            and 0<=now-state.traffic_at<=.5 and v.get("pit_status")==0
            and v.get("driver_status") in (1,4) and v.get("speed",0)>=80
            and abs(v.get("steer",1))<=.08 and v.get("brake",1)<=.1
            and v.get("throttle",0)>=.35)
