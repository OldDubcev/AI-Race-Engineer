"""Read-only SETUP LAB intelligence presentation contract.

All observations originate in authorized Replay lap evidence. The UI selects
consecutive runs, never fastest laps. A hypothesis is not a garage command.
"""
from collections import Counter
from dataclasses import dataclass

from setup_ab_experiment import (ExperimentContext, ExperimentRecipe, ExperimentResult, evaluate, reference)
from setup_corner_phases import matched_run, locate_laps, track_profile
from setup_diagnostics import diagnose_run, observe_lap
from setup_knowledge import CONTROLS
from setup_lab_model import PARAMETERS, format_value
from setup_run_evidence import LapEvidence, LapResources
from setup_traffic import TRAFFIC_EXCLUSIONS, CLEAR, NEAR, UNKNOWN

MAX_STINTS = 32
MAX_TRIAL_LAPS = 8


@dataclass(frozen=True)
class Stint:
    number: int
    setup_number: int
    laps: tuple
    report: object

    @property
    def title(self):
        return (f"SETUP №{self.setup_number} · круги "
                f"{self.laps[0].lap}–{self.laps[-1].lap} · {len(self.laps)} кр.")


@dataclass(frozen=True)
class LapObservation:
    lap: int
    lap_time_ms: int | None
    coverage: float
    sample_count: int
    exclusions: tuple
    symptoms: tuple
    start_sequence: int
    traffic_bins: tuple = ()
    resources: LapResources | None = None


@dataclass(frozen=True)
class IntelligenceReport:
    profile_id: str
    recording_id: str
    completed_laps: int
    clean_laps: int
    exclusions: tuple
    stints: tuple[Stint, ...]
    omitted_stints: int
    observations: tuple[LapObservation, ...] = ()
    regional_stints: tuple[Stint, ...] = ()
    localized: tuple = ()
    track: dict | None = None


