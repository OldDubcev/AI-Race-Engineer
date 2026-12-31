"""Automatic same-session setup follow-up, separate from attested Replay A/B.

No setup writes, permissions, causal optimization, inter-session comparison
or invented data. Finite windows and no opportunistic fastest-lap selection.
"""
from dataclasses import dataclass, replace
import math
from setup_ab_experiment import _trial, _measured, observed_pace, observed_wear, _fuel
from setup_corner_phases import _valid, _adjacent, classify_lap_phases, matched_run
from setup_diagnostics import observe_lap
from setup_telemetry import FIELDS
from setup_traffic import event_state, CLEAR

LAPS=3
MAX_WAIT_LAPS=8
MAX_WAIT_SECONDS=15*60
BASELINE_MAX_AGE_LAPS=3


def metric_label(metric,default="основной показатель"):
    labels={"steering_demand":"реакция машины на руль","rear_yaw":"стабильность кузова",
        "rear_rotation":"согласованность вращения колёс","braking_distance":"замедление при торможении",
        "brake_imbalance":"баланс вращения осей","front_contact":"показатель боковой нагрузки передней оси",
        "rear_contact":"показатель боковой нагрузки задней оси",
        "front_travel":"стабильность хода передней подвески","rear_travel":"стабильность хода задней подвески",
        "front_height_loss":"стабильность передней высоты","rear_height_loss":"стабильность задней высоты",
        "front_load_loss":"стабильность нагрузки передней оси","rear_load_loss":"стабильность нагрузки задней оси"}
    for w,label in zip(("rl","rr","fl","fr"),("задней левой","задней правой","передней левой","передней правой")):
        labels["contact_"+w]="показатель боковой нагрузки "+label+" шины"
        labels["thermal_"+w]="стабильность температуры "+label+" шины"
    return labels.get(metric,default)


@dataclass(frozen=True)
class LiveEffect:
    setup_id: str
    change_sequence: int
    status: str
    baseline_laps: tuple=()
    variant_laps: tuple=()
    changes: tuple=()
    pace_status: str | None=None
    delta_ms: float | None=None
    wear_status: str | None=None
    baseline_fuel_kg: float | None=None
    variant_fuel_kg: float | None=None
    local_counts: tuple=()
    reason: str=""
    source_ranges: tuple=()
    parameter_effect: object=None

    @property
    def summary(self):
        if self.status=="no_baseline":
            return "Сетап изменён. Нет достаточной исходной серии для сравнения."
        if self.status=="collecting":
            return (f"Новый сетап: кругов с данными {len(self.variant_laps)} / {LAPS}."
                    + (" "+self.reason+" Ждём новую серию." if self.reason else ""))
        if self.status=="incomparable":
            return "Эффект пока не подтверждён. "+self.reason
        items=[]
        if self.pace_status in ("observed_faster","observed_slower"):
            items.append(f"Темп: {self.delta_ms/1000:+.3f} с/круг")
        elif self.pace_status=="inconclusive":
            items.append("Темп: разница в пределах разброса")
        if self.wear_status:
            items.append("Износ: "+{"better":"меньше","worse":"больше","mixed":"разнонаправленный",
                                    "inconclusive":"без заметной разницы"}[self.wear_status])
        if self.local_counts:
            a,b=self.local_counts
            items.append(f"Сброс газа в проверенной зоне: {a}/{LAPS} → {b}/{LAPS} кругов")
        if self.parameter_effect is not None:
            from setup_knowledge import CONTROLS
            m=self.parameter_effect
            label={"better":"локальный показатель улучшился","worse":"локальный показатель ухудшился",
                   "mixed":"улучшение с компромиссом","guard_worse":"сопутствующий показатель ухудшился",
                   "inconclusive":"разница в пределах разброса"}[m.status]
            items.append(f"{CONTROLS[m.parameter].title}: {label} ({m.region_m[0]}–{m.region_m[1]} м)")
        if self.pace_status is None:
            items.append("Темп всей дистанции не сопоставлен")
        return "Сравнение серий: "+" · ".join(items)+". Не доказательство причинности."

    @property
    def radio_text(self):
        if self.status=="incomparable":
            return "Условия изменились. Пока не могу подтвердить эффект нового сетапа."
        if self.status!="observed":
            return None
        from engineer_conversation import radio_seconds
        if self.parameter_effect is not None:
            from setup_knowledge import CONTROLS
            m=self.parameter_effect
            name=CONTROLS[m.parameter].title.lower()
            where=""
            primary=metric_label(m.metric)
            guard=metric_label(m.guard_metric,"сопутствующий показатель")
            message={"better":f"{primary} — улучшение",
                "worse":f"{primary} — ухудшение",
                "mixed":f"{primary} — улучшение, но {guard} — ухудшение",
                "guard_worse":f"{guard} — ухудшение",
                "inconclusive":"разница пока в пределах разброса"}[m.status]
            text=where+message+f". Проверяли {name}."
            if self.wear_status in ("worse","mixed"):
                text+=" Износ некоторых шин вырос."
            if self.pace_status=="observed_slower":
                text+=" Сопоставимый темп стал хуже."
            if m.followup_direction and m.status=="worse" and self.pace_status!="observed_faster":
                text+=" Если настройка доступна в гараже, попробуй вернуться к прежнему значению и повторить серию."
            elif m.status=="better" and self.wear_status not in ("worse","mixed") and self.pace_status!="observed_slower":
                text+=" Оставь настройку, проедь ещё три зачётных круга; причинность ещё не доказана."
            else:
                text+=" Окончательный эффект не установлен."
            return text
        if self.pace_status in ("observed_faster","observed_slower"):
            direction="быстрее" if self.pace_status=="observed_faster" else "медленнее"
            text=f"На новом сетапе сопоставимые круги {direction} примерно на {radio_seconds(abs(self.delta_ms)/1000,accusative=True)}."
            if self.wear_status in ("worse","mixed"):
                text+=" Но износ некоторых шин вырос."
            elif self.wear_status=="better":
                text+=" Износ шин уменьшился."
            if self.local_counts and self.local_counts[1]<self.local_counts[0]:
                text+=" Сбросов газа в проблемной зоне тоже меньше."
            return text
        if self.local_counts:
            a,b=self.local_counts
            if b<=1:
                if self.wear_status in ("worse","mixed"):
                    return "На разгоне сбросов газа стало меньше, но износ некоторых шин вырос. Пока не делаем окончательных выводов."
                return "На разгоне сбросов газа стало меньше. Оставь настройку, проедь ещё три зачётных круга; сравним темп."
            if b==a:
                return "Сброс газа в этой зоне остаётся. Пока не будем уменьшать дифференциал дальше."
            return "На разгоне эффект пока неочевиден. Продолжай, нужно больше данных."
        if self.wear_status=="better":
            return "На сопоставимой серии износ шин меньше. Значимого выигрыша в темпе пока нет."
        if self.wear_status in ("worse","mixed"):
            return "На новом сетапе износ некоторых шин вырос. Значимого выигрыша в темпе пока нет."
        return "Проверили новый сетап. Разница в темпе пока в пределах разброса."


