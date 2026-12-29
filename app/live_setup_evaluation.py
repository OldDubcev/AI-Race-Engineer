"""Automatic same-session setup follow-up, separate from attested Replay A/B.

No setup writes, permissions, causal optimization, inter-session comparison
or invented data. Finite windows and no opportunistic fastest-lap selection.
"""
from dataclasses import dataclass, replace
from setup_ab_experiment import _trial, _measured, observed_pace, observed_wear, _fuel
from setup_corner_phases import _valid, _adjacent, classify_lap_phases, matched_run
from setup_diagnostics import observe_lap
from setup_telemetry import FIELDS
from setup_traffic import event_state, CLEAR

LAPS=3
MAX_WAIT_LAPS=8
MAX_WAIT_SECONDS=15*60
BASELINE_MAX_AGE_LAPS=3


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
            where=f"На участке {m.region_m[0]}–{m.region_m[1]} метров "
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
            primary=labels.get(m.metric,"основной показатель")
            guard=labels.get(m.guard_metric,"сопутствующий показатель")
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
                text+=" Пока оставим для проверки следующей серии, причинность ещё не доказана."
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
                return "В той же зоне на разгоне сбросов газа стало меньше. Пока оставляем настройку, проверим темп."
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