def analyze_recording(laps, *, profile_id, recording_id):
    """Partition stable contiguous runs; no cross-owner or cross-seam matching.

    Each offered stint is a fixed chronological block of up to eight laps.
    For diagnosis use the first three-lap window meeting B's prefilter;
    a longer stint must not be rejected just because fuel changes naturally.
    Never search based on lap time or observed symptom.
    """
    laps=tuple(laps)
    if len(laps)>256 or any(not isinstance(l,LapEvidence) for l in laps):
        raise ValueError("Invalid evidence collection")
    if any(l.source!="REPLAY" or l.profile_id!=profile_id or l.recording_id!=recording_id for l in laps):
        raise ValueError("Evidence belongs to another recording")
    if len({(l.session_uid,l.player_index) for l in laps})>1:
        raise ValueError("Mixed session evidence")
    if any(a.end_sequence>b.start_sequence for a,b in zip(laps,laps[1:])):
        raise ValueError("Overlapping lap evidence")
    groups=[]
    current=[]
    numbers={}
    def key(l):
        return l.setup_id,l.context,l.weather,l.compound
    def flush():
        if current:
            groups.append(tuple(current))
            current.clear()
    for lap in laps:
        if lap.setup_id is not None:
            numbers.setdefault(lap.setup_id,len(numbers)+1)
        if not lap.eligible:
            flush()
            continue
        if current and (key(lap)!=key(current[-1])
                        or lap.start_sequence!=current[-1].end_sequence
                        or lap.lap!=current[-1].lap+1
                        or len(current)>=MAX_TRIAL_LAPS):
            flush()
        current.append(lap)
    flush()
    stints=[]
    for i,group in enumerate(groups[:MAX_STINTS],1):
        selected=next((candidate for j in range(len(group)-2)
                        if (candidate:=matched_run(group[j:j+3]))),())
        report=diagnose_run(selected)
        stints.append(Stint(i,numbers.get(group[0].setup_id,0),group,report))
    observations=[]
    for lap in laps:
        if not (lap.samples or lap.rotation_episodes or lap.resources):
            continue
        # Retain at most one original witness per symptom code and lap.
        # The separate strict diagnostic retains its own detailed regions.
        witnesses={}
        for event in observe_lap(lap):
            witnesses.setdefault((event.code,event.traffic_state),event)
        observations.append(LapObservation(lap.lap,lap.lap_time_ms,lap.coverage,
            len(lap.samples),lap.exclusions,tuple(witnesses.values()),lap.start_sequence,lap.traffic_bins,lap.resources))
    # Separate regional hypotheses. Never insert these laps into A/B or
    # the garage gate. A traffic-only exclusion outside an observed region
    # is not a reason to discard measured recurring behaviour in that region.
    regional=[]
    for i in range(len(laps)-2):
        window=laps[i:i+3]
        if all(l.eligible for l in window) or not all(
                set(l.exclusions)<=TRAFFIC_EXCLUSIONS for l in window):
            continue
        if any(key(a)!=key(b) or a.end_sequence!=b.start_sequence or
               b.lap!=a.lap+1 for a,b in zip(window,window[1:])):
            continue
        diagnosis=diagnose_run(window,local_traffic=True)
        if diagnosis.diagnoses:
            regional.append(Stint(len(regional)+1,numbers.get(window[0].setup_id,0),window,diagnosis))
        if len(regional)>=MAX_STINTS:
            break
    # Local archive report uses the very same scoped location mechanism as LIVE.
    # Never attach a later session layout to an earlier lap. Limit this extra
    # report to five distinct repeated observations with actual source laps.
    layouts={(l.context,l.track_length_m,l.sector_starts_m) for l in laps
             if l.context is not None and l.track_length_m is not None and l.sector_starts_m is not None}
    localized=[];passport=None
    if len(layouts)==1:
        key,length,sectors=next(iter(layouts))
        if len(key)==13:
            ctx=dict(packet_format=key[0],game_build=key[1],circuit_id=key[10],
                     track_length_m=length,sector_starts_m=sectors)
            passport=track_profile(ctx,length)
            source_laps={l.start_sequence:l for l in laps
                         if (l.context,l.track_length_m,l.sector_starts_m)==(key,length,sectors)}
            witnesses={}
            for row in observations:
                if row.start_sequence not in source_laps:
                    continue
                for event in row.symptoms:
                    # Tyre wear is cumulative; a sampled location is not
                    # the cause or a local corner measurement.
                    if event.sector not in (1,2,3) or event.code.startswith("tyre_wear_"):
                        continue
                    k=(event.code,event.bin_index,event.phase,event.sector)
                    witnesses.setdefault(k,[]).append(row.start_sequence)
            for (code,bin_index,phase,sector),refs in sorted(witnesses.items(),key=lambda e:(-len(e[1]),e[0][0],e[0][1])):
                if len(set(refs))<2 or len(localized)>=5:
                    continue
                support=[source_laps[r] for r in sorted(set(refs))[-8:]]
                region=(bin_index*50,(bin_index+1)*50)
                loc=locate_laps(ctx,length,region,phase,sector,support)
                if not loc:
                    continue
                if any(old_code==code and old_loc.topic==loc.topic for old_code,old_loc,_ in localized):
                    continue
                localized.append((code,loc,tuple(l.lap for l in support)))
    return IntelligenceReport(profile_id,recording_id,len(laps),sum(l.eligible for l in laps),
        tuple(Counter(reason for lap in laps for reason in lap.exclusions).most_common()),
        tuple(stints),max(0,len(groups)-MAX_STINTS),tuple(observations),tuple(regional),
        tuple(localized),passport)




OBSERVATION_LABELS = {
    "steering_response":"рост угла руля без соответствующего роста боковой нагрузки",
    "loaded_steering_reversal":"смена направления руля под боковой нагрузкой",
    "exit_throttle_lift":"сброс газа на выходе из поворота",
    "brake_reapplication":"повторное нажатие тормоза",
    "vertical_load_change":"резкое изменение вертикальной нагрузки",
    "tyre_surface":"разница поверхностной температуры шин одной оси",
    "tyre_wear":"разница износа шин одной оси",
    "wheel_rotation_drop":"падение скорости вращения колеса относительно машины",
    "rear_rotation_excess":"ускоренное вращение заднего колеса",
}