def _ranges(laps):
    return tuple((l.lap,l.start_sequence,l.end_sequence) for l in laps)


def _within_trial(laps):
    if len(laps)!=LAPS:
        return False
    try:
        return bool(matched_run(laps,live_observation=True,local_traffic=True)) and _trial(
            laps,source="LIVE_RAW",local_traffic=True)
    except (ValueError,TypeError,AttributeError):
        return False


def latest_baseline(laps,setup_id,current_lap):
    """Most recent complete consecutive run, ignoring only a subsequent inlap.
    
    No selection by lap-time result; at most the retained eight laps.
    """
    for i in range(len(laps),LAPS-1,-1):
        window=tuple(laps[i-LAPS:i])
        if (all(l.setup_id==setup_id for l in window) and
                (current_lap is None or 0<=current_lap-window[-1].lap<=BASELINE_MAX_AGE_LAPS)
                and _within_trial(window)):
            return window
    return ()


def _same_owner(a,b):
    def key(l):
        c=l.conditions
        return (l.profile_id,l.recording_id,l.session_uid,l.player_index,l.context,
                l.weather,l.compound,c.team_id,c.track_length_m,c.environment[2:],c.auxiliary_setup)
    return all(key(l)==key(a[0]) for l in a+b) and a[-1].end_sequence<b[0].start_sequence and a[-1].lap<b[0].lap


def _paired_conditions(a,b,*,regional=False):
    # Regional comparison observes a repeated control response, not pace
    # or wheel-slip physics. Permit normal fuel burn/tyre ageing only when
    # actual entry controls and speed also match. These are QA thresholds.
    fuel,age,wear,temp=(6,6,5,3) if regional else (1,1,2,2)
    for l,r in zip(a,b):
        lc,rc=l.conditions,r.conditions
        if any(max(lc.temperature_range[i+1],rc.temperature_range[i+1])-
               min(lc.temperature_range[i],rc.temperature_range[i])>temp for i in (0,2)):
            return False
        if abs(l.fuel_start_kg-r.fuel_start_kg)>fuel or abs(l.tyre_age_start-r.tyre_age_start)>age:
            return False
        if any(abs(x-y)>wear for x,y in zip(lc.wear_start,rc.wear_start)):
            return False
    return True


def _exit_pair(lap,index):
    """Positive evidence of an acceleration opportunity, not missing-event=good."""
    if event_state(lap.traffic_bins,index,radius=2)!=CLEAR:
        return None
    points={s.bin_index:s for s in lap.samples}
    before,after=points.get(index-1),points.get(index)
    if not _valid(before,lap) or not _valid(after,lap) or not _adjacent(before,after):
        return None
    phases={p.bin_index:p.phase for w in classify_lap_phases(lap).windows for p in w.points}
    if (phases.get(index-1) not in ("turn_exit","exit_acceleration")
            or before.throttle<.65 or max(before.brake,after.brake)>=.10
            or before.speed_kph<50):
        return None
    drop=before.throttle-after.throttle>=.25 and after.speed_kph-before.speed_kph<=2
    return before,after,drop


def _local_effect(a,b,region):
    if not region or len(region)!=2 or not _paired_conditions(a,b,regional=True):
        return ()
    # Freeze the baseline region based only on the original three laps.
    common=None
    for l in a:
        indices={e.bin_index for e in observe_lap(l) if e.code=="exit_throttle_lift"
                 and region[0]<=e.distance_m<region[1] and e.traffic_state==CLEAR}
        common=indices if common is None else common.intersection(indices)
    if not common:
        return ()
    index=min(common)
    comparisons=[(_exit_pair(x,index),_exit_pair(y,index)) for x,y in zip(a,b)]
    if any(x is None or y is None for x,y in comparisons):
        return ()
    for x,y in comparisons:
        if (abs(x[0].speed_kph-y[0].speed_kph)>10
                or abs(x[0].steer-y[0].steer)>.15
                or abs(x[0].throttle-y[0].throttle)>.15
                or any(abs(u.distance_m-v.distance_m)>15 for u,v in zip(x[:2],y[:2]))):
            return ()
    return sum(x[2] for x,y in comparisons),sum(y[2] for x,y in comparisons)


