"""Practice priorities and bounded weekend observations, never setup permissions."""
from dataclasses import dataclass, replace
from copy import copy
from setup_traffic import CLEAR
from statistics import median
import math
from weekend_engineering import PRACTICE, SPRINT_QUALIFYING, weekend_key

LABELS = {
    "balance": "Баланс и управляемость",
    "race": "Гоночный темп и шины",
    "qualifying": "Подготовка быстрого круга",
    "combined": "Комбинированная подготовка",
}
OBJECTIVES = {
    "balance": "Проверяем баланс на входе, в повороте и на выходе; ищем повторяемые реакции машины.",
    "race": "Проверяем устойчивость темпа, расход топлива и темп износа шин в серии.",
    "qualifying": "Проверяем повторяемость быстрых кругов и потери на конкретных участках.",
    "combined": "Совмещаем баланс, темп и ресурс шин; приоритет полезной проверке за оставшееся время.",
}
STAGE_NAMES={1:"FP1",2:"FP2",3:"FP3",4:"Короткая практика"}
# These are ARE priorities, not FIA practice rules or mandatory driver plans.
def practice_program(context, laps=()):
    stage = context.get("session_type")
    if stage not in PRACTICE:
        return None
    schedule = context.get("schedule", ())
    nominal = ("combined" if stage == 4 or any(s in SPRINT_QUALIFYING for s in schedule)
               else {1:"balance", 2:"race", 3:"qualifying"}[stage])
    # Only actual, consecutive comparable LIVE laps can override the default.
    # Estimate remaining laps from measured consumption, not a universal kg
    # threshold. A short run with low fuel is not proof of qualifying intent.
    from setup_corner_phases import matched_run
    try:
        from setup_diagnostics import diagnostic_baseline
        window=tuple(laps)[-3:]
        clean = matched_run(window, live_observation=True, local_traffic=True) or diagnostic_baseline(window)
    except (ValueError, TypeError):
        clean = ()
    mode = "unconfirmed"
    if clean and all(l.resources and l.resources.fuel_used_kg is not None
                     and l.resources.fuel_used_kg > .05 for l in clean):
        burn = median(l.resources.fuel_used_kg for l in clean)
        remaining = clean[-1].fuel_start_kg / burn
        if remaining >= 8:
            mode = "long_fuel"
        elif remaining <= 3:
            mode = "low_fuel"
    focus = {"long_fuel":"race", "low_fuel":"qualifying"}.get(mode,nominal)
    return PracticeProgram(stage,nominal,focus,mode)


@dataclass(frozen=True)
class PracticeProgram:
    stage: int
    nominal: str
    focus: str
    observed_run: str

    @property
    def label(self):
        # The programme is a distinct session objective; observed fuel
        # only adapts the task, never turns FP1/FP3 into FP2.
        return LABELS[self.nominal]

    @property
    def objective(self):
        return OBJECTIVES[self.nominal]

    def diagnosis_order(self,d):
        tyre=d.code.startswith("tyre_")
        if self.nominal=="race":
            preferred=tyre
        elif self.nominal=="qualifying":
            preferred=not d.code.startswith("tyre_wear_")
        elif self.nominal=="balance":
            preferred=not tyre
        else:
            preferred=(tyre if self.observed_run=="long_fuel" else not tyre
                       if self.observed_run=="low_fuel" else True)
        return (not bool(d.corroboration),not preferred,-len(d.evidence),d.first_bin,d.code)

    def hypothesis_priority(self,h):
        wear=h.primary_metric=="wear_delta_pp_per_lap"
        thermal=h.signal.startswith("tyre_surface_")
        driving=not (wear or thermal)
        brake_exit=h.phase in ("approach_braking","turn_entry","turn_exit","exit_acceleration")
        if self.nominal=="balance":
            return 0 if driving else 1 if thermal else 2
        if self.nominal=="race":
            return 0 if wear else 1 if thermal else 2
        if self.nominal=="qualifying":
            return 0 if driving and brake_exit else 1 if driving else 2 if thermal else 3
        if self.observed_run=="long_fuel":
            return 0 if wear else 1
        if self.observed_run=="low_fuel":
            return 0 if driving else 1
        return 0 # combined: independently stronger evidence first

    def progress_priority(self,topic):
        if topic=="setup_pace":
            return 0
        if self.nominal=="race":
            return 1 if topic in ("fuel","wear") else 2 if topic=="pace" else 3
        if self.nominal=="qualifying":
            return 1 if topic=="local_pace" else 2 if topic=="pace" else 3
        if self.nominal=="balance":
            return 1 if topic.startswith("driving_") else 2 if topic=="local_pace" else 3
        return 1 if topic.startswith("driving_") or topic=="local_pace" else 2