def observation_text(report):
    """Evidence from all stages, including laps excluded from controlled A/B.

    No causal interpretation, setup recommendation or eligible-lap promotion.
    """
    rows=report.observations
    if not rows:
        return "Наблюдения: нет измеренных участков кругов."
    covered=sum(x.sample_count>0 for x in rows)
    lines=[f"Наблюдения по телеметрии: {covered} из {report.completed_laps} кругов с измеренными участками."]
    if covered:
        coverage=[x.coverage for x in rows if x.sample_count]
        lines.append(f"Покрытие участков: {min(coverage):.0%}–{max(coverage):.0%}.")
    traffic=Counter(state for row in rows for _,state in row.traffic_bins)
    if traffic:
        lines.append(f"Измеренные участки по 50 м: {traffic[CLEAR]} без близких машин, "
                     f"{traffic[NEAR]} рядом с машинами, {traffic[UNKNOWN]} с неизвестным трафиком.")
    resources=[row.resources for row in rows if row.resources is not None]
    if resources:
        fuel=[r.fuel_used_kg for r in resources if r.fuel_used_kg is not None]
        wear=[r.wear_delta_pp for r in resources if r.wear_delta_pp is not None]
        if fuel:
            lines.append(f"Топливо: измеренное снижение {min(fuel):.2f}–{max(fuel):.2f} кг за круг "
                         f"({len(fuel)} из {report.completed_laps} кругов).")
        else:
            lines.append("Топливо: расход за полный круг не подтверждён.")
        if wear:
            names=("ЗЛ","ЗП","ПЛ","ПП")
            lines.append("Изменение износа, п.п. за круг "
                         f"({len(wear)} из {report.completed_laps}): "+
                         "; ".join(f"{name} {min(v[i] for v in wear):.2f}–{max(v[i] for v in wear):.2f}"
                                    for i,name in enumerate(names))+".")
        else:
            lines.append("Износ: нет подтверждённых изменений всех четырёх шин за полный круг.")
        if any(r.changes for r in resources):
            lines.append("Зафиксированы изменения состояния машины, шин или топлива; такие круги не используются для строгого сравнения.")
    families={}
    states={}
    for row in rows:
        for event in row.symptoms:
            family=next((k for k in OBSERVATION_LABELS if event.code==k or
                         event.code.startswith(k+"_")),None)
            if family:
                families.setdefault(family,set()).add((row.lap,row.start_sequence))
                states.setdefault(family,set()).add(event.traffic_state)
    for family, seen in sorted(families.items(),key=lambda item:(-len(item[1]),item[0]))[:5]:
        laps=", ".join(map(str,sorted({n for n,_ in seen})[:8]))
        qualifiers=[]
        if CLEAR in states[family]:
            qualifiers.append("в том числе без близких машин")
        if NEAR in states[family]:
            qualifiers.append("рядом с машинами")
        if UNKNOWN in states[family]:
            qualifiers.append("трафик не подтверждён")
        lines.append(f"• {OBSERVATION_LABELS[family]} — круги {laps} ({len(seen)}); "
                     +", ".join(qualifiers)+".")
    if not families:
        lines.append("По доступным измерениям выделенных эпизодов нет.")
    if report.regional_stints:
        lines.append("Повторяющиеся симптомы в подтверждённых свободных участках (отдельно от A/B):")
        shown=set()
        for stint in report.regional_stints:
            for d in stint.report.diagnoses:
                identity=(stint.setup_number,d.code,d.first_bin,d.last_bin)
                if identity in shown or len(shown)>=4:
                    continue
                shown.add(identity)
                lines.append(f"• SETUP №{stint.setup_number}: {d.title}, "
                             f"{50*d.first_bin}–{50*(d.last_bin+1)} м, "
                             f"круги {', '.join(str(e.lap) for e in d.evidence)}. "
                             f"{d.interpretation}")
        lines.append("Локальные симптомы не разрешают команду изменения сетапа или сравнение полного времени кругов.")
    lines.append("Это наблюдения, не доказательство проблемы сетапа. Трафик, ошибки пилота и условия могут влиять на результат.")
    if report.track:
        lines.append(f"Трасса: {report.track['circuit']} · {report.track['turns']} пронумерованных поворотов в справочнике.")
    if report.localized:
        lines.append("Повторные измерения по участкам (не диагноз сетапа):")
        for code,loc,laps in report.localized:
            family=next((k for k in OBSERVATION_LABELS if code==k or code.startswith(k+"_")),None)
            if family:
                lines.append(f"• {loc.text} {OBSERVATION_LABELS[family]}; круги "+", ".join(map(str,laps))+".")
    return "\n".join(lines)