def evaluate_live(baseline,variant,*,setup_id,change_sequence,region=()):
    a,b=tuple(baseline),tuple(variant)
    refs=_ranges(a+b)
    common=dict(setup_id=setup_id,change_sequence=change_sequence,
                baseline_laps=tuple(l.lap for l in a),variant_laps=tuple(l.lap for l in b),
                source_ranges=refs)
    def reject(reason):
        return LiveEffect(status="incomparable",reason=reason,**common)
    if not _within_trial(a) or not _within_trial(b):
        return reject("Недостаточно последовательных измерений.")
    if not _same_owner(a,b) or a[0].setup_id==b[0].setup_id or b[0].setup_id!=setup_id:
        return reject("Изменился контекст машины, сессии или состава шин.")
    if a[-1].end_sequence>=change_sequence or b[0].start_sequence<change_sequence:
        return reject("Не подтверждена последовательность изменения сетапа.")
    changes=tuple((k,x,y) for k,x,y in zip(FIELDS,a[0].conditions.setup_values,b[0].conditions.setup_values) if x!=y)
    if not changes:
        return reject("Изменение параметров не подтверждено.")
    # Directional traction follow-up only for the single recommended change.
    targeted=len(changes)==1 and changes[0][0]=="on_throttle_diff" and changes[0][2]<changes[0][1]
    local=_local_effect(a,b,region) if targeted else ()
    parameter_effect=None
    if len(changes)==1 and _paired_conditions(a,b,regional=True):
        from setup_diagnostics import compare_parameter
        parameter_effect=compare_parameter(a,b,changes[0][0],region)
    # Multiple edits never produce a parameter-specific effect.
    if all(l.eligible for l in a+b) and _paired_conditions(a,b):
        _,mid,_,_,_,pace=observed_pace(a,b)
        _,_,wear=observed_wear(a,b)
        return LiveEffect(status="observed",changes=changes,pace_status=pace,delta_ms=mid,
                          wear_status=wear,baseline_fuel_kg=_fuel(a),variant_fuel_kg=_fuel(b),
                          local_counts=local,parameter_effect=parameter_effect,**common)
    if local or parameter_effect is not None:
        return LiveEffect(status="observed",changes=changes,local_counts=local,parameter_effect=parameter_effect,**common)
    return reject("Трафик, топливо, состояние шин или условия трассы различаются.")


class LiveEvaluationTracker:
    """Bounded state machine: baseline -> observed change -> new run -> outcome."""
    def __init__(self):
        self.baseline=()
        self.effect=None
        self.region=()
        self.changed_at=None
        self.seen=0
        self.last_examined=None

    def change(self,old_id,new_id,laps,current_lap,sequence,now,advice=None):
        if old_id is None or new_id is None:
            self.__init__()
            return
        # Multiple edits in one garage visit count as one final variant.
        # Returning to the original configuration cancels the comparison.
        if self.effect and self.effect.status=="collecting" and self.baseline and new_id==self.baseline[0].setup_id:
            self.__init__()
            return
        if self.effect and self.effect.status=="collecting" and not self.seen and self.baseline:
            baseline=self.baseline
            region=self.region
        else:
            baseline=latest_baseline(laps,old_id,current_lap)
            region=()
            if baseline and advice and advice.kind=="test" and advice.setup_id==old_id and (
                    tuple(l.lap for l in baseline)==advice.support):
                region=advice.region_m
        self.__init__()
        if baseline and new_id==baseline[0].setup_id:
            return
        self.baseline,self.region,self.changed_at=baseline,region,now
        self.effect=LiveEffect(new_id,sequence,"collecting" if baseline else "no_baseline",
                               baseline_laps=tuple(l.lap for l in baseline))

    def advance(self,laps,now):
        effect=self.effect
        if effect is None or effect.status!="collecting":
            return None
        latest=laps[-1]
        if latest.start_sequence<effect.change_sequence or latest.setup_id!=effect.setup_id:
            return None
        self.seen+=1
        # Do not compare an outlap or a lap overlapping the actual setup edit.
        candidates=tuple(l for l in laps[-LAPS:] if l.start_sequence>=effect.change_sequence
                         and l.setup_id==effect.setup_id)
        count=0
        for l in reversed(candidates):
            if not _measured(l,source="LIVE_RAW",local_traffic=True):
                break
            count+=1
        self.effect=replace(effect,variant_laps=tuple(l.lap for l in candidates[-count:]) if count else ())
        # Evaluate the first qualifying series, not the fastest. If conditions
        # don't match, try again on a NEW non-overlapping three-lap series.
        if len(candidates)==LAPS and _within_trial(candidates) and (
                self.last_examined is None or candidates[0].start_sequence>=self.last_examined):
            self.last_examined=candidates[-1].end_sequence
            compared=evaluate_live(self.baseline,candidates,setup_id=effect.setup_id,
                                  change_sequence=effect.change_sequence,region=self.region)
            if compared.status=="observed":
                self.effect=compared
                return compared
            self.effect=replace(self.effect,reason=compared.reason)
        if self.seen>=MAX_WAIT_LAPS or now-self.changed_at>=MAX_WAIT_SECONDS:
            self.effect=replace(self.effect,status="incomparable",reason=self.effect.reason or
                                "Не набралось трёх сопоставимых кругов после изменения.",
                                source_ranges=_ranges(self.baseline+candidates))
            return self.effect
        return None

    def expire(self,now):
        # End waiting also when no new timed lap arrives (e.g. garage).
        if self.effect and self.effect.status=="collecting" and now-self.changed_at>=MAX_WAIT_SECONDS:
            self.effect=replace(self.effect,status="incomparable",reason=self.effect.reason or
                                "Не набралось трёх сопоставимых кругов после изменения.",
                                source_ranges=_ranges(self.baseline))



# Post-Candidate 39 B: a bounded exploratory practice cycle, separate from the
# old automatic (also unsolicited) strict directional A/B tracker.
from statistics import median

PRACTICE_BASELINE_WAIT=6
PRACTICE_TRIAL_WAIT=8
PRACTICE_PLAN_SECONDS=900.
PRACTICE_BOX_SECONDS=360.
PRACTICE_REVIEW_SECONDS=360.
PRACTICE_REVIEW_LAPS=3