def time_for_new_experiment(context,laps):
    """Only a positive observed timer constrains planning. A fresh test
    needs an inlap, an outlap, three timed laps and a small garage margin.
    It is a planning estimate, not a prediction of the session end."""
    left=context.get("time_left_s")
    times=[l.lap_time_ms for l in laps[-3:] if l.lap_time_ms and not
           {"pit_or_non_flying","partial_start","partial_finish","invalid_or_unknown",
            "caution","caution_or_unknown"}.intersection(l.exclusions)]
    return not (type(left) in (int,float) and left>0 and times
                and left<5*median(times)/1000+30)


@dataclass(frozen=True)
class PracticeNote:
    uid: str
    stage: int
    session_link: int
    setup_id: str
    code: str
    region_m: tuple
    support: int
    source_end: int | None = None
    effect: tuple = ()


@dataclass(frozen=True)
class WeekendLap:
    uid: str
    stage: int
    session_link: int
    lap: int
    source_end: int
    setup_id: str | None
    auxiliary: tuple | None
    lap_time_ms: int | None
    eligible: bool
    exclusions: tuple
    weather: int | None
    compound: int | None
    fuel_start_kg: float | None
    tyre_age: int | None
    fuel_used_kg: float | None
    wear_delta_pp: tuple | None
    temperature: tuple | None
    assists: tuple | None = None


@dataclass(frozen=True)
class WeekendExperiment:
    uid: str
    stage: int
    session_link: int
    opening_sequence: int
    generation: int
    setup_id: str
    variant_id: str | None
    auxiliary: tuple
    parameter: str
    signal: str
    region: tuple
    status: str
    before: float | None
    requested_after: float | None
    confirmed_after: float | None
    outcome: str
    weather: int | None
    compound: int | None
    temperature: tuple
    assists: tuple
    source_ends: tuple
    game_seconds: float
    detail: str
    alternative: str = ""
    origin: str = "live"
    rollback_status: str = ""
    rollback_sequence: int | None = None

    @property
    def identity(self):
        return (self.uid,self.session_link,self.generation,self.opening_sequence,
                self.setup_id,self.parameter,self.signal,self.region)