def compare_stints(report, baseline, variant, *, count, car_revision, objective,
                   confirmed=False, variant_report=None, cross_confirmed=False):
    """Explicit selection of the first N consecutive laps of both shown blocks."""
    if type(count) is not int or not 3<=count<=MAX_TRIAL_LAPS:
        raise ValueError("Необходимо от 3 до 8 кругов")
    other=report if variant_report is None else variant_report
    if other.profile_id!=report.profile_id:
        raise ValueError("Experiment owner mismatch")
    cross=other.recording_id!=report.recording_id
    if (type(baseline) is not int or type(variant) is not int
            or not 0<=baseline<len(report.stints) or not 0<=variant<len(other.stints)
            or (not cross and baseline==variant)):
        raise ValueError("Выберите две разные серии")
    a,b=report.stints[baseline],other.stints[variant]
    context=ExperimentContext(report.profile_id,car_revision,objective,confirmed,cross and cross_confirmed)
    if len(a.laps)<count or len(b.laps)<count:
        return ExperimentResult(ExperimentRecipe(context,tuple(map(reference,a.laps[:count])),
            tuple(map(reference,b.laps[:count]))),"insufficient",("equal_3_to_8_consecutive_laps_required",))
    return evaluate(context,a.laps[:count],b.laps[:count])


def diagnosis_text(stint):
    """Bounded Russian copy with observed facts separated from hypotheses."""
    report=stint.report
    if not report.diagnoses:
        if report.status=="no_repeated_symptom":
            return "Повторяющиеся симптомы не подтверждены. Это не доказывает, что сетап оптимален."
        return "Недостаточно сопоставимых чистых кругов для диагноза."
    lines=[]
    for d in report.diagnoses:
        laps=", ".join(str(n) for n in sorted({s.lap for s in d.evidence}))
        lines.append(f"{d.title} · круги {laps}\n"
                     f"Зона: {d.first_bin*50}–{(d.last_bin+1)*50} м от линии старта.\n"
                     f"{d.interpretation}\n"
                     f"Другие причины: {'; '.join(d.alternatives)}.")
        if d.corroboration:
            lines.append("Дополнительное подтверждение: на тех же кругах рядом по дистанции измерены изменение вращения заднего колеса и сброс газа. Допустим контролируемый пробный шаг при проверке гаража.")
        for test in d.possible_tests:
            direction={"increase":"увеличение","decrease":"уменьшение","inspect":"проверка"}.get(test.direction,"проверка")
            lines.append(f"Гипотеза для теста: {CONTROLS[test.parameter].title} — {direction}. "
                         f"{test.rationale}\nКомпромисс: {test.tradeoff}")
    if not any(d.corroboration for d in report.diagnoses):
        lines.append("Независимого подтверждения для конкретной корректировки пока нет; доступны проверки, а не численная рекомендация.")
    lines.append("Изменение не предписано. Доступность в гараже, шаг, условия и эффект требуют проверки.")
    return "\n\n".join(lines)