@dataclass(frozen=True)
class PracticeCycle:
    owner: tuple
    hypothesis: object
    baseline: tuple
    stage: str
    opened_at: float
    stage_at: float
    opening_sequence: int
    probe: object=None
    garage_sequence: int | None=None
    variant_id: str | None=None
    completed: int=0
    result: str=""
    outcome: str=""
    source_ranges: tuple=()
    last_examined: int=0
    review_evidence: tuple=()
    review_alternative: str=""
    confirmed: bool=False
    historical_review: bool=False
    garage_at: float | None=None
    rollback_status: str=""
    rollback_sequence: int | None=None

    @property
    def key(self):
        return self.baseline[0].setup_id,self.hypothesis.parameter,self.hypothesis.signal

    @property
    def tag(self):
        return f"{self.opening_sequence}:{self.hypothesis.parameter}"


def evaluate_practice_probe(p,variant):
    """Return an observed outcome or None; no extrapolation/calibration.

    Cross-series constraints are unchanged. Natural within-series wear is
    acceptable only with fully measured progression. Wear tests use the
    affected wheel's rate, not cumulative wear at an arbitrary track bin.
    """
    from setup_diagnostics import diagnostic_baseline,compare_parameter,PRACTICE_WHEELS
    from setup_recommendation_gate import probe_values_match
    a,b=p.baseline,tuple(variant)
    h=p.hypothesis
    if (not diagnostic_baseline(a,regional=True) or not diagnostic_baseline(b,regional=True) or not _same_owner(a,b)
            or p.garage_sequence is None or b[0].start_sequence<p.garage_sequence
            or p.variant_id!=b[0].setup_id or a[0].setup_id==b[0].setup_id
            or not probe_values_match(p.probe,a[0].conditions.setup_values,b[0].conditions.setup_values)):
        return None
    # For a wear-rate trial, the difference accrued *during* the variant
    # is the outcome itself. Require matching starting wear at the start of
    # both series, plus per-lap age/fuel/weather and continuous verified wear.
    # Do not weaken the existing general or regional A/B gate.
    resource=h.primary_metric=="wear_delta_pp_per_lap"
    same_initial_wear=all(abs(x-y)<=2 for x,y in zip(a[0].conditions.wear_start,b[0].conditions.wear_start))
    resource_conditions=same_initial_wear and all(
        abs(l.fuel_start_kg-r.fuel_start_kg)<=1 and abs(l.tyre_age_start-r.tyre_age_start)<=1
        and all(max(l.conditions.temperature_range[i+1],r.conditions.temperature_range[i+1])-
                min(l.conditions.temperature_range[i],r.conditions.temperature_range[i])<=2 for i in (0,2))
        for l,r in zip(a,b))
    clean=all(l.eligible for l in a+b) and (resource_conditions if resource else _paired_conditions(a,b))
    pace_measure=observed_pace(a,b) if clean else None
    pace=pace_measure[-1] if pace_measure else None
    wear=observed_wear(a,b)[-1] if clean else None
    if h.primary_metric=="wear_delta_pp_per_lap":
        if not clean:
            from setup_diagnostics import exploratory_wear_baseline
            if (not resource_conditions or
                    not (exploratory_wear_baseline(a) or exploratory_wear_baseline(b))):
                return None
            # Rates are physically measured even in traffic. Report what
            # happened, not a causal attribution or a validated improvement.
            # Incomplete/nonsteady counterpart is not a usable comparison.
            if not all(all(l.eligible for l in series) or exploratory_wear_baseline(series) for series in (a,b)):
                return None
            wheel=h.signal.removeprefix("repeated_wear_rate_")
            if wheel not in PRACTICE_WHEELS:
                return None
            i=PRACTICE_WHEELS.index(wheel)
            av=median(l.resources.wear_delta_pp[i] for l in a)
            bv=median(l.resources.wear_delta_pp[i] for l in b)
            from setup_knowledge import CONTROLS
            return ("inconclusive",f"Проверили «{CONTROLS[h.parameter].title.lower()}». "
                f"Износ: {av:.2f} → {bv:.2f} процентных пункта за круг. "
                "Трафик не позволяет отделить эффект настройки от условий. "
                "Верни исходное значение; выигрыш не подтверждён.")
        # Strict comparable pace: an artificially slower series is not a
        # useful tyre optimisation; retain it as an explicit compromise.
        wheel=h.signal.removeprefix("repeated_wear_rate_")
        if wheel not in PRACTICE_WHEELS:
            return None
        i=PRACTICE_WHEELS.index(wheel)
        av=[l.resources.wear_delta_pp[i] for l in a]
        bv=[l.resources.wear_delta_pp[i] for l in b]
        delta=median(bv)-median(av)
        noise=max(.2,max(av)-min(av),max(bv)-min(bv))
        status="better" if delta < -noise else "worse" if delta>noise else "inconclusive"
        others=any(median([l.resources.wear_delta_pp[j] for l in b])-
                   median([l.resources.wear_delta_pp[j] for l in a])>.2 for j in range(4) if j!=i)
        tyre={"rear_left":"задней левой","rear_right":"задней правой",
              "front_left":"передней левой","front_right":"передней правой"}[wheel]
        label=f"Износ {tyre} шины: {median(av):.2f} → {median(bv):.2f} процентных пункта за круг."
        compromised=others or pace=="observed_slower"
    else:
        if not h.region_m or not _paired_conditions(a,b,regional=True):
            return None
        effect=compare_parameter(a,b,h.parameter,h.region_m,regional_controls=h.status=="experimental",
            fine_index=h.observations[0].fine_index if h.fine_support else None)
        if effect is None:
            return None
        status=effect.status
        label=metric_label(effect.metric).capitalize()+": "+{
            "better":"улучшение","worse":"ухудшение","mixed":"улучшение с компромиссом",
            "guard_worse":"ухудшение контрольного показателя","inconclusive":"разница в пределах разброса"}[status]+"."
        compromised=wear in ("mixed","worse") or pace=="observed_slower"
    if status=="better" and not compromised:
        action=("Пока оставим этот вариант: это результат данной серии, не окончательная оценка."
                if clean else "Локально лучше; общий темп и износ не сопоставлены. Пока не закрепляем изменение.")
        outcome="keep_for_check" if clean else "local_only"
    elif status in ("worse","guard_worse") and pace!="observed_faster" and not (wear=="better" and h.region_m):
        action="Вернись в боксы и, если настройка доступна, восстанови прежнее значение. Остальное не меняй."
        outcome="revert_for_check"
    elif compromised or status=="mixed":
        action="Есть компромисс. В боксы; если настройка доступна, верни исходное значение. Не закрепляем вариант."
        outcome="compromise"
    else:
        action="Выигрыш не подтверждён. При следующем возвращении в боксы, если настройка доступна, восстанови исходное значение."
        outcome="inconclusive"
    if pace=="observed_slower": label+=f" Темп хуже на {abs(pace_measure[1])/1000:.2f} с за круг."
    if pace=="observed_faster": label+=f" Темп лучше на {abs(pace_measure[1])/1000:.2f} с за круг."
    if pace=="inconclusive": label+=" Разница темпа в пределах разброса."
    if compromised and pace!="observed_slower": label+=" Контрольный показатель хуже."
    from setup_knowledge import CONTROLS
    text=f"Проверили «{CONTROLS[h.parameter].title.lower()}». {label} {action}"
    return outcome,text