class WeekendMemory:
    """Bounded, verified-weekend history, not cross-session A/B authority.

    Store compact completed laps and immutable experiment transitions. The
    running engineer does not carry an executable plan to another session.
    Unknown identity suspends access instead of erasing verified history.
    """
    def __init__(self):
        self.key=None
        self.notes=[]
        self.laps=[]
        self.experiments=[]
        self.active=False
        self._layout=None

    def bind(self, profile, context, team):
        key=weekend_key(profile,context,team)
        self.active=key is not None
        if key is None:
            return False
        length=context.get("track_length_m")
        sectors=context.get("sector_starts_m")
        old=self._layout
        layout_changed=(old is not None and ((length is not None and old[0] is not None
            and length!=old[0]) or (sectors is not None and old[1] is not None
            and any(abs(a-b)>2 for a,b in zip(sectors,old[1])))))
        if key!=self.key or layout_changed:
            self.notes.clear();self.laps.clear();self.experiments.clear()
            self.key=key
            self._layout=None
        old=self._layout or (None,None)
        self._layout=(length if length is not None else old[0],
                      sectors if sectors is not None else old[1])
        return True

    def _current(self,uid,context):
        return (self.active and self.key is not None and context.get("session_uid",uid)==uid
                and context.get("session_type") in PRACTICE and context.get("session_link")
                and weekend_key(self.key[0],context,self.key[1])==self.key)

    def invalidate_session(self,uid,link=None):
        for rows in (self.notes,self.laps,self.experiments):
            rows[:]=[n for n in rows if not (n.uid==uid and (link is None or n.session_link==link))]

    def rewind(self,uid,link,retained_ends,*,target=None):
        def other(n):
            return n.uid!=uid or (link is not None and n.session_link!=link)
        self.notes[:]=[n for n in self.notes if other(n) or n.source_end in retained_ends]
        self.laps[:]=[n for n in self.laps if other(n) or n.source_end in retained_ends]
        self.experiments[:]=[n for n in self.experiments if other(n) or
            (target is not None and n.game_seconds<target and
             all(e in retained_ends for e in n.source_ends))]

    def remember_effect(self,uid,context,setup_id,outcome):
        if not self._current(uid,context) or outcome.status!="observed" or not outcome.source_ranges:
            return
        m=outcome.parameter_effect
        effect=(outcome.pace_status,outcome.wear_status,
                m.parameter if m else None,m.status if m else None)
        note=PracticeNote(uid,context["session_type"],context["session_link"],setup_id,
            "effect:"+str(outcome.change_sequence),m.region_m if m else (),
            len(outcome.variant_laps),max(r[-1] for r in outcome.source_ranges),effect)
        self.notes[:]=[n for n in self.notes if (n.uid,n.session_link,n.code,n.source_end)!=(uid,note.session_link,note.code,note.source_end)]
        self.notes.append(note)
        del self.notes[:-64]

    def remember(self,uid,context,setup_id,code,region,support,*,source_end=None):
        if not self._current(uid,context) or len(support)<3:
            return
        note=PracticeNote(uid,context["session_type"],context["session_link"],
                          setup_id,code,region,len(support),source_end)
        self.notes[:]=[n for n in self.notes if
                      (n.uid,n.session_link,n.setup_id,n.code,n.region_m,n.source_end)!=
                      (note.uid,note.session_link,note.setup_id,note.code,note.region_m,note.source_end)]
        self.notes.append(note)
        del self.notes[:-64]

    @staticmethod
    def _lap_context_matches(lap,context):
        fields=("packet_format","game_build","formula","game_mode","rule_set","equal_car",
                "season_link","weekend_link","session_link","session_type","circuit_id","spectating","network_game")
        return (lap.context==tuple(context.get(k) for k in fields)
                and lap.track_length_m==context.get("track_length_m"))

    def remember_lap(self,uid,context,lap):
        if not self._current(uid,context) or lap.source!="LIVE_RAW" or (
                lap.profile_id,lap.session_uid)!=(self.key[0],uid) or not self._lap_context_matches(lap,context):
            return
        blocked={"partial_start","partial_finish","distance_regression","pit_or_non_flying",
                 "invalid_or_unknown","lap_time","caution","caution_or_unknown"}
        if blocked.intersection(lap.exclusions) or not lap.lap_time_ms:
            return
        c,r=lap.conditions,lap.resources
        if c is not None and c.team_id!=self.key[1]:
            return
        note=WeekendLap(uid,context["session_type"],context["session_link"],lap.lap,
            lap.end_sequence,lap.setup_id,c.auxiliary_setup if c else None,lap.lap_time_ms,
            lap.eligible,lap.exclusions,lap.weather,lap.compound,lap.fuel_start_kg,lap.tyre_age_start,
            r.fuel_used_kg if r else None,r.wear_delta_pp if r else None,c.temperature_range if c else None,
            c.environment[2:] if c else None)
        if not any((l.uid,l.session_link,l.source_end)==(uid,note.session_link,note.source_end) for l in self.laps):
            self.laps.append(note)
            del self.laps[:-240]

    def remember_review(self,owner,context,review,game):
        if review is None or review.owner!=owner or not self._current(owner[1],context):
            return
        from live_setup_evaluation import PracticeCycle
        for option in review.options:
            h=option.hypothesis
            # An analytical question is not a command: no target or edit.
            question=PracticeCycle(owner,h,review.baseline,"question",review.created_at,review.created_at,
                review.baseline[-1].end_sequence,source_ranges=h.source_ranges)
            self.remember_experiment(owner,context,question,game)

    def remember_experiment(self,owner,context,plan,game):
        if (plan is None or plan.owner!=owner or not self._current(owner[1],context)
                or not plan.baseline or not math.isfinite(game)):
            return
        h=plan.hypothesis;first=plan.baseline[0];c=first.conditions
        if (c is None or c.team_id!=self.key[1] or not plan.source_ranges
                or (first.profile_id,first.session_uid)!=(owner[0],owner[1])
                or not all(self._lap_context_matches(l,context) for l in plan.baseline)):
            return
        after=plan.probe.after if plan.probe else None
        # A provisional garage candidate is not actual flying confirmation.
        confirmed=bool(plan.confirmed and plan.variant_id is not None)
        note=WeekendExperiment(owner[1],context["session_type"],context["session_link"],
            plan.opening_sequence,owner[3],first.setup_id,plan.variant_id if confirmed else None,
            c.auxiliary_setup,h.parameter,h.signal,h.region_m,plan.stage,
            plan.probe.before if plan.probe else None,after,after if confirmed else None,
            plan.outcome,first.weather,first.compound,c.temperature_range,c.environment[2:],
            tuple(end for _,_,end in plan.source_ranges),game,plan.result or h.rationale,plan.review_alternative,
            rollback_status=plan.rollback_status,rollback_sequence=plan.rollback_sequence)
        prior=next((n for n in reversed(self.experiments) if n.identity==note.identity),None)
        if prior is None or replace(prior,game_seconds=game)!=note:
            self.experiments.append(note)
            del self.experiments[:-96]

    def _previous(self,rows,uid,context):
        stage=context.get("session_type")
        if not self._current(uid,context) or stage not in (2,3):
            return ()
        # Distinct links AND a known earlier practice stage. Repeated FP1 or
        # an ambiguous link does not make another session a valid history.
        return tuple(n for n in rows if n.stage<stage and n.session_link!=context.get("session_link"))

    def previous(self,uid,context):
        latest={}
        for n in self._previous(self.notes,uid,context):
            latest[n.uid,n.session_link,n.setup_id,n.code,n.region_m]=n
        return tuple(sorted(latest.values(),key=lambda n:(n.stage,n.source_end or 0)))

    def previous_laps(self,uid,context):
        return self._previous(self.laps,uid,context)

    def previous_experiments(self,uid,context):
        latest={}
        for n in self._previous(self.experiments,uid,context):
            latest[n.identity]=n
        return tuple(sorted(latest.values(),key=lambda n:(n.stage,n.game_seconds)))

    def context_for(self,uid,context,setup_id,aux):
        """Anonymised summaries; historical observations only. Prior
        conditions remain explicitly separate, car revision unconfirmed."""
        rows=self.previous_experiments(uid,context)
        def same(n):
            return bool(setup_id and aux is not None and aux==n.auxiliary
                        and setup_id in (n.setup_id,n.variant_id))
        recent=sorted(rows,key=lambda n:(same(n),n.stage,n.game_seconds))[-3:]
        tests=tuple(dict(stage=n.stage,parameter=n.parameter,signal=n.signal,region_m=n.region,
            status="finished" if n.status=="result" else "unfinished",outcome=n.outcome or "unresolved",
            rollback_status=n.rollback_status,
            before=n.before,requested_after=n.requested_after,confirmed_after=n.confirmed_after,
            same_configuration=same(n),configuration_role=("variant" if same(n) and setup_id==n.variant_id
                else "baseline" if same(n) else "different_or_unknown"),
            measured_result=n.detail[:180] if n.status=="result" else None,weather=n.weather,compound=n.compound,
            temperature_c=n.temperature,assists=n.assists)
            for n in recent)
        lap_notes=self.previous_laps(uid,context)
        summaries=[]
        for stage in sorted({n.stage for n in lap_notes}):
            group=[n for n in lap_notes if n.stage==stage]
            # Descriptive; no cross-session tempo differences/causality.
            exact=[n for n in group if setup_id and n.setup_id==setup_id and n.auxiliary==aux and aux is not None]
            fuel=[n.fuel_used_kg for n in group if n.fuel_used_kg is not None]
            wear=[n.wear_delta_pp for n in group if n.wear_delta_pp is not None]
            summaries.append(dict(stage=stage,timed_laps=len(group),clean_laps=sum(n.eligible for n in group),
                best_ms=min(n.lap_time_ms for n in group),same_configuration_laps=len(exact),
                fuel_samples=len(fuel),median_fuel_kg=round(median(fuel),3) if fuel else None,
                wear_samples=len(wear),median_wear_pp=tuple(round(median(w[i] for w in wear),3)
                    for i in range(4)) if wear else None))
        observations=tuple(dict(stage=n.stage,code=n.code,region_m=n.region_m,support=n.support,
            effect=n.effect,same_visible_setup=bool(setup_id and n.setup_id==setup_id))
            for n in self.previous(uid,context)[-2:])
        return dict(prior_experiments=tests,prior_sessions=tuple(summaries[-2:]),prior_observations=observations,
                    cross_session_comparable=False,car_revision_confirmed=False)

    def hypothesis_history_priority(self,uid,context,setup_id,aux,h):
        if not setup_id or aux is None:
            return 1
        matching=[n for n in self.previous_experiments(uid,context)
            if n.parameter==h.parameter and n.signal==h.signal and n.region==h.region_m
            and n.auxiliary==aux and setup_id in (n.setup_id,n.variant_id)]
        if not matching:
            return 1
        # Reinvestigate a genuinely unresolved question on fresh evidence;
        # do not prioritize the same finished experiment as if it were new.
        previous=matching[-1]
        return (2 if previous.status=="result" and previous.confirmed_after is not None and
            previous.outcome in ("keep_for_check","revert_for_check") else 0)