REASONS={
    "equal_3_to_8_consecutive_laps_required":"В обеих сериях должно быть выбранное число чистых кругов (3–8).",
    "driver_conditions_confirmation_required":"Подтвердите ревизию машины и сопоставимость условий.",
    "invalid_or_mixed_trial":"Серии не имеют полного подтверждённого контекста или содержат несопоставимые круги.",
    "same_configuration":"Это один и тот же сетап.",
    "overlap_or_wrong_trial_order":"Базовая серия должна предшествовать тестовой без пересечения.",
    "overlapping_session_laps":"Круги из записей пересекаются.",
    "different_game_or_circuit_context":"Различаются версия, режим или трасса.",
    "one_or_two_setup_changes_required":"Для контролируемого теста измените один или два параметра.",
    "different_car_assists_or_hidden_setup":"Различаются машина, помощники или дополнительные настройки.",
    "different_weather_or_compound":"Различаются погода или состав шин.",
    "temperature_mismatch":"Температуры трассы или воздуха различаются более чем на 2 °C.",
    "fuel_mismatch":"Разница топлива в начале парных кругов превышает 1 кг.",
    "tyre_age_or_wear_mismatch":"Различаются возраст или износ шин.",
    "cross_recording_confirmation_required":"Подтвердите порядок и сопоставимость двух записей.",
    "weekend_not_verified":"Общий уик-энд не подтверждён.",
    "unknown_objective":"Цель сравнения не выбрана.",
}


def result_text(result):
    if result.status in ("insufficient","incomparable"):
        return "Сравнение не подтверждено. "+" ".join(REASONS.get(r,"Условия не подтверждены.") for r in result.reasons)
    status={"observed_faster":"Тестовая серия быстрее по наблюдениям",
            "observed_slower":"Тестовая серия медленнее по наблюдениям",
            "inconclusive":"Разница темпа неубедительна"}
    changes="; ".join(f"{PARAMETERS[k][0]} {format_value(k,a)} → {format_value(k,b)}"
                     for k,a,b in result.changes)
    lines=[f"{status[result.pace_status]}. Пар кругов: {len(result.paired_delta_ms)}.",
           "Изменения: "+changes,
           f"Медиана B − A: {result.median_delta_ms/1000:+.3f} с. "
           f"Порог различимости: {result.noise_ms/1000:.3f} с."]
    if result.consistency_status is None:
        lines.append("Стабильность: требуется минимум 5 кругов в серии.")
    else:
        lines.append(f"Разброс (MAD): {result.baseline_mad_ms/1000:.3f} → {result.variant_mad_ms/1000:.3f} с.")
    if result.baseline_wear_pp is None or result.variant_wear_pp is None:
        lines.append("Износ: недостаточно измерений.")
    else:
        names=("задняя левая","задняя правая","передняя левая","передняя правая")
        lines.append("Износ, п.п. за круг: "+"; ".join(f"{n} {a:.2f} → {b:.2f}"
            for n,a,b in zip(names,result.baseline_wear_pp,result.variant_wear_pp)))
    if result.baseline_fuel_kg is not None and result.variant_fuel_kg is not None:
        lines.append(f"Топливо за круг: {result.baseline_fuel_kg:.2f} → {result.variant_fuel_kg:.2f} кг.")
    else:
        lines.append("Расход топлива: недостаточно измерений.")
    if result.status=="tradeoff":
        lines.append("Компромисс: улучшение одной метрики сопровождается ухудшением другой.")
    objective={"pace":"темп","consistency":"стабильность","tyre_life":"износ","balanced":"баланс"}
    outcome={"observed_faster":"зафиксировано улучшение","observed_slower":"зафиксировано ухудшение",
             "better":"зафиксировано улучшение","worse":"зафиксировано ухудшение",
             "tradeoff":"компромисс","mixed":"разнонаправленные изменения",
             "inconclusive":"неубедительно","insufficient_metric":"недостаточно измерений"}
    lines.append(f"Цель ({objective[result.recipe.context.objective]}): {outcome[result.objective_status]}.")
    lines.append("Наблюдаемая разница, не доказательство причинного эффекта или универсального преимущества.")
    return "\n\n".join(lines)