@dataclass(frozen=True)
class PracticeCycleResult:
    owner: tuple
    setup_id: str
    variant_id: str | None
    parameter: str
    signal: str
    before: float | None
    after: float | None
    outcome: str
    text: str
    source_ranges: tuple
    review_evidence: tuple = ()
    review_alternative: str = ""
    confirmed: bool = False
    rollback_status: str = ""
    rollback_sequence: int | None = None


@dataclass(frozen=True)
class PracticeReviewOption:
    hypothesis: object
    probes: tuple
    actions: tuple


@dataclass(frozen=True)
class PracticeReview:
    owner: tuple
    baseline: tuple
    options: tuple
    context: dict
    focus: str
    created_at: float
    previous_results: tuple
    programme: object = None
    weekend_history: dict | None = None

    @property
    def token(self):
        return ("practice-v3",self.owner,self.baseline[0].setup_id,
                self.context.get("session_link"),self.baseline[-1].end_sequence)


# A rolling result can complete during later laps, but not after conditions
# relevant to the question have changed. The chosen source stays pinned.
_REVIEW_CONTEXT=("packet_format","game_build","formula","game_mode","rule_set","equal_car",
    "season_link","weekend_link","session_link","session_type","circuit_id","track_length_m",
    "sector_starts_m","weather","steering_assist","braking_assist","spectating","network_game",
    "parc_ferme_rules")


def practice_review_current(review,owner,setup_id,aux,context,environment,team,lap,now):
    if review is None:
        return False
    old=review.baseline[0]
    c=old.conditions
    if (owner!=review.owner or setup_id!=old.setup_id or aux!=c.auxiliary_setup
            or team!=c.team_id or not 0<=now-review.created_at<=PRACTICE_REVIEW_SECONDS
            or any(context.get(k)!=review.context.get(k) for k in _REVIEW_CONTEXT)
            or lap is None or not review.baseline[-1].lap<=lap<=review.baseline[-1].lap+PRACTICE_REVIEW_LAPS+1
            or environment is None or len(environment)!=4 or tuple(environment[2:])!=c.environment[2:]):
        return False
    temperatures=tuple((min(l.conditions.temperature_range[i] for l in review.baseline),
        max(l.conditions.temperature_range[i+1] for l in review.baseline)) for i in (0,2))
    return all(type(t) in (float,int) and math.isfinite(t) and max(hi,t)-min(lo,t)<=2
               for t,(lo,hi) in zip(environment[:2],temperatures))