def race_resource_observation(laps):
    """Only repeatable measured axle wear asymmetry, no optimum invented."""
    if len(laps)!=3 or any(not l.eligible or l.resources is None or
                           l.resources.wear_delta_pp is None for l in laps):
        return None
    deltas=[l.resources.wear_delta_pp for l in laps]
    gaps=[(w[0]+w[1]-w[2]-w[3])/2 for w in deltas]
    # Conservative experimental trigger, compared within this stint only.
    if min(gaps)>=1.:
        return "rear_wear", "На этой серии задние шины изнашиваются заметно быстрее передних. Старайся плавнее открывать газ."
    if max(gaps)<=-1.:
        return "front_wear", "На этой серии передние шины изнашиваются заметно быстрее задних. Старайся не перегружать переднюю ось."
    return None


# D2–D4: bounded practice-cycle decisions; no game or audio writes.
@dataclass(frozen=True)
class DriverCheck:
    setup_id: str | None
    region: tuple
    opening_lap: int
    opening_sequence: int
    index: int
    baseline: tuple


def start_exit_check(laps,setup_id,region,events):
    """Freeze a measured baseline; only positive local acceleration samples."""
    if not events or not laps or not region:
        return None
    indices={int(e.distance_m//50) for e in events}
    if len(indices)!=1:
        return None
    index=next(iter(indices))
    # Prior event may be in traffic. Require the input itself to be measured;
    # compare later only on clearly observed free-track opportunities.
    support={e.lap for e in events}
    baseline=tuple(l for l in laps if l.lap in support)
    if len(baseline)<2:
        return None
    return DriverCheck(setup_id,region,laps[-1].lap,laps[-1].end_sequence,index,
                       tuple(l.lap for l in baseline))


def check_exit(check,laps):
    """Two fresh clear, positively measured acceleration opportunities.
    Missing event alone is never improvement; no mechanical cause inferred.
    """
    from live_setup_evaluation import _exit_pair
    selected=[l for l in laps if l.start_sequence>=check.opening_sequence
              and l.setup_id==check.setup_id]
    if len(selected)<2:
        return None
    selected=selected[-2:]
    blocked={"partial_start","partial_finish","distance_gap","distance_regression",
             "pit_or_non_flying","invalid_or_unknown","caution","caution_or_unknown",
             "damage_or_unknown","setup_missing_or_changed"}
    if selected[1].lap!=selected[0].lap+1 or any(blocked.intersection(l.exclusions) for l in selected):
        return None
    pairs=[_exit_pair(l,check.index) for l in selected]
    if any(p is None for p in pairs):
        return None
    a,b=pairs
    if (abs(a[0].speed_kph-b[0].speed_kph)>10 or abs(a[0].steer-b[0].steer)>.15
            or abs(a[0].throttle-b[0].throttle)>.15):
        return None
    count=sum(p[2] for p in pairs)
    text=(f"На свободной трассе повторный сброс газа зафиксирован на {count} из двух проверенных кругов. "
          +("Сброс не повторился. Продолжай в том же ритме." if not count else
            "Причину ещё проверяем; не меняем сетап только по этому признаку."))
    return text,tuple(selected),tuple((l.lap,round(p[1].distance_m,1),round(p[1].speed_kph,1),
        (("throttle_drop",round(p[0].throttle-p[1].throttle,3)),),CLEAR)
        for l,p in zip(selected,pairs))


def selected_invitation(state):
    """AI selection/fallback must be a still-qualified exact trial."""
    from setup_recommendation_gate import legacy_trial_ready
    if (state.analysis_disposition in ("pending","inspect","insufficient")
            or state.effect and state.effect.status=="collecting"
            or state.advice is not None and state.advice.kind=="result"):
        return None
    choices=(state.selected_trial,) if state.analysis_disposition=="directional_trial" else (
        *state.trial_options,state.ai_advice,state.advice)
    for a in choices:
        if (a is not None and a.owner==state.owner and a.setup_id==state.setup_id
                and a.kind=="test" and ":garage:" not in a.code and legacy_trial_ready(a.candidate)
                and a.candidate.live_owner==state.owner and a.candidate.setup_id==state.setup_id
                and a.parameter==a.candidate.parameter and a.direction==a.candidate.direction):
            return a
    return None


def box_invitation(a):
    """Directional, never numerical before existing attested garage gate."""
    from setup_knowledge import CONTROLS
    title=CONTROLS[a.parameter].title.lower()
    verb="увеличение" if a.direction=="increase" else "уменьшение"
    location=getattr(a,"location",None)
    where=location.text if location else "Точное место не подтверждено."
    rationale=(a.detail or a.candidate.rationale).strip()
    if len(rationale)>160:
        rationale=a.candidate.rationale[:155].rstrip()+"."
    text=(f"{where} {rationale} В конце круга вернись в боксы. "
          f"Проверим {verb} настройки «{title}», если она доступна. "
          "Затем три сопоставимых круга.")
    if len(text)>400:
        text=(f"{where} В конце круга вернись в боксы. Проверим {verb} настройки «{title}», "
              "если она доступна. Затем три сопоставимых круга.")
    return replace(a,code=a.code+":box:"+a.parameter+":"+a.direction,
                   text=text,evidence=a.evidence+("practice_box_invitation",))


def plan_status(state):
    if getattr(state,"practice_review",None) is not None:
        return "ИИ сравнивает измеренные гипотезы; продолжай текущий выезд без изменений."
    p=getattr(state,"practice_plan",None)
    if p is not None:
        from setup_knowledge import CONTROLS
        name=CONTROLS[p.hypothesis.parameter].title
        progress={"baseline":"Контрольный выезд: три зачётных круга без изменений.",
                  "box":"Вызов в боксы: один проверочный шаг, затем три зачётных круга.",
                  "trial":"Проверка варианта: собираем сопоставимые зачётные круги.",
                  "result":"Проверка завершена: "+p.result}[p.stage]
        if p.rollback_status=="requested":
            progress+=" Ожидаем подтверждение возврата исходного сетапа."
        elif p.rollback_status in ("restored","superseded","not_confirmed"):
            progress="Предыдущий результат: "+p.result+" Статус возврата: "+{
                "restored":"исходный сетап подтверждён на трассе.",
                "superseded":"обнаружен другой сетап, возврат не подтверждён.",
                "not_confirmed":"исходный сетап не подтверждён."}[p.rollback_status]
        origin=("ИИ: выбран проверочный тест. " if "practice_model_v3" in p.review_evidence else
                "Без ИИ: проверка по измеренным правилам. " if "practice_rule_fallback" in p.review_evidence else "")
        return f"Эксперимент · {name}. {origin}"+(
            "Повторная проверка вопроса предыдущей практики. " if p.historical_review else "")+progress
    if state.effect and state.effect.status=="collecting":
        return "Проверка нового сетапа: три сопоставимых круга."
    if getattr(state,"practice_results",()):
        return "Последний эксперимент: "+state.practice_results[-1].text
    if state.analysis_disposition=="pending":
        return "Проверяем инженерные гипотезы; продолжай текущую серию."
    if state.analysis_disposition in ("inspect","insufficient"):
        return "Проверка альтернативной причины без изменения настроек."
    if selected_invitation(state):
        return "Готов проверочный эксперимент: один параметр, три сопоставимых круга."
    if state.effect and state.effect.status=="observed":
        return "Эффект измерен: оцениваем показатели и компромиссы."
    focus=getattr(state.program,"nominal",None)
    return {"balance":"Баланс: стабильные точки торможения и прохождение поворотов.",
            "race":"Гоночная серия: темп, расход топлива, состояние шин.",
            "qualifying":"Быстрые круги: повторяемость торможений и выходов.",
            "combined":"Комбинированная серия: приоритет повторяемых проблем."}.get(focus,"")


def local_pace_gap(laps, *, descriptive=False):
    """Measured elapsed-time delta across the same local distance window.

    Compare the two most recent consecutive laps only, with same setup,
    measured start/end coordinates and clear surrounding traffic by default.
    Descriptive mode allows confounders, not a causal inference. Never
    extrapolate a whole-lap delta or say a setup caused the time difference.
    """
    from setup_corner_phases import _valid, _adjacent, classify_lap_phases
    from live_setup_evaluation import _paired_conditions
    from setup_traffic import event_state
    if len(laps)<2:
        return None
    a,b=laps[-2:]
    deny={"partial_start","partial_finish","distance_gap","distance_regression",
          "pit_or_non_flying","invalid_or_unknown","caution","caution_or_unknown",
          "damage_or_unknown","setup_missing_or_changed","setup_changed"}
    if descriptive:
        # Whole-lap sensor gaps and unverified conditions need not erase
        # independently measured local times; actual setup changes still veto.
        deny-= {"distance_gap","damage_or_unknown","setup_missing_or_changed"}
    if (a.setup_id!=b.setup_id or (not descriptive and
            (a.setup_id is None or a.conditions is None or b.conditions is None))
            or a.context!=b.context or a.weather!=b.weather or a.compound!=b.compound
            or not a.lap_time_ms or not b.lap_time_ms or b.lap!=a.lap+1
            or (a.profile_id,a.recording_id,a.session_uid,a.player_index)!=(b.profile_id,b.recording_id,b.session_uid,b.player_index)
            or a.end_sequence>b.start_sequence or any(deny.intersection(l.exclusions) for l in (a,b))
            or (not descriptive and not _paired_conditions((a,),(b,),regional=True))):
        return None
    am={p.bin_index:p for p in a.samples if _valid(p,a)}
    bm={p.bin_index:p for p in b.samples if _valid(p,b)}
    phases={p.bin_index:p.phase for w in classify_lap_phases(b).windows for p in w.points}
    possible=[]
    for i in sorted(set(am)&set(bm)):
        ids=range(i,i+4)
        if any(j not in am or j not in bm for j in ids):
            continue
        x,y=[am[j] for j in ids],[bm[j] for j in ids]
        if not all(_adjacent(z[j],z[j+1]) for z in (x,y) for j in range(3)):
            continue
        if not descriptive and any(event_state(l.traffic_bins,j,radius=1)!=CLEAR for l in (a,b) for j in ids):
            continue
        mismatch=[abs(x[j].distance_m-y[j].distance_m) for j in (0,3)]
        if max(mismatch)>8:
            continue
        # Conservative boundary mismatch bound based on minimum measured speed.
        min_mps=min(p.speed_kph for p in x+y)/3.6
        if min_mps<15:
            continue
        old=x[-1].game_seconds-x[0].game_seconds
        new=y[-1].game_seconds-y[0].game_seconds
        delta=new-old
        if delta<=.15+sum(mismatch)/min_mps or delta>3:
            continue
        phase=phases.get(i+1) or phases.get(i+2)
        if not phase and not descriptive:
            continue
        possible.append((delta,(i*50,(i+4)*50),phase,old,new,a,b))
    return max(possible,key=lambda p:p[0]) if possible else None


def local_pace_interval(region,laps):
    """The timing window is anchored at the first and LAST measured sample.
    The final 50 m bin's far edge was not timed. Keep the full bin range
    for provenance/traffic checks, and use measured endpoints for the
    numbered corner/transition projection.
    """
    from setup_corner_phases import _valid
    if not isinstance(region,tuple) or len(region)!=2 or len(laps)!=2:
        return region
    i=region[0]//50;j=region[1]//50-1
    starts=[];ends=[]
    for lap in laps:
        points={p.bin_index:p for p in lap.samples if _valid(p,lap)}
        if i not in points or j not in points:
            return region
        starts.append(points[i].distance_m);ends.append(points[j].distance_m)
    return (min(starts),max(ends)) if max(ends)>min(starts) else region


# Finite LIVE stint controller. Fuel/time estimates are independent of setup/traffic
# validity; they are not guarantees or game writes. Kept in this practice module
# to fit the published Launcher signed-source inventory without raising its cap.
MAX_MEASURED_LAPS = 3
BURN_MARGIN = 1.15
RETURN_LAPS = 1.5
GARAGE_MARGIN_S = 30.
BLOCKED_FUEL = frozenset(("pit_or_non_flying", "partial_start", "partial_finish",
                          "distance_regression", "distance_gap", "lap_time"))
STINT_OBJECTIVES = {
    1: "Собираем исходные замеры баланса на входе, в повороте и на выходе.",
    2: "Собираем исходные замеры темпа, расхода и износа шин.",
    3: "Собираем исходные замеры быстрых кругов и стабильности торможения.",
    4: "Собираем исходные замеры баланса и ресурса шин.",
}


def _stint_finite(value, low, high):
    return type(value) in (int,float) and math.isfinite(value) and low<=value<=high


@dataclass(frozen=True)
class StintBudget:
    fuel_kg: float
    burn_kg: float | None
    lap_seconds: float | None
    time_left_s: float | None
    fuel_laps: int | None
    time_laps: int | None
    sources: tuple

    @property
    def extra_laps(self):
        limits=[n for n in (self.fuel_laps,self.time_laps) if n is not None]
        return min(limits) if self.fuel_laps is not None and limits else None


def estimate_budget(fuel, left, laps):
    if not _stint_finite(fuel,0,200):
        return None
    # Use the largest of the most recent three real full-lap deltas, with
    # an explicit uncertainty margin. Traffic/invalid timing does not
    # erase physically measured fuel consumption. A refuel cannot count.
    measured=[l for l in laps[-8:] if l.game_completed and l.resources
              and not BLOCKED_FUEL.intersection(l.exclusions)
              and "fuel" not in l.resources.changes
              and _stint_finite(l.resources.fuel_used_kg,.05,20)][-3:]
    burn=max((l.resources.fuel_used_kg for l in measured),default=None)
    timed=[l.lap_time_ms/1000 for l in laps[-3:] if l.game_completed
           and not BLOCKED_FUEL.intersection(l.exclusions)
           and _stint_finite(l.lap_time_ms,30000,600000)]
    seconds=max(timed,default=None)
    left=left if _stint_finite(left,0,86400) and left>0 else None
    fuel_laps=max(0,math.floor(fuel/(burn*BURN_MARGIN)-RETURN_LAPS)) if burn else None
    time_laps=max(0,math.floor((left-GARAGE_MARGIN_S)/seconds-RETURN_LAPS)) if seconds and left is not None else None
    return StintBudget(fuel,burn,seconds,left,fuel_laps,time_laps,
                       tuple((l.lap,l.start_sequence,l.end_sequence) for l in measured))


def comparable_trial_fuel(laps):
    """Can the pinned first timed-lap fuel support a repeat of three
    measured laps plus the same conservative return reserve? This is only
    an estimate from observed consumption; the actual sortie is checked
    continuously and garage fuel must additionally cover the outlap.
    """
    if not laps:
        return None
    return estimate_budget(laps[0].fuel_start_kg,None,laps)


@dataclass(frozen=True)
class StintTask:
    token: int
    phase: str
    lap: int
    at: float
    text: str
    budget: StintBudget
    measurements: int

    @property
    def mandatory(self):
        return self.phase in ("fuel_box","time_box")

    @property
    def returning(self):
        return self.mandatory or self.phase=="review_box"


class PracticeStintPlanner:
    def __init__(self):
        self.token=None
        self.first_lap=None
        self.started_sequence=None
        self.completed=0
        self.last_end=0
        self._task=None
        self.available=False
        self.started_game=None
        self.budget=None

    def checkpoint(self):
        return copy(self)  # task and budget are immutable

    @property
    def task(self):
        return self._task if self.available else None

    @property
    def return_required(self):
        return bool(self._task and self._task.returning)

    def invalidate(self):
        # A signal gap is not a new sortie. Revalidate on fresh packets,
        # but do not erase a pending return or issue a second initial task.
        self.available=False
        self.budget=None

    def rewind(self, target, retained):
        if self.started_game is None or self.started_game>=target:
            return PracticeStintPlanner()
        p=self.checkpoint()
        p._task=None  # no resource estimate from the abandoned branch
        p.invalidate()
        p.completed=len({l.lap for l in retained if p._counts(l)})
        p.last_end=max([p.started_sequence]+[l.end_sequence for l in retained])
        return p

    def _counts(self,row):
        return (row.end_sequence>self.started_sequence and row.lap>=self.first_lap
                and row.game_completed and "pit_or_non_flying" not in row.exclusions)

    def observe(self, *, now, sequence, lapdata, speed, fuel, context, laps, plan=None, review=None, game=None):
        driver=lapdata.get("driver_status")
        pit=lapdata.get("pit_status")
        lap=lapdata.get("lap")
        stage=context.get("session_type")
        if driver==0 and _stint_finite(speed,0,2) and stage in STINT_OBJECTIVES:
            self.token=self.first_lap=self.started_sequence=None
            self._task=None
            self.available=False
            self.started_game=None
            self.completed=0
            self.last_end=0
            self.budget=estimate_budget(fuel,context.get("time_left_s"),laps)
            return
        if (driver not in (1,4) or pit!=0 or stage not in STINT_OBJECTIVES
                or not _stint_finite(lap,1,255) or lap!=int(lap)):
            self.invalidate()
            return
        budget=estimate_budget(fuel,context.get("time_left_s"),laps)
        self.budget=budget
        if budget is None:
            self.invalidate()
            return
        self.available=True
        lap=int(lap)
        if self.token is None:
            self.token=self.started_sequence=sequence
            self.first_lap=lap
            self.started_game=game
            self.last_end=sequence
        # Bound the sortie by actual completed flying laps, including invalid
        # or partially measured ones. Neither proves comparable setup data.
        for row in laps:
            if row.end_sequence>self.last_end:
                if self._counts(row):
                    self.completed+=1
                self.last_end=row.end_sequence
        # An already announced return is not rescinded by a rolling estimate.
        prior=self._task
        # Pending review or a baseline/trial needs enough resources for its
        # finite remaining task; an actual box invitation needs only return.
        remaining=0
        if plan and (plan.stage=="trial" or plan.stage=="baseline" and plan.garage_sequence is not None):
            remaining=max(1,3-plan.completed)
        elif review is not None:
            # A pending model can choose a garage experiment instead; don't
            # pre-empt it just because a new 3-lap *baseline* might not fit.
            remaining=0
        fuel_short=(budget.fuel_laps is not None and budget.fuel_laps<max(1,remaining))
        time_short=(budget.time_laps is not None and budget.time_laps<max(1,remaining))
        # One mandatory return remains outstanding until a confirmed garage.
        # A time warning adds no action after a fuel warning. Fuel can still
        # escalate an earlier time-only warning because it is the urgent risk.
        if prior and prior.mandatory and (prior.phase=="fuel_box" or not fuel_short):
            return
        if fuel_short:
            phase="fuel_box"
            text=("Топлива на продолжение задания с запасом на возвращение не хватает. "
                  "В конце этого круга вернись в боксы. Новую серию не начинай.")
        elif time_short:
            phase="time_box"
            text=("Времени на продолжение задания и возвращение не хватает. "
                  "В конце этого круга вернись в боксы. Новую серию не начинай.")
        elif plan and plan.stage in ("box","trial","baseline"):
            self._task=None
            return
        elif self.completed>=MAX_MEASURED_LAPS:
            phase="review_box"
            text=("Запланированные круги серии завершены. В конце круга вернись в боксы. "
                  "Сверим баланс, темп и ресурс перед следующим выездом." if stage in (1,4)
                  else "Запланированные круги серии завершены. В конце круга вернись в боксы. Подведём итог темпа и ресурса.")
        elif budget.burn_kg is None:
            phase="measure"
            text=STINT_OBJECTIVES[stage]+" Закончи один зачётный круг; уточню расход и длину серии."
        else:
            phase="collect"
            count=min(MAX_MEASURED_LAPS-self.completed,budget.extra_laps or 0)
            # A nonzero remaining budget is proved above. Do not promise
            # that another lap is available if the model is unknown.
            if count<=0:
                self._task=None
                return
            text=STINT_OBJECTIVES[stage]+(" Проедь ещё один зачётный круг в стабильном ритме." if count==1
                                  else f" Проедь ещё {count} зачётных круга в стабильном ритме.")+" Затем примем решение о возвращении."
        if prior and prior.phase==phase:
            return
        self._task=StintTask(self.token,phase,lap,now,text,budget,self.completed)