class PracticeCycleTracker:
    def __init__(self):
        self.plan=None
        self.pending=None
        self.attempted=set()
        self.baseline_attempted=set()
        self.results=()
        self._garage_first=None

    def _start_review(self,window,candidates,owner,context,now,focus,programme=None,history=None):
        """One bounded batch, pinned independently of rolling observations.
        Check all proposed physical steps once; the model sees directions,
        never requested numeric targets. Baseline-only options remain valid."""
        from setup_recommendation_gate import build_practice_probes
        from setup_diagnostics import practice_hypotheses
        actual=practice_hypotheses(window)
        candidates=tuple(h for h in candidates if h in actual)
        ready=build_practice_probes(window,candidates,owner,context,allow_directional=True)
        options=[]
        for h in candidates:
            probes=next((p for q,p in ready if q==h),())
            baseline_allowed=(window[0].setup_id,h.signal) not in self.baseline_attempted
            actions=(("probe",) if probes else ())+(("baseline",) if baseline_allowed else ())+("insufficient",)
            if len(actions)>1:
                options.append(PracticeReviewOption(h,probes,actions))
            if len(options)>=4:
                break
        if not options:
            return False
        self.pending=PracticeReview(owner,tuple(window),tuple(options),dict(context),focus,
                                    now,self.results[-3:],programme,history)
        self.plan=None
        return True

    def cancel_review(self):
        self.pending=None

    def resolve_review(self,review,assessment,now,*,fallback=False):
        """Commit a validated decision ON the analysis thread. A response
        cannot mutate an active plan, change menu bounds or choose a new value.
        Caller has already checked current LIVE owner/conditions and freshness."""
        if self.pending is not review or self.plan is not None:
            return False
        if fallback:
            option=next((o for o in review.options if o.probes),None)
            if option is None:
                option=next((o for o in review.options if "baseline" in o.actions),None)
            if option is None:
                self.pending=None
                return False
            probe=option.probes[0] if option.probes else None
            outcome="probe" if probe else "baseline"
            evidence=("practice_rule_fallback",)
            alternative=""
        else:
            from local_engineer_ai import practice_question_context,validate_practice
            try:
                context=practice_question_context(review)
                assessment=validate_practice(assessment,context["practice_hypotheses"])
                index=int(assessment.hypothesis_id[1:])
                option=review.options[index]
                h=context["practice_hypotheses"][index]
                alternative=next(a["text"] for a in h["alternatives"]
                                 if a["id"]==assessment.alternative_id)
                outcome={"sensitivity_trial":"probe","directional_trial":"probe",
                         "controlled_baseline":"baseline","insufficient":"insufficient"}[assessment.status]
                probe=next((p for p in option.probes if p.candidate.direction==assessment.direction),None)
                if outcome=="probe" and probe is None:
                    return False
                evidence=("local_ai_analysis","practice_model_v3",assessment.hypothesis_id,
                          assessment.status,assessment.alternative_id,
                          "lead:"+assessment.evidence_ids[0],*assessment.evidence_ids)
            except (ValueError,TypeError,KeyError,IndexError,StopIteration):
                return False
        h=option.hypothesis
        self.pending=None
        self.plan=PracticeCycle(review.owner,h,review.baseline,"box" if probe else "baseline",
            now,now,review.baseline[-1].end_sequence,probe=probe,source_ranges=h.source_ranges,
            review_evidence=evidence,review_alternative=alternative,
            historical_review=any(row.get("same_configuration") and row.get("parameter")==h.parameter
                and row.get("signal")==h.signal and tuple(row.get("region_m",()))==h.region_m
                for row in (review.weekend_history or {}).get("prior_experiments",())))
        if outcome=="insufficient":
            from setup_knowledge import CONTROLS
            self._finish(now,f"По настройке «{CONTROLS[h.parameter].title.lower()}» "
                f"пока нет обоснованного теста. Возможная альтернатива: {alternative.lower()}. "
                "Сетап не меняем.","not_tested")
        return True

    def _finish(self,now,text,outcome="inconclusive",refs=()):
        p=self.plan
        self.attempted.add(p.key)
        if p.stage=="baseline":
            self.baseline_attempted.add((p.key[0],p.hypothesis.signal))
        # A bounded cooldown by topic for the current configuration; no
        # repeated box calls on the same unchanged symptom.
        if p.variant_id:
            self.attempted.add((p.variant_id,p.hypothesis.parameter,p.hypothesis.signal))
        rollback=("requested" if p.confirmed and p.probe is not None and p.variant_id is not None
                  and ("восстанови" in text or "верни исходное" in text) else "")
        self.plan=replace(p,stage="result",stage_at=now,result=text,outcome=outcome,rollback_status=rollback,
                          source_ranges=tuple(dict.fromkeys(p.source_ranges+tuple(refs))))
        self.results=self.results[-15:]+(PracticeCycleResult(p.owner,p.key[0],p.variant_id,
            p.hypothesis.parameter,p.hypothesis.signal,p.probe.before if p.probe else None,
            p.probe.after if p.probe else None,outcome,text,self.plan.source_ranges,p.review_evidence,p.review_alternative,p.confirmed,rollback),)
        self._garage_first=None

    def _resolve_rollback(self,now,status,sequence=None):
        p=self.plan
        if p is None or p.rollback_status!="requested":
            return
        self.plan=replace(p,rollback_status=status,rollback_sequence=sequence,stage_at=now)
        if self.results:
            last=self.results[-1]
            if (last.owner,last.setup_id,last.parameter)==(p.owner,p.key[0],p.hypothesis.parameter):
                self.results=self.results[:-1]+(replace(last,rollback_status=status,rollback_sequence=sequence),)

    def retain_results(self,older,retained=None,retained_setup=None):
        self.results=tuple(r for r in older.results if retained is None or
            all(end in retained for _,_,end in r.source_ranges))[-16:]
        if retained is not None:
            # A rollback promotion is not itself a completed lap. Only a
            # retained setup mark can prove that it survived the Flashback.
            self.results=tuple(replace(r,rollback_status="not_confirmed",rollback_sequence=None)
                if r.rollback_status in ("requested","superseded","restored")
                and (r.rollback_sequence is None or r.rollback_sequence not in (retained_setup or ()))
                else r for r in self.results)
        self.attempted={(r.setup_id,r.parameter,r.signal) for r in self.results}
        self.attempted.update((r.variant_id,r.parameter,r.signal) for r in self.results if r.variant_id)
        self.baseline_attempted={(r.setup_id,r.signal) for r in self.results if r.before is None}

    def observe_garage(self,now,sequence,garage,setup_id,values,aux):
        from setup_recommendation_gate import probe_values_match
        p=self.plan
        if p is not None and p.stage=="baseline":
            if (garage and p.garage_sequence is None and setup_id==p.key[0]
                    and aux==p.baseline[0].conditions.auxiliary_setup
                    and values==p.baseline[0].conditions.setup_values):
                self.plan=replace(p,garage_at=now,garage_sequence=sequence,stage_at=now,completed=0)
            return
        if p is None or p.stage not in ("box","trial") or p.probe is None:
            return
        if not garage:
            self._garage_first=None
            return
        # An accepted inlap can reach the garage near the call's deadline.
        # Give exactly one new bounded edit/promotion window on the first
        # fresh stationary observation of the original configuration.
        if (p.stage=="box" and p.garage_at is None
                and 0<=now-p.stage_at<=PRACTICE_BOX_SECONDS
                and setup_id==p.key[0] and aux==p.probe.candidate.auxiliary_setup
                and values==p.baseline[0].conditions.setup_values):
            self.plan=p=replace(p,garage_at=now)
        matches=(aux==p.probe.candidate.auxiliary_setup and setup_id is not None
                 and probe_values_match(p.probe,p.baseline[0].conditions.setup_values,values))
        if not matches:
            self._garage_first=None
            if p.stage=="box" and p.garage_sequence is not None:
                self.plan=replace(p,garage_sequence=None,variant_id=None)
            return
        if self._garage_first is None:
            self._garage_first=(now,sequence,setup_id)
        elif setup_id==self._garage_first[2] and now-self._garage_first[0]>=.49 and p.garage_sequence is None:
            self.plan=replace(p,garage_sequence=self._garage_first[1],variant_id=setup_id)

    def confirmed_setup_change(self,now,sequence,setup_id,values,aux):
        """Authoritative receiver promotion: known repeated garage candidate
        AND flying confirmation. The strict collector never sees tentative
        setups from the garage. Use promotion as a conservative cutoff."""
        from setup_recommendation_gate import probe_values_match
        p=self.plan
        if p is not None and p.stage=="result" and p.rollback_status=="requested":
            if not 0<=now-p.stage_at<=PRACTICE_BOX_SECONDS:
                self._resolve_rollback(now,"not_confirmed")
                return False
            if (setup_id==p.key[0] and aux==p.baseline[0].conditions.auxiliary_setup
                    and values==p.baseline[0].conditions.setup_values):
                self._resolve_rollback(now,"restored",sequence)
                return True
            if (setup_id!=p.variant_id or aux!=p.baseline[0].conditions.auxiliary_setup):
                self._resolve_rollback(now,"superseded",sequence)
                return True
            return False
        if (p is not None and p.stage=="box" and p.probe is not None
                and setup_id is not None and setup_id!=p.key[0]
                and aux==p.probe.candidate.auxiliary_setup
                and probe_values_match(p.probe,p.baseline[0].conditions.setup_values,values)):
            self.plan=replace(p,garage_sequence=sequence,variant_id=setup_id,
                              stage="trial",stage_at=now,completed=0,confirmed=True)
        return False

    def expire(self,now):
        if self.pending is not None and now-self.pending.created_at>PRACTICE_REVIEW_SECONDS:
            self.pending=None
        p=self.plan
        if p is None:
            return
        if p.stage=="result":
            if p.rollback_status=="requested":
                if now-p.stage_at>PRACTICE_BOX_SECONDS:
                    self._resolve_rollback(now,"not_confirmed")
                return
            if now-p.stage_at>150:
                self.plan=None
            return
        since=p.garage_at if p.stage=="box" and p.garage_at is not None else p.stage_at
        waiting_for_garage=p.stage=="box" or p.stage=="baseline" and p.garage_sequence is None
        if now-since>(PRACTICE_BOX_SECONDS if waiting_for_garage else PRACTICE_PLAN_SECONDS):
            self._finish(now,("Контрольный выезд не состоялся: " +
                ("не подтверждён возврат в боксы." if p.garage_sequence is None else "не набрались сопоставимые круги."))
                if p.stage=="baseline" else
                ("Проверка не завершена вовремя. Эффект изменения не установлен. "
                 "При следующем возвращении в боксы, если настройка доступна, восстанови исходное значение."
                 if p.confirmed else
                 "Проверка не завершена вовремя: пробное изменение не подтверждено. Эффект не установлен."))

    def completed_lap(self,laps,questions,owner,context,now,*,allow_open=True,defer=False,focus="combined",
                      programme=None,history=None,history_priority=None,allow_probe=True,legacy_available=True):
        from setup_recommendation_gate import build_practice_probe,probe_values_match
        from setup_diagnostics import diagnostic_baseline
        self.expire(now)
        if not laps:
            return
        p=self.plan; last=laps[-1]; window=tuple(laps[-3:])
        def historical(h):
            return history_priority(h) if history_priority else 1
        def stage_priority(h):
            return programme.hypothesis_priority(h) if programme else 0
        def recalled(h):
            return any(row.get("same_configuration") and row.get("parameter")==h.parameter
                and row.get("signal")==h.signal and tuple(row.get("region_m",()))==h.region_m
                for row in (history or {}).get("prior_experiments",()))
        if self.pending is not None:
            if (self.pending.owner!=owner or last.setup_id not in (None,self.pending.baseline[0].setup_id)
                    or last.lap>self.pending.baseline[-1].lap+PRACTICE_REVIEW_LAPS):
                self.pending=None
            else:
                return
        if p is not None:
            if p.stage=="result" or last.end_sequence<=p.opening_sequence:
                return
            # Pit/outlaps and transient garage changes do not count as
            # tests. They can never alone confirm a different setup.
            if "pit_or_non_flying" in last.exclusions or "partial_start" in last.exclusions:
                return
            # A lap straddling authoritative setup promotion is incomplete
            # for this experiment even if the game reports a timed lap.
            if p.stage=="trial" and last.start_sequence<p.garage_sequence:
                return
            baseline_started=(p.stage!="baseline" or p.garage_sequence is not None and
                              last.start_sequence>=p.garage_sequence)
            count=p.completed+int(baseline_started)
            self.plan=p=replace(p,completed=count)
            if p.stage=="baseline":
                if last.conditions is not None and last.setup_id!=p.baseline[0].setup_id:
                    self._finish(now,"Сетап изменился до контрольной серии. Проверка отменена.",refs=_ranges((last,)))
                    return
                if len(window)==3 and diagnostic_baseline(window,regional=True):
                    fresh=p.garage_sequence is not None and window[0].start_sequence>=p.garage_sequence
                    # An independently qualified new question can supersede
                    # a pending baseline request, not an active garage/trial
                    # instruction. A rolling window with a new actual lap may
                    # promote the same previously unqualified question before
                    # the driver has begun the controlled sortie. Do not count
                    # those overlapping laps as completion of that sortie.
                    def promoted(h):
                        return (p.garage_sequence is None and
                                p.hypothesis.status=="needs_controlled_baseline" and
                                h.parameter==p.hypothesis.parameter and h.signal==p.hypothesis.signal and
                                window[-1].end_sequence>p.opening_sequence)
                    ready=sorted((h for h in questions if (h.status=="experimental" or defer and h.status=="directional")
                        and (last.setup_id,h.parameter,h.signal) not in self.attempted
                        and (fresh or window[0].start_sequence>=p.opening_sequence or promoted(h)
                             or (h.region_m and h.signal!=p.hypothesis.signal))),
                        key=lambda h:(h.parameter!=p.hypothesis.parameter,stage_priority(h),historical(h),
                            h.primary_metric!="wear_delta_pp_per_lap",
                            not h.parameter.endswith("_pressure"),h.parameter))
                    if not allow_probe:
                        ready=()
                    if defer and ready:
                        # Old instructions were baseline-only; no active edit
                        # can be superseded. Ask the model on the newly measured
                        # evidence, not the original confounded three laps.
                        self.baseline_attempted.add((p.key[0],p.hypothesis.signal))
                        if self._start_review(window,ready,owner,context,now,focus,programme,history):
                            return
                    for h in ready:
                        probe=build_practice_probe(window,h,owner,context)
                        if probe:
                            self.baseline_attempted.add((p.key[0],p.hypothesis.signal))
                            self.plan=replace(p,hypothesis=h,baseline=window,stage="box",stage_at=now,
                                probe=probe,completed=0,source_ranges=h.source_ranges,
                                opening_sequence=window[-1].end_sequence,historical_review=recalled(h),garage_at=None,garage_sequence=None)
                            return
                    if (fresh and all(l.eligible for l in window)
                            and max(l.lap_time_ms for l in window)-min(l.lap_time_ms for l in window)<=.02*median(l.lap_time_ms for l in window)
                            and not any(h.signal==p.hypothesis.signal for h in questions)):
                        self._finish(now,"На новой чистой серии исходный признак не повторился. Сетап оставляем без изменений.",
                                     "not_repeated",_ranges(window))
                        return
                if count>=PRACTICE_BASELINE_WAIT:
                    self._finish(now,"Контрольная серия не получилась: трафик, темп или условия не сопоставимы. Сетап пока не меняем.")
                return
            if p.stage in ("box","trial"):
                if last.conditions is not None and last.setup_id!=p.baseline[0].setup_id:
                    if (p.garage_sequence is None or last.setup_id!=p.variant_id
                            or not probe_values_match(p.probe,p.baseline[0].conditions.setup_values,last.conditions.setup_values)):
                        self._finish(now,"Обнаружен другой вариант сетапа. Запланированный однофакторный эксперимент отменён.",refs=_ranges((last,)))
                        return
                    if p.stage=="box":
                        self.plan=p=replace(p,stage="trial",stage_at=now,completed=1,confirmed=True)
                        count=1
                if p.stage=="trial":
                    if last.conditions is not None and last.setup_id!=p.variant_id:
                        self._finish(now,"Сетап ещё раз изменился до окончания проверки. Эффект не установлен.",refs=_ranges((last,)))
                        return
                    if (len(window)==3 and all(l.setup_id==p.variant_id for l in window)
                            and window[0].start_sequence>=p.garage_sequence
                            and window[0].start_sequence>=p.last_examined and diagnostic_baseline(window,regional=True)):
                        self.plan=p=replace(p,last_examined=window[-1].end_sequence)
                        result=evaluate_practice_probe(p,window)
                        if result:
                            self._finish(now,result[1],result[0],_ranges(window))
                            return
                    if count>=PRACTICE_TRIAL_WAIT:
                        self._finish(now,"После изменения не набралось трёх сопоставимых кругов. Эффект не установлен. "
                            "При следующем возвращении в боксы, если настройка доступна, восстанови исходное значение.")
                elif count>=PRACTICE_BASELINE_WAIT:
                    self._finish(now,"Пробное изменение не подтверждено в гараже и на трассе. Сравнение отменено.")
                return
        if (not allow_open or len(self.attempted)>=128 or len(window)!=3
                or not questions or not diagnostic_baseline(window,regional=True)):
            return
        # Retain the proven existing directional/AI path; B adds the missing
        # sensitivity path. Prefer a measured resource question to an isolated
        # thermal proxy when both are ready.
        candidates=sorted(questions,key=lambda h:(h.status=="needs_controlled_baseline",
            stage_priority(h),h.status!="directional",historical(h),h.primary_metric!="wear_delta_pp_per_lap",
            not h.parameter.endswith("_pressure"),h.parameter))
        if defer:
            eligible=tuple(h for h in candidates if (last.setup_id,h.parameter,h.signal) not in self.attempted
                and (h.status!="needs_controlled_baseline" or (last.setup_id,h.signal) not in self.baseline_attempted))
            if self._start_review(window,eligible,owner,context,now,focus,programme,history):
                return
        if legacy_available and any(h.status=="directional" for h in questions):
            return
        for h in candidates:
            key=(last.setup_id,h.parameter,h.signal)
            if key in self.attempted or (h.status=="needs_controlled_baseline"
                    and (key[0],h.signal) in self.baseline_attempted):
                continue
            probe=build_practice_probe(window,h,owner,context) if h.status=="experimental" else None
            if h.status in ("experimental","directional") and probe is None:
                from weekend_intelligence import comparable_trial_fuel
                budget=comparable_trial_fuel(window)
                # Without AI the same resource-confounded baseline task
                # remains available. Other missing edit authority is not
                # bypassed by silently rescheduling the exact same probe.
                if ((key[0],h.signal) in self.baseline_attempted
                        or budget is not None and budget.fuel_laps is not None and budget.fuel_laps>=3):
                    continue
            self.plan=PracticeCycle(owner,h,window,"box" if probe else "baseline",
                now,now,last.end_sequence,probe=probe,source_ranges=h.source_ranges,historical_review=recalled(h))
            return
