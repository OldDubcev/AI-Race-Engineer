"""B1: descriptive symptoms plus repeated, non-causal engineering hypotheses.

50 m sampling does NOT resolve wheel lockup or rapid countersteer reliably.
Wheel slip wire values are not interpreted as percentages or physical units.
No recommendation, garage range, execution, radio or optimising an unsafe lap.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
import math
from statistics import median

from setup_corner_phases import classify_lap_phases, matched_run, _valid, _adjacent, _turn
from setup_knowledge import CONTROLS
from setup_run_evidence import (LapEvidence, BIN_METRES, FINE_BIN_METRES, DistanceSample, SensorBlock, RUN_CHANNELS, TTL,
    RESOURCE_MIN_COVERAGE, RESOURCE_MAX_GAP_SECONDS)
from setup_telemetry import FIELDS
from setup_wheel_rotation import RotationEpisode
from setup_traffic import event_state, CLEAR, UNKNOWN


@dataclass(frozen=True)
class Symptom:
    code: str
    lap: int
    bin_index: int
    distance_m: float
    speed_kph: float
    metrics: tuple[tuple[str,float], ...]
    sequences: tuple[int, ...]
    excluded_reasons: tuple[str, ...]
    traffic_state: str = UNKNOWN
    event_sequence: int | None = None
    phase: str | None = None
    sector: int | None = None
    local_traffic_state: str = UNKNOWN


@dataclass(frozen=True)
class ParameterHypothesis:
    parameter: str
    direction: str  # inspect / increase / decrease, never an edit request
    rationale: str
    tradeoff: str


@dataclass(frozen=True)
class Diagnosis:
    code: str
    title: str
    interpretation: str
    alternatives: tuple[str,...]
    evidence: tuple[Symptom,...]
    first_bin: int
    last_bin: int
    possible_tests: tuple[ParameterHypothesis,...]
    status: str = "hypothesis_only"
    corroboration: tuple[Symptom,...] = ()
    engineering_trial: object = None


@dataclass(frozen=True)
class DiagnosticReport:
    status: str
    diagnoses: tuple[Diagnosis,...]
    limitations: tuple[str,...]
    additional_regions: int = 0


def _finite(v):
    return type(v) in (int,float) and math.isfinite(v)


def _source(v, sample):
    return type(v) is int and 1<=v<=sample.sequence


def _axle(values, offset, low, high):
    return isinstance(values,tuple) and len(values)==4 and all(
        _finite(x) and low<=x<=high for x in values[offset:offset+2])


def observe_lap(lap):
    """Observations alone are allowed for offline calibration of excluded laps.

    Each detected event carries the original exclusions and exact source
    sequence IDs. No knowledge base or vehicle cause is applied here.
    """
    phases=classify_lap_phases(lap)
    phase_by_bin={p.bin_index:p.phase for w in phases.windows for p in w.points}
    window_by_bin={p.bin_index:w.first_bin for w in phases.windows for p in w.points}
    out=[]
    previous=None
    before=None
    def record(code,s,metrics,*refs):
        if all(_source(r,s) for r in refs):
            out.append(Symptom(code,lap.lap,s.bin_index,s.distance_m,s.speed_kph,
                tuple(metrics),tuple(sorted(set((s.sequence,*refs)))),lap.exclusions,event_sequence=s.sequence))
    for s in lap.samples:
        # Tyre facts need their own valid measurement and location, not
        # lateral-G or unrelated wheels. No causal diagnosis from this alone.
        tyre_location=(type(s.sequence) is int and lap.start_sequence<=s.sequence<lap.end_sequence
                      and type(s.bin_index) is int and _finite(s.distance_m)
                      and 0<=s.distance_m<30000 and s.bin_index==int(s.distance_m//BIN_METRES)
                      and _finite(s.game_seconds) and s.game_seconds>=0
                      and _finite(s.speed_kph) and 50<=s.speed_kph<=450)
        if tyre_location:
            for axle,offset in (("rear",0),("front",2)):
                if lap.weather in (0,1,2) and _axle(s.tyre_surface_c,offset,1,200):
                    delta=s.tyre_surface_c[offset]-s.tyre_surface_c[offset+1]
                    if abs(delta)>=12:
                        record("tyre_surface_"+axle+("_left" if delta>0 else "_right"),
                               s,(("surface_delta_c",delta),),s.control_sequence)
                if _axle(s.tyre_wear_pct,offset,0,100):
                    delta=s.tyre_wear_pct[offset]-s.tyre_wear_pct[offset+1]
                    if abs(delta)>=5:
                        record("tyre_wear_"+axle+("_left" if delta>0 else "_right"),
                               s,(("wear_delta_pp",delta),),s.damage_sequence)
        if not _valid(s,lap):
            previous=before=None
            continue
        a=previous if previous is not None and _adjacent(previous,s) else None
        if a is None:
            before=None
        elif s.speed_kph>=50 and a.speed_kph>=50:
            phase=phase_by_bin.get(s.bin_index)
            old=phase_by_bin.get(a.bin_index)
            dsteer=abs(s.steer)-abs(a.steer)
            dg=abs(s.lateral_g)-abs(a.lateral_g)
            # Compare nearby samples only at similar speed and pedals.
            # No direct claim of slip angle/understeer.
            if (phase in ("turn_entry","cornering") and old in ("turn_entry","cornering")
                    and s.steer*a.steer>0 and s.lateral_g*a.lateral_g>0
                    and abs(s.speed_kph-a.speed_kph)<=10
                    and abs(s.throttle-a.throttle)<=.15 and abs(s.brake-a.brake)<=.15
                    and dsteer>=.10 and dg<=.05):
                record("steering_response",s,(("steer_input_increase",dsteer),("lateral_g_change",dg)),
                    a.sequence,a.control_sequence,a.g_sequence,s.control_sequence,s.g_sequence)
            # Opposite steering with the same direction of sustained lateral
            # load is a correction candidate, not proof of oversteer.
            if (s.steer*a.steer<0 and min(abs(s.steer),abs(a.steer))>=.12
                    and s.lateral_g*a.lateral_g>0
                    and min(abs(s.lateral_g),abs(a.lateral_g))>=.65):
                record("loaded_steering_reversal",s,(("steer_before",a.steer),
                    ("steer_after",s.steer),("lateral_g_after",s.lateral_g)),
                    a.sequence,a.control_sequence,a.g_sequence,s.control_sequence,s.g_sequence)
            # A lift on entry to a distinct following turn is not an exit
            # event of the preceding turn (e.g. a left-right combination).
            # Retain unknown/isolated phases conservatively; never use a
            # confirmed new turn as corroboration of lost exit traction.
            next_turn=(phase in ("turn_entry","cornering","approach_braking")
                       and window_by_bin.get(s.bin_index)!=window_by_bin.get(a.bin_index))
            if (old in ("turn_exit","exit_acceleration") and not next_turn
                    and a.throttle>=.65 and a.throttle-s.throttle>=.25
                    and max(s.brake,a.brake)<.10 and s.speed_kph-a.speed_kph<=2):
                record("exit_throttle_lift",s,(("throttle_drop",a.throttle-s.throttle),
                    ("throttle_before",a.throttle),("throttle_after",s.throttle),
                    ("speed_change_kph",s.speed_kph-a.speed_kph)),
                    a.sequence,a.control_sequence,s.control_sequence)
            if (before is not None and _adjacent(before,a) and phase in ("turn_entry","cornering")
                    and before.brake>=.30 and a.brake<=.12 and s.brake>=.30):
                record("brake_reapplication",s,(("brake_reapplied",s.brake),
                    ("brake_before_release",before.brake)),
                    before.sequence,before.control_sequence,a.sequence,a.control_sequence,s.control_sequence)
            if (_finite(s.vertical_g) and _finite(a.vertical_g)
                    and max(abs(s.vertical_g),abs(a.vertical_g))<=10
                    and abs(s.vertical_g-a.vertical_g)>=1.2):
                record("vertical_load_change",s,(("vertical_g_change",s.vertical_g-a.vertical_g),),
                    a.sequence,a.g_sequence,s.g_sequence)
        before,previous=a,s
    for e in lap.rotation_episodes:
        if (not isinstance(e,RotationEpisode) or e.code not in ("wheel_rotation_drop","rear_rotation_excess")
                or e.wheel not in ("rl","rr","fl","fr") or not _finite(e.distance_m)
                or not 0<=e.distance_m<30000 or not _finite(e.speed_kph)
                or not _finite(e.extreme_ratio) or not _finite(e.duration_s)
                or not .08-1e-9<=e.duration_s<=2 or type(e.samples) is not int or e.samples<3
                or (e.code=="wheel_rotation_drop" and not 0<=e.extreme_ratio<.45)
                or (e.code=="rear_rotation_excess" and
                    (e.wheel not in ("rl","rr") or e.extreme_ratio<=1.35))
                or not lap.start_sequence<=e.start_sequence<=e.end_sequence<lap.end_sequence
                or not isinstance(e.source_sequences,tuple) or len(e.source_sequences)<3
                or e.start_sequence not in e.source_sequences or e.end_sequence not in e.source_sequences
                or not all(type(n) is int and 1<=n<lap.end_sequence for n in e.source_sequences)):
            continue
        out.append(Symptom(e.code+"_"+e.wheel,lap.lap,int(e.distance_m//BIN_METRES),
            e.distance_m,e.speed_kph,(("wire_speed_ratio",e.extreme_ratio),
             ("duration_s",e.duration_s),("samples",float(e.samples))),
            e.source_sequences,lap.exclusions,event_sequence=e.start_sequence))
    # Use surrounding bins because several symptoms depend on previous
    # controls or sustained rotation. This is proximity, not causation.
    bins=dict(lap.traffic_bins)
    local=dict(lap.local_traffic_bins) if lap.local_traffic_bins else bins
    by_bin={s.bin_index:s for s in lap.samples}
    def sector(e):
        sample=by_bin.get(e.bin_index)
        v=data_for(sample,lap)[0].get("sector") if sample is not None else None
        return int(v)+1 if v in (0,1,2) else None
    return tuple(replace(e,traffic_state=event_state(bins,e.bin_index,
                     radius=0 if e.code.startswith("tyre_") else 2),
                    local_traffic_state=event_state(local,e.bin_index,radius=0 if e.code.startswith("tyre_") else 2),
                    phase=phase_by_bin.get(e.bin_index),sector=sector(e)) for e in out)


def _test(key,direction,why):
    return ParameterHypothesis(key,direction,why,CONTROLS[key].tradeoff)


def _explain(code, symptoms, corroboration=()):
    speed=median(s.speed_kph for s in symptoms)
    if code=="steering_response":
        tests=(_test("front_wing","inspect","Сопоставить траекторию и аэродинамический баланс на скорости."),) if speed>=180 else (
                _test("front_anti_roll_bar","inspect","Сопоставить траекторию и баланс механического сцепления."),)
        return ("Реакция на руление","Команда руления растёт без роста боковой нагрузки; возможна недостаточная поворачиваемость.",
            ("Траектория и точка входа","Состояние передних шин","Изменение радиуса поворота"),tests)
    if code=="loaded_steering_reversal":
        tests=(_test("rear_wing","inspect","Проверить аэродинамическую стабильность и траекторию."),) if speed>=180 else (
                _test("rear_anti_roll_bar","inspect","Сопоставить коррекцию рулём и стабильность задней оси."),)
        return ("Коррекция рулём под нагрузкой","Повторяется смена направления руления при боковой нагрузке; возможна избыточная поворачиваемость.",
            ("Намеренная смена направления","Поребрик","Действия пилота и траектория"),tests)
    if code=="exit_throttle_lift":
        return ("Сброс газа на разгоне","После начала разгона повторяется сброс газа без торможения. Причина потери тяги не установлена.",
            ("Дозирование газа пилотом","Следующий поворот","Сцепление задних шин"),
            (_test("on_throttle_diff","inspect","Сначала отличить намеренный сброс газа от потери тяги."),))
    if code=="brake_reapplication":
        return ("Повторное торможение","В одной зоне повторяется отпускание и повторное нажатие тормоза. Блокировка колёс не подтверждена.",
            ("Тормозная техника","Изменение траектории","Особенность связки поворотов"),
            (_test("brake_pressure","inspect","Проверить дозирование тормозного усилия."),
             _test("front_brake_bias","inspect","Проверить баланс торможения без предположения о блокируемой оси.")))
    if code=="vertical_load_change":
        return ("Перепад вертикальной нагрузки","Повторяется изменение вертикальной нагрузки. Контакт днища с покрытием или поребрик не доказан.",
            ("Рельеф трассы","Поребрик","Изменение траектории"),
            (_test("front_ride_height","inspect","Проверить рабочий запас клиренса."),
             _test("rear_ride_height","inspect","Проверить рабочий запас клиренса.")))
    if code.startswith("wheel_rotation_drop_"):
        return ("Падение скорости вращения колеса","При торможении повторяется относительное падение скорости вращения одного колеса с последующим восстановлением. Возможна блокировка, но абсолютная скорость шины не подтверждена.",
            ("Неровность или разгрузка колеса","Неравномерное сцепление","Особенность сигнала Motion Ex"),
            (_test("brake_pressure","inspect","Проверить дозирование тормозов и подтверждение блокировки."),
             _test("front_brake_bias","inspect","Проверить баланс тормозов без неподтверждённого направления.")))
    if code.startswith("rear_rotation_excess_"):
        direction="decrease" if corroboration else "inspect"
        explanation=(" На тех же кругах рядом по дистанции подтверждён последующий сброс газа."
                     if corroboration else " Сопутствующая потеря тяги не подтверждена.")
        return ("Избыточная скорость вращения заднего колеса","Под газом повторяется относительное ускорение вращения заднего колеса. Возможна пробуксовка, но физический коэффициент скольжения неизвестен."+explanation,
            ("Разгрузка колеса","Техника газа","Особенность сигнала Motion Ex"),
            (_test("on_throttle_diff",direction,"Проверить гипотезу более плавной передачи тяги." if corroboration
                   else "Сопоставить вращение задних колёс с реакцией пилота на разгоне."),))
    if code.startswith(("tyre_surface_","tyre_wear_")):
        axle,side=code.split("_")[-2:]
        wheel=axle+"_"+side
        return ("Асимметрия шин","Повторяется разница "+("температуры" if code.startswith("tyre_surface") else "износа")+" шин одной оси.",
            ("Направление и нагрузка поворотов","Траектория пилота","Неравномерность условий"),
            (_test(wheel+"_pressure","inspect","Проверить давление и рабочее состояние конкретной шины."),
             _test(axle+"_camber","inspect","Проверить геометрию без предположения о направлении изменения.")))
    raise ValueError("Unknown symptom")


def traction_corroboration(primary, groups):
    """Directional trial requires two distinct measured signals on >=3 laps.

    No independent confirmation from a different lap, different corner, or
    an unconfirmed traffic region. Relative wheel speed still isn't slip ratio.
    """
    if (len({s.lap for s in primary})<3 or
            any(not s.code.startswith("rear_rotation_excess_") or s.traffic_state!=CLEAR
                for s in primary)):
        return ()
    supporting=[]
    for rotation in primary:
        candidates=[e for i in range(rotation.bin_index,rotation.bin_index+3)
                    for e in groups.get(("exit_throttle_lift",i),())
                    if e.lap==rotation.lap and e.traffic_state==CLEAR
                    and 0<=e.distance_m-rotation.distance_m<=100
                    and type(rotation.event_sequence) is int and type(e.event_sequence) is int
                    and rotation.event_sequence<e.event_sequence
                    and set(rotation.sequences)-set(e.sequences)
                    and set(e.sequences)-set(rotation.sequences)]
        if not candidates:
            return ()
        supporting.append(min(candidates,key=lambda e:(e.bin_index,min(e.sequences))))
    return tuple(supporting)


LIMITATIONS=("Шаг, доступность регулировки и Parc Fermé не проверены.",
    "Динамика с шагом 50 м не подтверждает мгновенные явления; относительное вращение из Motion Ex не является измеренным коэффициентом скольжения.",
    "Причина и эффект изменения сетапа требуют контролируемого A/B; не инструкция к изменению.")


def diagnose_run(laps, *, local_traffic=False, live_observation=False):
    """Require same owner, setup, conditions and >=3 consecutive usable laps.

    For each symptom use same bin and code, support from distinct laps.
    All candidates must persist on at least 3 laps; no exact values or actions.
    """
    clean=matched_run(laps,local_traffic=local_traffic,live_observation=live_observation)
    if not clean:
        return DiagnosticReport("insufficient_comparable_laps",(),LIMITATIONS)
    # Restrict repeated evidence to supported dry sessions: no calibrating dry
    # grip hypotheses on weather codes for rain or unknown wetness.
    if clean[0].weather not in (0,1,2):
        return DiagnosticReport("weather_unvalidated",(),LIMITATIONS)
    groups=defaultdict(list)
    for lap in clean:
        for s in observe_lap(lap):
            if local_traffic and s.traffic_state!=CLEAR:
                continue
            groups[(s.code,s.bin_index)].append(s)
    # Adjacent repeated bins of the same symptom are one region, not
    # dozens of messages. Keep evidence at the strongest observed bin.
    supported={}
    for (code,bin_index),symptoms in groups.items():
        distinct={s.lap:s for s in symptoms}
        if len(distinct)>=3:
            supported.setdefault(code,[]).append((bin_index,tuple(distinct.values())))
    result=[]
    for code,items in supported.items():
        regions=[]
        for item in sorted(items):
            if not regions or item[0]!=regions[-1][-1][0]+1:
                regions.append([])
            regions[-1].append(item)
        for region in regions:
            _,evidence=max(region,key=lambda item:len(item[1]))
            corroboration=traction_corroboration(evidence,groups) if code.startswith("rear_rotation_excess_") else ()
            title,meaning,alternatives,tests=_explain(code,evidence,corroboration)
            result.append(Diagnosis(code,title,meaning,alternatives,evidence,
                region[0][0],region[-1][0],tests,corroboration=corroboration))
    for trial in engineering_trials(clean):
        events=tuple(Symptom("engineering:"+trial.code,o.lap,o.bin_index,o.distance_m,
             dict(o.metrics)["speed_kph"],o.metrics,o.sequences,(),CLEAR,
             event_sequence=max(o.sequences)) for o in trial.observations)
        result.append(Diagnosis("engineering:"+trial.parameter+":"+trial.direction,
            CONTROLS[trial.parameter].title,trial.rationale,trial.alternatives,events,
            trial.region_m[0]//50,trial.region_m[1]//50-1,
            (_test(trial.parameter,trial.direction,trial.rationale),),engineering_trial=trial))
    # Bounded display payload: order by support and distance, not a fabricated
    # severity. Full observations remain available to audit.
    result.sort(key=lambda d:(not bool(d.corroboration or d.engineering_trial),-len(d.evidence),d.first_bin,d.code))
    def family(d):
        if d.engineering_trial:
            return CONTROLS[d.engineering_trial.parameter].group
        if d.code.startswith("tyre_"):
            return "tyres"
        if d.code in ("steering_response","loaded_steering_reversal"):
            return "balance"
        if d.code=="exit_throttle_lift" or d.code.startswith("rear_rotation_excess_"):
            return "traction"
        if d.code=="brake_reapplication" or d.code.startswith("wheel_rotation_drop_"):
            return "braking"
        return "vertical"
    # Ensure one well-supported region per observed family before additional
    # ones. A long asymmetric tyre stint must not hide a braking observation.
    chosen=[]
    families=set()
    for item in result:
        f=family(item)
        if f not in families:
            chosen.append(item)
            families.add(f)
    chosen.extend(item for item in result if item not in chosen)
    return DiagnosticReport("hypotheses_available" if result else "no_repeated_symptom",
                            tuple(chosen[:8]),LIMITATIONS,max(0,len(result)-8))


def diagnose_recording(laps):
    """Partition a single recording into ordered stable, consecutive stints.

    Different setups are legitimate within one recording; they never share
    observations. Ownership mismatch is not a legitimate stint change.
    """
    if len(laps)>256 or any(not isinstance(l,LapEvidence) for l in laps):
        raise ValueError("Invalid recording lap collection")
    if len({(l.profile_id,l.recording_id,l.session_uid,l.player_index) for l in laps})>1:
        raise ValueError("Mixed recording owner")
    stints=[]
    current=[]
    previous=None
    def context(l):
        return l.setup_id,l.context,l.weather,l.compound
    for lap in laps:
        if previous is not None and lap.start_sequence<previous.end_sequence:
            raise ValueError("Overlapping recording evidence")
        previous=lap
        if not lap.eligible:
            if current:
                stints.append(tuple(current))
            current=[]
            continue
        if current and (context(lap)!=context(current[-1])
                or lap.start_sequence!=current[-1].end_sequence
                or lap.lap!=current[-1].lap+1):
            stints.append(tuple(current))
            current=[]
        current.append(lap)
    if current:
        stints.append(tuple(current))
    return tuple(diagnose_run(s) for s in stints)



# Evidence-bound engineering trials and regional A/B (Block B).
WHEELS=("rl","rr","fl","fr")
MIN_LAPS=3
RULE_SCHEMA="engineering-v1"

@dataclass(frozen=True)
class Rule:
    parameter: str
    phase: tuple
    metric: str
    guard: str
    alternatives: tuple
    # Numerical direction in a verified menu, not an unconditional remedy.
    direct: tuple = ()

RULES={
    "front_wing":Rule("front_wing",("cornering",),"steering_demand","rear_yaw",
        ("траектория и скорость входа","режим аэродинамики","передние шины и повреждения"),("increase",)),
    "rear_wing":Rule("rear_wing",("cornering",),"rear_yaw","steering_demand",
        ("смена направления","поребрик","режим аэродинамики и состояние шин"),("increase",)),
    "on_throttle_diff":Rule("on_throttle_diff",("turn_exit","exit_acceleration"),"rear_rotation","rear_yaw",
        ("дозирование газа","следующий поворот","работа TC и разгрузка колеса"),("decrease",)),
    "off_throttle_diff":Rule("off_throttle_diff",("turn_entry","cornering"),"steering_demand","rear_yaw",
        ("торможение","передача и торможение двигателем","линия входа"),("increase","decrease")),
    "front_camber":Rule("front_camber",("cornering",),"front_contact","braking_distance",
        ("нагрузка шины","давление","схождение и температура; нет трёх зон протектора")),
    "rear_camber":Rule("rear_camber",("cornering","turn_exit"),"rear_contact","rear_rotation",
        ("дифференциал","давление","нагрузка и состав шины")),
    "front_toe":Rule("front_toe",("turn_entry",),"steering_demand","front_contact",
        ("геометрия и подвеска","режим аэродинамики","неподтверждённый знак меню")),
    "rear_toe":Rule("rear_toe",("cornering","turn_entry"),"rear_yaw","rear_contact",
        ("дифференциал","геометрия и давление","неподтверждённый знак меню")),
    "front_suspension":Rule("front_suspension",("cornering","turn_entry"),"front_travel","front_load_loss",
        ("поребрик","клиренс","стабилизатор и шины"),("decrease",)),
    "rear_suspension":Rule("rear_suspension",("cornering","turn_exit"),"rear_travel","rear_load_loss",
        ("поребрик","дифференциал","клиренс и шины"),("decrease",)),
    "front_anti_roll_bar":Rule("front_anti_roll_bar",("cornering",),"steering_demand","rear_yaw",
        ("траектория","передняя подвеска и шины","аэродинамика"),("decrease",)),
    "rear_anti_roll_bar":Rule("rear_anti_roll_bar",("cornering",),"rear_yaw","rear_rotation",
        ("смена направления","шины и дифференциал","аэро и поребрики"),("decrease",)),
    "front_ride_height":Rule("front_ride_height",("cornering","turn_entry"),"front_height_loss","front_travel",
        ("неровность","передняя подвеска","топливо и аэрорежим"),("increase",)),
    "rear_ride_height":Rule("rear_ride_height",("cornering","turn_exit"),"rear_height_loss","rear_travel",
        ("неровность","задняя подвеска","нагрузка, тяга и топливо"),("increase",)),
    "brake_pressure":Rule("brake_pressure",("approach_braking","turn_entry"),"braking_distance","rear_yaw",
        ("ABS","баланс тормозов","сцепление и точка торможения"),("decrease",)),
    "front_brake_bias":Rule("front_brake_bias",("approach_braking","turn_entry"),"brake_imbalance","braking_distance",
        ("ABS","передние/задние шины","техника торможения и поверхность"),("increase","decrease")),
}
for name,w in zip(("rear_left","rear_right","front_left","front_right"),WHEELS):
    k=name+"_pressure"
    RULES[k]=Rule(k,("cornering","turn_exit","turn_entry"),"contact_"+w,"thermal_"+w,
        ("нагрузка конкретного колеса","состав и возраст шин","прогрев и давление; нет универсального окна"))
assert set(RULES)==set(FIELDS)

@dataclass(frozen=True)
class RegionObservation:
    parameter: str
    lap: int
    bin_index: int
    distance_m: float
    phase: str
    sector: int | None
    metrics: tuple
    sequences: tuple
    # Matched comparison uses actual input values, not an assertion by Qwen.
    signature: tuple
    primary: float
    guard: float
    fine_index: int | None = None  # distinct measured subsegment

@dataclass(frozen=True)
class EngineeringTrial:
    parameter: str
    direction: str
    code: str
    region_m: tuple
    phase: str
    sector: int | None
    observations: tuple
    alternatives: tuple
    rationale: str
    tradeoff: str

@dataclass(frozen=True)
class ParameterEffect:
    parameter: str
    region_m: tuple
    metric: str
    guard_metric: str
    baseline: float
    variant: float
    guard_baseline: float
    guard_variant: float
    status: str
    source_ranges: tuple
    # Reverting the one observed change is the only qualified direction
    # when the actual comparison was detrimental; no extrapolated step.
    followup_direction: str | None = None
    baseline_inputs: tuple = ()
    variant_inputs: tuple = ()


def finite(x):
    return type(x) in (int,float) and math.isfinite(x)


def data_for(s,lap):
    """Fresh packet-bound values with exact source sequence. Reject duplicates,
    future/cross-lap references, unknown packet channels and malformed ages.
    Older fixture samples remain usable by the legacy factual detectors.
    """
    if not isinstance(s,DistanceSample) or not _valid(s,lap):
        return {},{}
    data,refs={},{}
    kinds=set()
    for b in s.sensor_blocks:
        if (not isinstance(b,SensorBlock) or b.packet in kinds or b.packet not in TTL
                or type(b.sequence) is not int or not 1<=b.sequence<=s.sequence
                or not finite(b.game_seconds) or not 0<=s.game_seconds-b.game_seconds<=TTL[b.packet]
                or not isinstance(b.values,tuple)):
            return {},{}
        kinds.add(b.packet)
        for n,v in b.values:
            if n not in RUN_CHANNELS.get(b.packet,()) or n in data or not finite(v):
                return {},{}
            data[n]=v
            refs[n]=b.sequence
    return data,refs


def _vals(d,names):
    vals=tuple(d.get(n) for n in names)
    return vals if all(finite(x) for x in vals) else None

def _sensor_axle(d,name,axle):
    return _vals(d,tuple(name+"_"+w for w in (WHEELS[:2] if axle=="rear" else WHEELS[2:])))

def _mode(d):
    # Packet 16 takes precedence for actual 2026 cars. DRS alone never
    # represents active aero. In absence of 16 don't make an aero diagnosis.
    m=d.get("active_aero_mode")
    return m if m in (0,1) else None

def _smooth(d):
    return all(d.get("surface_type_"+w)==0 for w in WHEELS)

def _condition(d):
    return (_smooth(d) and d.get("traction_control") in (0,1,2) and
            d.get("abs_enabled") in (0,1) and d.get("actual_compound") in (16,17,18,19,20,21,22)
            and d.get("live_brake_bias") is not None and d.get("ers_deploy_mode") in (0,1,2,3))

def _compatible(a,b):
    # Same modes and surface; no gear change, intermittent mode/assist
    # or per-wheel missing facts should be translated into setup evidence.
    keys=("traction_control","abs_enabled","actual_compound","live_brake_bias",
          "ers_deploy_mode","gear")
    return (_condition(a) and _condition(b) and all(a.get(k) is not None and a[k]==b.get(k) for k in keys)
            and _mode(a) is not None and _mode(a)==_mode(b))

def _relative_loss(a,b):
    if a is None or b is None or min(map(abs,a))<=1e-6:
        return None
    return max((abs(x)-abs(y))/abs(x) for x,y in zip(a,b))

def _relative_change(a,b):
    if a is None or b is None or max(map(abs,a))<=1e-6:
        return None
    return max(abs(y-x) for x,y in zip(a,b))/max(map(abs,a))

def _contact(d,axle):
    # Ratio of reported lateral vs vertical per-wheel forces; wire units
    # may differ, so only same-channel/vehicle comparative proxy, NOT mu.
    lat,vert=_sensor_axle(d,"wheel_lat_force",axle),_sensor_axle(d,"wheel_vert_force",axle)
    if lat is None or vert is None or min(map(abs,vert))<=1e-6:
        return None
    return sum(abs(x)/abs(y) for x,y in zip(lat,vert))/2

def _single_contact(d,w):
    pair=_vals(d,("wheel_lat_force_"+w,"wheel_vert_force_"+w))
    return abs(pair[0])/abs(pair[1]) if pair is not None and abs(pair[1])>1e-6 else None

def _rear_rotation(d):
    v=_vals(d,tuple("wheel_speed_"+w for w in WHEELS))
    if v is None or min(v)<=1e-6:
        return None
    return max(v[:2])/median(v[2:])

def _braking_distance(a,s):
    # Distance required to lose one squared-speed unit under observed pedal.
    # Only meaningful for matched braking opportunity, not actual full stop.
    delta=a.speed_kph**2-s.speed_kph**2
    return (s.distance_m-a.distance_m)/delta if delta>100 and min(a.brake,s.brake)>=.3 else None

def _brake_imbalance(a,b):
    vals=_vals(a,tuple("wheel_speed_"+w for w in WHEELS))
    new=_vals(b,tuple("wheel_speed_"+w for w in WHEELS))
    if vals is None or new is None or min(vals)<=1e-6 or min(new)<0:
        return None
    return abs(median(new[:2])/median(vals[:2])-median(new[2:])/median(vals[2:]))

def _phase_points(lap):
    return {p.bin_index:p.phase for window in classify_lap_phases(lap).windows for p in window.points}

def _metric(rule,a,s,x,y):
    # All primary scores are "smaller is preferable" within matched context;
    # guards likewise. Some are relative proxies, not physical parameters.
    rear_yaw=abs(y["chassis_yaw"]) if "chassis_yaw" in y else None
    if not finite(rear_yaw):
        return None
    yaw_rate=abs(y.get("angular_vy",float("nan")))
    # Rotation response is interpreted only comparatively; unknown sign/axis
    # qualification makes absence or implausible zero response unusable.
    steer_angle=abs(y.get("front_wheels_angle",float("nan")))
    demand=steer_angle/max(yaw_rate,.02) if finite(steer_angle) and finite(yaw_rate) and yaw_rate>.02 else None
    contact={axle:_contact(y,axle) for axle in ("front","rear")}
    rear_rotation=_rear_rotation(y)
    brake_distance=_braking_distance(a,s)
    values={"rear_yaw":rear_yaw,"steering_demand":demand,
            "front_contact":-contact["front"] if contact["front"] is not None else None,
            "rear_contact":-contact["rear"] if contact["rear"] is not None else None,
            "rear_rotation":abs(rear_rotation-1) if rear_rotation is not None else None,
            "braking_distance":brake_distance,"brake_imbalance":_brake_imbalance(x,y)}
    for axle in ("front","rear"):
        travel=_relative_change(_sensor_axle(x,"suspension_position",axle),_sensor_axle(y,"suspension_position",axle))
        loss=_relative_loss(_sensor_axle(x,"wheel_vert_force",axle),_sensor_axle(y,"wheel_vert_force",axle))
        old,new=x.get(axle+"_aero_height"),y.get(axle+"_aero_height")
        height=(1-new/old if finite(old) and finite(new) and old>1e-6 and new>=0 else None)
        values.update({axle+"_travel":travel,axle+"_load_loss":max(loss,0) if loss is not None else None,
                       axle+"_height_loss":max(height,0) if height is not None else None})
    for w in WHEELS:
        c=_single_contact(y,w)
        p=y.get("tyre_pressure_"+w)
        t=y.get("tyre_surface_temp_"+w)
        old_t=x.get("tyre_surface_temp_"+w)
        # Validate actual pressure and temperature, but never infer a target
        # from them. Compare observed contact proxy plus thermal rise only.
        values["contact_"+w]=-c if c is not None and finite(p) and p>0 else None
        values["thermal_"+w]=abs(t-old_t) if finite(t) and finite(old_t) and finite(p) and p>0 else None
    # Front camber needs a separate braking guard, which is not measured in
    # the same cornering sample. A separate guard is obtained from lap pace/
    # wear and braking opportunities by the caller, not filled with a zero.
    guard=values.get(rule.guard)
    if rule.parameter=="front_camber":
        guard=rear_yaw
    if rule.parameter=="front_toe":
        guard=values["front_contact"]
    primary=values.get(rule.metric)
    return (primary,guard) if finite(primary) and finite(guard) else None


def _fine_phase_pair(a,s,phase):
    """Verify an actual short segment inside the measured coarse phase."""
    if phase=="approach_braking":
        return min(a.brake,s.brake)>=.15 and s.speed_kph<a.speed_kph
    if phase=="turn_entry":
        return _turn(s) and (s.brake>=.15 or s.speed_kph<a.speed_kph)
    if phase=="cornering":
        return (_turn(a) and _turn(s) and a.steer*s.steer>0 and a.lateral_g*s.lateral_g>0
                and max(a.brake,s.brake)<.15
                and not (s.speed_kph>a.speed_kph+2 and s.throttle>=.6 and abs(s.steer)<abs(a.steer)))
    if phase in ("turn_exit","exit_acceleration"):
        return (min(a.throttle,s.throttle)>=.6 and max(a.brake,s.brake)<.15
                and s.speed_kph>=a.speed_kph and (_turn(a) or _turn(s) or phase=="exit_acceleration")
                and (not _turn(a) or not _turn(s) or a.steer*s.steer>0))
    return False


def fine_points(lap):
    """Unique source-bound subsegment anchors, not interpolation."""
    result={}
    if len(lap.fine_samples)>3000:
        return result
    last=-1
    for s in lap.fine_samples:
        if not _valid(s,lap):
            continue
        i=int(s.distance_m//FINE_BIN_METRES)
        if i<=last:
            return {}
        last=i
        result[i]=s
    return result


def region_observation(lap,parameter,index,*,phases=None,points=None,cache=None,fine_index=None):
    """Local measurement with actual phase and provenance.

    Finer measurements are separately identified; they never silently
    replace a failed coarse comparison or weaken existing strict A/B.
    """
    rule=RULES.get(parameter)
    if rule is None or type(index) is not int:
        return None
    # Strict regional setup comparison; traffic in other regions does not
    # invalidate this local measurement.
    if event_state(lap.traffic_bins,index,radius=2 if fine_index is not None else 1)!=CLEAR:
        return None
    phases=_phase_points(lap) if phases is None else phases
    phase=phases.get(index)
    if phase not in rule.phase:
        return None
    if fine_index is None:
        points={s.bin_index:s for s in lap.samples} if points is None else points
        key=index
    else:
        if type(fine_index) is not int or fine_index<1 or fine_index*FINE_BIN_METRES//BIN_METRES!=index:
            return None
        points=fine_points(lap) if points is None else points
        key=fine_index
    a,s=points.get(key-1),points.get(key)
    if not _valid(a,lap) or not _valid(s,lap) or min(a.speed_kph,s.speed_kph)<50:
        return None
    if fine_index is None:
        if not _adjacent(a,s):
            return None
    elif (int(a.distance_m//FINE_BIN_METRES)!=key-1 or int(s.distance_m//FINE_BIN_METRES)!=key
            or s.bin_index!=index or not 0<s.distance_m-a.distance_m<=2*FINE_BIN_METRES
            or not 0<s.game_seconds-a.game_seconds<=2. or a.sequence>=s.sequence
            or phases.get(a.bin_index)!=phase or not _fine_phase_pair(a,s,phase)):
        return None
    x,xr=data_for(a,lap) if cache is None else cache[key-1]
    y,yr=data_for(s,lap) if cache is None else cache[key]
    if not _compatible(x,y):
        return None
    xy=_vals(x,("world_x","world_z"))
    xy2=_vals(y,("world_x","world_z"))
    if xy is None or xy2 is None or not 1<=math.dist(xy,xy2)<=(25 if fine_index is not None else 110):
        return None
    # Actual tyre conditions and measured wheel geometry are required for
    # geometry/pressure hypotheses; unknown data is not a positive test.
    if "camber" in parameter:
        axle=parameter.split("_")[0]
        if any(_sensor_axle(y,name,axle) is None for name in ("wheel_camber","wheel_camber_gain","wheel_vert_force",
                                                    "tyre_pressure","tyre_surface_temp","tyre_wear")):
            return None
    if "toe" in parameter and any(_sensor_axle(y,n,parameter.split("_")[0]) is None
            for n in ("tyre_pressure","tyre_surface_temp","tyre_wear")):
        return None
    metric=_metric(rule,a,s,x,y)
    if metric is None:
        return None
    primary,guard=metric
    refs=tuple(sorted(set((a.sequence,s.sequence,*xr.values(),*yr.values()))))
    mode=(_mode(y),y["gear"],y["traction_control"],y["abs_enabled"],y["actual_compound"],
          y["ers_deploy_mode"],y["live_brake_bias"])
    # Include exact path anchors and entry input. Bias itself may change in
    # a bias A/B; signature omits only that explicitly changed knob.
    if parameter=="front_brake_bias":
        mode=mode[:-1]
    signature=(a.distance_m,s.distance_m,a.speed_kph,s.speed_kph,a.steer,s.steer,
               a.throttle,s.throttle,a.brake,s.brake,*xy,*xy2,mode)
    sector=y.get("sector")
    sector=int(sector)+1 if sector in (0,1,2) else None
    metrics=[(rule.metric,primary),(rule.guard if parameter!="front_camber" else "rear_yaw",guard),
             ("speed_kph",s.speed_kph),("steer_before",a.steer),("steer_after",s.steer),
             ("lateral_g_before",a.lateral_g),("lateral_g_after",s.lateral_g)]
    for name in ("front_wheels_angle","angular_vy","chassis_yaw"):
        if name in x and name in y: metrics.extend(((name+"_before",x[name]),(name+"_after",y[name])))
    if parameter.endswith("_pressure") and parameter!="brake_pressure":
        w=dict(zip(("rear_left","rear_right","front_left","front_right"),WHEELS))[parameter.removesuffix("_pressure")]
        for name in ("tyre_pressure","tyre_surface_temp","tyre_inner_temp","tyre_wear"):
            if name+"_"+w in y: metrics.append((name+"_"+w,y[name+"_"+w]))
    if "suspension" in parameter or "ride_height" in parameter:
        axle=parameter.split("_")[0]
        for name,value in (("relative_travel_change",_relative_change(_sensor_axle(x,"suspension_position",axle),_sensor_axle(y,"suspension_position",axle))),
             ("relative_load_loss",_relative_loss(_sensor_axle(x,"wheel_vert_force",axle),_sensor_axle(y,"wheel_vert_force",axle))),
             ("edge_height_before_wire",x.get(axle+"_aero_height")),("edge_height_after_wire",y.get(axle+"_aero_height"))):
            if finite(value): metrics.append((name,value))
    return RegionObservation(parameter,lap.lap,index,s.distance_m,phase,sector,
        tuple(metrics),refs,signature,primary,guard,fine_index)


def comparable_inputs(a,b,*,setup_trial=False):
    if (a.phase!=b.phase or a.bin_index!=b.bin_index or a.signature[-1]!=b.signature[-1]
            or a.fine_index!=b.fine_index):
        return False
    # Fixed distance and line, matched approach and control input. Steer at
    # the end is a response metric for some controls, not a matching feature.
    x,y=a.signature,b.signature
    limits=((4,4) if a.fine_index is not None else (15,15))+(10,15,.15,.25,.15,.15,.15,.15,5,5,5,5)
    return all(abs(u-v)<=lim for u,v,lim in zip(x[:-1],y[:-1],limits))


def _direct(lap,a,s,x,y,phase):
    """Candidate direction from independent *observed* signals, provisional
    broad evidence thresholds. Geometry/tyres require a measured A/B, not
    direction from absolute wire speed/temperature.
    """
    if not _compatible(x,y) or not _smooth(y):
        return ()
    if min(a.speed_kph,s.speed_kph)<50:
        return ()
    result=[]
    # Similar curvature/radius at adjacent measured points: independent
    # yaw-response corroboration, not just steer and lateral acceleration.
    xa,ya=_vals(x,("front_wheels_angle","angular_vy","chassis_yaw")), _vals(y,("front_wheels_angle","angular_vy","chassis_yaw"))
    if xa and ya and abs(xa[1])>.04 and abs(ya[1])>.04 and xa[1]*ya[1]>0:
        stable=(abs(s.speed_kph-a.speed_kph)<=10 and abs(s.throttle-a.throttle)<=.15 and
                abs(s.brake-a.brake)<=.15 and s.steer*a.steer>0 and s.lateral_g*a.lateral_g>0)
        deficit=(stable and abs(s.steer)-abs(a.steer)>=.10 and abs(ya[0])-abs(xa[0])>=.015
                 and abs(ya[1])<=abs(xa[1])*1.10 and abs(s.lateral_g)-abs(a.lateral_g)<=.05
                 and max(abs(xa[2]),abs(ya[2]))<.10)
        rear=(s.steer*a.steer<0 and min(abs(s.steer),abs(a.steer))>=.12
              and s.lateral_g*a.lateral_g>0 and min(abs(s.lateral_g),abs(a.lateral_g))>=.65
              and abs(ya[2])>=.08 and abs(ya[2])>=abs(xa[2])+.03
              and abs(s.throttle-a.throttle)<=.15 and max(a.brake,s.brake)<.15
              and abs(s.speed_kph-a.speed_kph)<=15)
        fast=min(a.speed_kph,s.speed_kph)>=180 and _mode(y)==0
        slow=max(a.speed_kph,s.speed_kph)<=160
        coast=max(a.throttle,s.throttle)<=.10 and max(a.brake,s.brake)<=.15
        if phase=="cornering" and deficit:
            if fast:result.append(("front_wing","increase","steering_response_and_yaw"))
            elif slow and coast:result.append(("off_throttle_diff","decrease","coast_response_and_yaw"))
            elif slow:result.append(("front_anti_roll_bar","decrease","steering_response_and_yaw"))
        if phase in ("turn_entry","cornering") and rear:
            if fast and phase=="cornering":result.append(("rear_wing","increase","correction_and_chassis_yaw"))
            elif slow and coast:result.append(("off_throttle_diff","increase","coast_correction_and_yaw"))
            elif slow and phase=="cornering":result.append(("rear_anti_roll_bar","decrease","correction_and_chassis_yaw"))
    # A relative change in stroke + unloading on the same axle, with
    # distinct sources (Motion Ex and Motion). Never call it bottoming.
    for axle in ("front","rear"):
        travel=_relative_change(_sensor_axle(x,"suspension_position",axle),_sensor_axle(y,"suspension_position",axle))
        load=_relative_loss(_sensor_axle(x,"wheel_vert_force",axle),_sensor_axle(y,"wheel_vert_force",axle))
        acceleration=_sensor_axle(y,"suspension_acceleration",axle)
        prev_acc=_sensor_axle(x,"suspension_acceleration",axle)
        spike=(acceleration is not None and prev_acc is not None and max(map(abs,prev_acc))>1e-6 and
               max(map(abs,acceleration))>=3*max(map(abs,prev_acc)))
        vg=(finite(a.vertical_g) and finite(s.vertical_g) and abs(s.vertical_g-a.vertical_g)>=.8)
        old,new=x.get(axle+"_aero_height"),y.get(axle+"_aero_height")
        height=(finite(old) and finite(new) and old>1e-6 and 0<=new<=.20*old)
        if phase in RULES[axle+"_suspension"].phase and travel is not None and travel>=.25 and load is not None and load>=.40 and spike and vg:
            if height and phase in RULES[axle+"_ride_height"].phase:
                result.append((axle+"_ride_height","increase","edge_height_travel_and_load"))
            else:
                result.append((axle+"_suspension","decrease","travel_acceleration_and_load"))
    return tuple(result)


def engineering_trials(laps):
    """Collect repeated direct trials on complete local evidence. No synthetic
    calibration record is loaded into production. Conservative thresholds are
    initial qualification heuristics; controlled A/B is required for effect.
    """
    groups={}
    if len(laps)<MIN_LAPS:
        return ()
    from setup_ab_experiment import _trial
    if not _trial(laps,source=laps[0].source,local_traffic=True):
        return ()
    for lap in laps:
        if lap.conditions is None:
            continue
        phases=_phase_points(lap)
        points={s.bin_index:s for s in lap.samples}
        cache={i:data_for(s,lap) for i,s in points.items()}
        for index,phase in phases.items():
            a,s=points.get(index-1),points.get(index)
            if not _valid(a,lap) or not _valid(s,lap) or not _adjacent(a,s):
                continue
            x,xr=cache[index-1];y,yr=cache[index]
            for parameter,direction,code in _direct(lap,a,s,x,y,phase):
                obs=region_observation(lap,parameter,index,phases=phases,points=points,cache=cache)
                if obs is not None:
                    groups.setdefault((parameter,direction,code,index),[]).append(obs)
        # Independent high-rate brake rotation events + ABS/straight and
        # same axle/phase evidence. A positive opportunity must be retained.
        episodes=tuple(e for e in lap.rotation_episodes if e.code=="brake_axle_drop"
            and e.wheel in WHEELS and finite(e.distance_m) and 0<=e.distance_m<30000
            and finite(e.extreme_ratio) and 0<=e.extreme_ratio<.5
            and finite(e.duration_s) and .08-1e-9<=e.duration_s<=2 and e.samples>=3
            and lap.start_sequence<=e.start_sequence<=e.end_sequence<lap.end_sequence
            and len(e.source_sequences)>=3 and all(type(n) is int and 1<=n<lap.end_sequence for n in e.source_sequences))
        for index in sorted({int(e.distance_m//50) for e in episodes}):
            a,s=points.get(index-1),points.get(index)
            if not _valid(a,lap) or not _valid(s,lap):
                continue
            x,xr=cache[index-1];y,yr=cache[index]
            if not _compatible(x,y) or y.get("abs_enabled")!=0 or max(abs(a.steer),abs(s.steer))>.12:
                continue
            hit={e.wheel for e in episodes if int(e.distance_m//50)==index}
            if hit==set(WHEELS):
                parameter,direction,code="brake_pressure","decrease","both_axles_brake_rotation"
            elif hit==set(WHEELS[2:]):
                parameter,direction,code="front_brake_bias","decrease","front_axle_brake_rotation"
            elif hit==set(WHEELS[:2]):
                parameter,direction,code="front_brake_bias","increase","rear_axle_brake_rotation"
            else:
                continue
            obs=region_observation(lap,parameter,index,phases=phases,points=points,cache=cache)
            if obs is not None:
                from dataclasses import replace
                measured_events=tuple(e for e in episodes if int(e.distance_m//50)==index)
                high_rate=tuple((f"brake_rotation_{e.wheel}",e.extreme_ratio) for e in measured_events)
                obs=replace(obs,metrics=obs.metrics[:2]+high_rate+obs.metrics[2:],
                    sequences=tuple(sorted(set(obs.sequences+tuple(
                    n for e in measured_events for n in e.source_sequences)))))
                groups.setdefault((parameter,direction,code,index),[]).append(obs)
    result=[]
    for (parameter,direction,code,i),rows in groups.items():
        if (len(rows)<MIN_LAPS or len(set(r.lap for r in rows))!=len(rows)
                or not all(comparable_inputs(rows[0],r) for r in rows[1:])):
            continue
        rule=RULES[parameter]
        # Multiple contradictory directions for a parameter/region are not
        # an actionable hypothesis.
        if any(p==parameter and j==i and d!=direction and len(rr)>=MIN_LAPS
               for (p,d,_,j),rr in groups.items()):
            continue
        wording={
            "steering_response_and_yaw":"Растёт запрос рулём, но реакция по вращению и боковой нагрузке не растёт.",
            "coast_response_and_yaw":"На накате растёт запрос рулём без сопоставимой реакции машины.",
            "correction_and_chassis_yaw":"Повторяется коррекция с ростом угла кузова к направлению движения.",
            "coast_correction_and_yaw":"На входе без газа повторяется коррекция с ростом угла кузова.",
            "travel_acceleration_and_load":"В одной зоне повторяются скачок хода и ускорения подвески с падением относительной нагрузки колеса.",
            "edge_height_travel_and_load":"Повторяется уменьшение высоты края планки вместе с изменением хода и нагрузки оси.",
            "both_axles_brake_rotation":"При торможении без ABS повторно падает нормированное вращение колёс обеих осей.",
            "front_axle_brake_rotation":"При торможении без ABS повторно падает нормированное вращение передних колёс.",
            "rear_axle_brake_rotation":"При торможении без ABS повторно падает нормированное вращение задних колёс.",
        }[code]
        result.append(EngineeringTrial(parameter,direction,code,(i*50,(i+1)*50),rows[0].phase,
            rows[0].sector if all(r.sector==rows[0].sector for r in rows) else None,
            tuple(rows),rule.alternatives,wording,CONTROLS[parameter].tradeoff))
    return tuple(sorted(result,key=lambda t:(-len(t.observations),t.region_m,t.parameter))[:8])


def _braking_guard(a,b):
    """Independent, matched braking opportunities for front camber. Select
    the baseline straight brake region before observing the variant."""
    aa=[{p.bin_index:p for p in l.samples} for l in a]
    bb=[{p.bin_index:p for p in l.samples} for l in b]
    for i in sorted(set.intersection(*(set(m) for m in aa))):
        def read(lap,m):
            x,y=m.get(i-1),m.get(i)
            if not _valid(x,lap) or not _valid(y,lap) or not _adjacent(x,y):
                return None
            if max(abs(x.steer),abs(y.steer))>.12 or event_state(lap.traffic_bins,i,radius=1)!=CLEAR:
                return None
            d,dr=data_for(x,lap);e,er=data_for(y,lap)
            if not _compatible(d,e):
                return None
            metric=_braking_distance(x,y)
            if metric is None:
                return None
            return metric,(x.speed_kph,x.brake,y.brake,x.distance_m,y.distance_m),tuple(sorted(set((*dr.values(),*er.values()))))
        baseline=[read(l,m) for l,m in zip(a,aa)]
        if any(v is None for v in baseline):
            continue
        variant=[read(l,m) for l,m in zip(b,bb)]
        if any(v is None for v in variant):
            return None
        if not all(all(abs(u-v)<=lim for u,v,lim in zip(x[1],y[1],(10,.15,.15,15,15))) for x,y in zip(baseline,variant)):
            return None
        x=[v[0] for v in baseline];y=[v[0] for v in variant]
        return median(x),median(y),max(max(x)-min(x),max(y)-min(y),abs(median(x))*.05,1e-6)
    return None


def compare_parameter(baseline,variant,parameter,region=(),*,regional_controls=False,fine_index=None):
    """One-factor A/B on parameter-relevant, measured metric and guard.
    Select the baseline opportunity before inspecting variant outcome.
    Lower score is favourable; require effect larger than observed spreads.
    """
    if parameter not in RULES or len(baseline)!=3 or len(variant)!=3:
        return None
    from setup_ab_experiment import _trial
    a0,b0=baseline[0],variant[0]
    if (a0.source!=b0.source or not _trial(baseline,source=a0.source,local_traffic=True,regional_controls=regional_controls)
            or not _trial(variant,source=b0.source,local_traffic=True,regional_controls=regional_controls)
            or (a0.profile_id,a0.recording_id,a0.session_uid,a0.player_index,a0.context,a0.weather,a0.compound,
                a0.conditions.team_id,a0.conditions.environment[2:],a0.conditions.auxiliary_setup)!=
               (b0.profile_id,b0.recording_id,b0.session_uid,b0.player_index,b0.context,b0.weather,b0.compound,
                b0.conditions.team_id,b0.conditions.environment[2:],b0.conditions.auxiliary_setup)
            or baseline[-1].end_sequence>=variant[0].start_sequence
            or [k for k,x,y in zip(FIELDS,a0.conditions.setup_values,b0.conditions.setup_values) if x!=y]!=[parameter]):
        return None
    for l,r in zip(baseline,variant):
        if (abs(l.fuel_start_kg-r.fuel_start_kg)>6 or abs(l.tyre_age_start-r.tyre_age_start)>6
                or any(abs(x-y)>5 for x,y in zip(l.conditions.wear_start,r.conditions.wear_start))
                or any(max(l.conditions.temperature_range[i+1],r.conditions.temperature_range[i+1])-
                    min(l.conditions.temperature_range[i],r.conditions.temperature_range[i])>3 for i in (0,2))):
            return None
    if fine_index is not None and (type(fine_index) is not int or fine_index<1 or not regional_controls
            or not region or region!=(fine_index*FINE_BIN_METRES//BIN_METRES*BIN_METRES,
                                      (fine_index*FINE_BIN_METRES//BIN_METRES+1)*BIN_METRES)):
        return None
    rule=RULES[parameter]
    base_maps=[_phase_points(lap) for lap in baseline]
    var_maps=[_phase_points(lap) for lap in variant]
    bpoints=[fine_points(l) if fine_index is not None else {s.bin_index:s for s in l.samples} for l in baseline]
    vpoints=[fine_points(l) if fine_index is not None else {s.bin_index:s for s in l.samples} for l in variant]
    indices=sorted(set.intersection(*(set(m) for m in base_maps)))
    if region:
        indices=[i for i in indices if region[0]<=i*50<region[1]]
    for i in indices:
        aa=tuple(region_observation(l,parameter,i,phases=m,points=p,fine_index=fine_index)
                 for l,m,p in zip(baseline,base_maps,bpoints))
        if any(o is None for o in aa) or not all(comparable_inputs(aa[0],o) for o in aa[1:]):
            continue
        # Do not try subsequent regions merely because the variant failed
        # or produced an unfavourable result in the preselected opportunity.
        bb=tuple(region_observation(l,parameter,i,phases=m,points=p,fine_index=fine_index)
                 for l,m,p in zip(variant,var_maps,vpoints))
        if any(o is None for o in bb) or not all(comparable_inputs(a,b) for a,b in zip(aa,bb)):
            return None
        if fine_index is not None and not all(
                comparable_inputs(x,y) for rows in (aa,bb) for j,x in enumerate(rows) for y in rows[j+1:]):
            return None
        a,b=[r.primary for r in aa],[r.primary for r in bb]
        ga,gb=[r.guard for r in aa],[r.guard for r in bb]
        ap,bp=median(a),median(b);ag,bg=median(ga),median(gb)
        noise=max(max(a)-min(a),max(b)-min(b),abs(ap)*.05,1e-6)
        gnoise=max(max(ga)-min(ga),max(gb)-min(gb),abs(ag)*.05,1e-6)
        if parameter=="front_camber":
            extra=_braking_guard(baseline,variant)
            if extra is None:
                return None
            ag,bg,gnoise=extra
        delta,gd=bp-ap,bg-ag
        status=("mixed" if delta < -noise and gd>gnoise else
                "better" if delta < -noise else "worse" if delta>noise else
                "guard_worse" if gd>gnoise else "inconclusive")
        old=baseline[0].conditions.setup_values[FIELDS.index(parameter)]
        new=variant[0].conditions.setup_values[FIELDS.index(parameter)]
        # Observed change, not a guessed universal direction. Undoing a
        # detrimental trial is meaningful for every one of the 20 controls.
        followup=("decrease" if new>old else "increase") if status=="worse" and gd>=-gnoise else None
        return ParameterEffect(parameter,(i*50,(i+1)*50),rule.metric,
            rule.guard,ap,bp,ag,bg,status,
            tuple((l.lap,l.start_sequence,l.end_sequence) for l in (*baseline,*variant)),
            followup,aa,bb)
    return None


# Practice Block A — experimental questions, independent of edit/A-B authority.
PRACTICE_WHEELS=("rear_left","rear_right","front_left","front_right")
PRACTICE_MIN_WEAR_DELTA=.30  # pp/lap median screening threshold, not a target or physical defect
PRACTICE_MIN_WEAR_REPEAT=.10  # all laps agree above a small screening floor

def repeated_wear_difference(rates,i,j):
    # Distinguish a persistent imbalance from a single outlier without
    # requiring every lap to exceed the median screening threshold.
    # Values are QA heuristics, not sensor accuracy or a target wear rate.
    diffs=tuple(r[i]-r[j] for r in rates)
    if len(diffs)!=3 or min(diffs)<PRACTICE_MIN_WEAR_REPEAT:
        return None
    value=median(diffs)
    return value if value>=PRACTICE_MIN_WEAR_DELTA else None
PRACTICE_MAX_FUEL_SPREAD=6.
PRACTICE_MAX_TEMPERATURE_SPREAD=3.

# Observable signals, not a lookup from symptom to a presumed solution.
# Each requires the parameter's actual phase and primary/guard measurements.
PRACTICE_SIGNALS={
    "front_wing":("steering_response",),
    "rear_wing":("loaded_steering_reversal",),
    "on_throttle_diff":("rear_rotation_excess_", "exit_throttle_lift"),
    "off_throttle_diff":("steering_response","loaded_steering_reversal"),
    "front_camber":("steering_response",),
    "rear_camber":("loaded_steering_reversal","rear_rotation_excess_"),
    "front_toe":("steering_response",),
    "rear_toe":("loaded_steering_reversal",),
    "front_suspension":("vertical_load_change",),
    "rear_suspension":("vertical_load_change",),
    "front_anti_roll_bar":("steering_response",),
    "rear_anti_roll_bar":("loaded_steering_reversal",),
    "front_ride_height":("vertical_load_change",),
    "rear_ride_height":("vertical_load_change",),
    "brake_pressure":("brake_reapplication","wheel_rotation_drop_"),
    "front_brake_bias":("brake_reapplication","wheel_rotation_drop_"),
    **{w+"_pressure":("tyre_surface_"+w,) for w in PRACTICE_WHEELS},
}
assert set(PRACTICE_SIGNALS)==set(RULES)==set(CONTROLS)


@dataclass(frozen=True)
class PracticeHypothesis:
    parameter: str
    question: str
    signal: str
    rationale: str
    status: str  # needs_controlled_baseline / experimental / directional
    direction: str | None  # only from existing independent directional evidence
    region_m: tuple
    phase: str | None
    sector: int | None
    primary_metric: str
    guard_metric: str
    baseline: tuple  # actual observations, not implied targets
    source_ranges: tuple
    alternatives: tuple
    tradeoff: str
    observations: tuple = ()
    resource_sequences: tuple = ()  # per lap: boundary status/damage packet references
    symptom_laps: tuple = ()  # independent observed threshold crossings, not all measured baseline passes
    fine_support: tuple = ()  # contiguous measured subsegments for a planned sensitivity test
    # Deliberately no target setting, confidence in causality or edit permission.


def _practice_number(x, low, high):
    return type(x) in (int,float) and math.isfinite(x) and low<=x<=high


def _practice_resource_complete(lap):
    r=lap.resources
    if not r or r.changes or not _practice_number(r.fuel_used_kg,0,20) or r.wear_delta_pp is None:
        return False
    coverage={key:(fraction,gap) for key,fraction,gap in r.coverage}
    if not all(key in coverage and _practice_number(coverage[key][0],RESOURCE_MIN_COVERAGE,1)
               and _practice_number(coverage[key][1],0,RESOURCE_MAX_GAP_SECONDS)
               for key in ("fuel","tyres","wheels","damage")):
        return False
    a,b=r.start,r.end
    for start,end in ((a.status_sequence,b.status_sequence),(a.damage_sequence,b.damage_sequence)):
        if not (type(start) is int and type(end) is int and 1<=start<end<=lap.end_sequence):
            return False
    if (a.compound!=lap.compound or b.compound!=lap.compound or
            not _practice_number(a.age,0,255) or not _practice_number(b.age,0,255) or not 0<=b.age-a.age<=1
            or not all(_practice_number(v,0,200) for v in (a.fuel,b.fuel))
            or abs(a.fuel-b.fuel-r.fuel_used_kg)>.001
            or a.damage_max!=0 or b.damage_max!=0):
        return False
    return (len(r.wear_delta_pp)==4 and a.wear_wheels is not None and b.wear_wheels is not None
            and len(a.wear_wheels)==len(b.wear_wheels)==4
            and all(_practice_number(x,0,100) and _practice_number(y,0,100) and _practice_number(d,0,100)
                    and abs(y-x-d)<.001 for x,y,d in zip(a.wear_wheels,b.wear_wheels,r.wear_delta_pp)))


def diagnostic_baseline(laps,*,regional=False):
    """Three consecutive measured laps on the same tyres/set of controls.

    Accept measured natural wear even when it exceeds the tight A/B
    start-wear spread. Do not call matched_run or use this as A/B authority.
    """
    from setup_ab_experiment import _trial
    laps=tuple(laps)
    if len(laps)!=3 or len({l.profile_id for l in laps})!=1:
        return ()
    if laps[0].source not in ("LIVE_RAW","REPLAY") or not _trial(
            laps,source=laps[0].source,local_traffic=True,regional_controls=regional):
        return ()
    if not all(_practice_resource_complete(l) for l in laps):
        return ()
    if max(l.fuel_start_kg for l in laps)-min(l.fuel_start_kg for l in laps)>PRACTICE_MAX_FUEL_SPREAD:
        return ()
    for i in (0,1):
        vals=[v for l in laps for v in l.conditions.temperature_range[2*i:2*i+2]]
        if max(vals)-min(vals)>PRACTICE_MAX_TEMPERATURE_SPREAD:
            return ()
    for a,b in zip(laps,laps[1:]):
        x,y=a.resources.end,b.resources.start
        if (abs(x.fuel-y.fuel)>.15 or not 0<=y.age-x.age<=1 or
                any(abs(v-w)>.15 for v,w in zip(x.wear_wheels,y.wear_wheels))):
            return ()
    return laps


def _practice_scope(parameter, symptom, row):
    """Avoid using unrelated speed/phase/axle evidence as a setup question."""
    speed=symptom.speed_kph
    if parameter.endswith("_wing") and speed<180:
        return False
    if parameter.endswith("_anti_roll_bar") and speed>160:
        return False
    if parameter=="off_throttle_diff" and max(row.signature[6:8])>.10:
        return False
    if "suspension" in parameter or "ride_height" in parameter:
        m=dict(row.metrics)
        if m.get("relative_load_loss",0)<.20 or m.get("relative_travel_change",0)<.15:
            return False
        if "ride_height" in parameter and row.primary<.30:
            return False
    return True


def _practice_regional(laps):
    """Two independent recurrences + a third comparable measured opportunity.

    A symptom need not fire its threshold on every pass to justify a reversible
    sensitivity test. All three local primary/guard samples and controls must
    still be measured, comparable and strictly clear; this is not a causal or
    directional finding. A single symptom, or a missing third row, is not enough.
    """
    groups={}
    prepared={}
    for lap in laps:
        phases=_phase_points(lap)
        points={s.bin_index:s for s in lap.samples}
        cache={i:data_for(s,lap) for i,s in points.items()}
        prepared[lap.lap]=(phases,points,cache)
        for s in observe_lap(lap):
            if s.traffic_state!=CLEAR:
                continue
            for parameter,codes in PRACTICE_SIGNALS.items():
                if not any(s.code==c or (c.endswith("_") and s.code.startswith(c)) for c in codes):
                    continue
                row=region_observation(lap,parameter,s.bin_index,phases=phases,points=points,cache=cache)
                if row is not None and _practice_scope(parameter,s,row):
                    groups.setdefault((parameter,s.code,s.bin_index),{})[lap.lap]=(row,s)
    for (parameter,code,index),by_lap in groups.items():
        if len(by_lap)<2:
            continue
        rows=[]
        for lap in laps:
            if lap.lap in by_lap:
                row=by_lap[lap.lap][0]
            else:
                phases,points,cache=prepared[lap.lap]
                # A non-triggered pass must still include verified local
                # traffic and both primary/guard values, not a missing sample.
                if event_state(lap.traffic_bins,index,radius=2)!=CLEAR:
                    break
                row=region_observation(lap,parameter,index,phases=phases,points=points,cache=cache)
            if row is None:
                break
            rows.append(row)
        if len(rows)!=3 or not all(comparable_inputs(a,b) for i,a in enumerate(rows) for b in rows[i+1:]):
            continue
        symptoms=tuple(s for _,s in by_lap.values())
        count=len(symptoms)
        meaning=_explain(code,symptoms)[1]
        if count==2:
            meaning+=" Признак измерен на двух из трёх сопоставимых проходов."
        yield parameter,code,index,tuple(rows),meaning,tuple(l.lap for l in laps if l.lap in by_lap)


def _practice_question(parameter, status, rationale, laps, *, signal, rows=(), region=(), direction=None, wear=(), symptom_laps=(),fine_support=()):
    r=RULES[parameter]
    guard="rear_yaw" if parameter=="front_camber" else r.guard
    primary="wear_delta_pp_per_lap" if wear else r.metric
    if wear:
        guard="lap_pace_and_other_wheel_wear"
    baseline=tuple(wear) if wear else tuple((o.lap,o.primary,o.guard) for o in rows)
    return PracticeHypothesis(parameter,
        "Проверить чувствительность: "+CONTROLS[parameter].title,signal,
        rationale,status,direction,region,rows[0].phase if rows else None,
        rows[0].sector if rows and all(o.sector==rows[0].sector for o in rows) else None,
        primary,guard,baseline,tuple((l.lap,l.start_sequence,l.end_sequence) for l in laps),
        r.alternatives,CONTROLS[parameter].tradeoff,tuple(rows),
        tuple((l.lap,l.resources.start.status_sequence,l.resources.start.damage_sequence,
               l.resources.end.status_sequence,l.resources.end.damage_sequence) for l in laps) if wear else (),
        symptom_laps,fine_support)


# A controlled practice session is also for deliberate sensitivity tests,
# not only finding defects. Limit these to the balance programme and a
# reproducible, preselected measured phase. No universal ideal value.
PLANNED_BALANCE={
    "front_wing": "рулевой отклик в скоростном повороте",
    "rear_wing": "стабильность в скоростном повороте",
    "front_anti_roll_bar": "рулевой отклик в медленном повороте",
    "rear_anti_roll_bar": "стабильность в медленном повороте",
    "on_throttle_diff": "тягу и стабильность на разгоне",
    "off_throttle_diff": "рулевой отклик на накате",
    "brake_pressure": "замедление на торможении",
    "front_brake_bias": "баланс вращения колёс на торможении",
}


def _planned_scope(parameter,r):
    a,s=r.signature[2:4]
    t=r.signature[6:8];b=r.signature[8:10]
    if parameter.endswith("_wing"):
        return min(a,s)>=180 and r.signature[-1][0]==0
    if parameter.endswith("_anti_roll_bar"):
        return max(a,s)<=160
    if parameter=="on_throttle_diff":
        return min(t)>=.6 and max(b)<.15
    if parameter=="off_throttle_diff":
        return max(t)<=.10 and max(b)<=.15
    return min(b)>=.30 and max(t)<=.10


def _planned_balance(laps,exclude=()):
    """Bounded, independently measured non-directional sensitivity options.

    At least two contiguous 10 m subsegments in the same measured phase
    and corner window on each of three passes; same gear, modes, trajectory,
    pedals and fresh primary/guard metrics. Select the first anchor of the
    longest supported region BEFORE any variant is available.
    Ordinary race traffic or a shift outside that subsegment cannot create
    a false positive; local strict traffic and existing A/B gates remain.
    """
    if laps[0].context[9] not in (1,4) or not all(l.fine_samples for l in laps):
        return
    prepared=[]
    for lap in laps:
        points=fine_points(lap)
        phases=_phase_points(lap)
        windows={p.bin_index:w.first_bin for w in classify_lap_phases(lap).windows for p in w.points}
        prepared.append((points,phases,windows))
    common=set.intersection(*(set(p) for p,_,_ in prepared))
    indices=sorted(common)
    # An exact adjacent source pair is required. Sparse 50 m recordings
    # therefore cannot accidentally be used as fine evidence.
    indices=[i for i in indices if i-1 in common and all(
        event_state(l.traffic_bins,i*FINE_BIN_METRES//BIN_METRES,radius=2)==CLEAR
        for l in laps)]
    if len(indices)<2 or not any(b==a+1 for a,b in zip(indices,indices[1:])):
        return
    keys=set(indices)|{i-1 for i in indices}
    prepared=[(p,ph,w,{i:data_for(p[i],l) for i in keys})
              for l,(p,ph,w) in zip(laps,prepared)]
    for parameter,objective in PLANNED_BALANCE.items():
        if parameter in exclude:
            continue
        rows={}
        runs=[]
        for i in indices:
            index=i*FINE_BIN_METRES//BIN_METRES
            group=tuple(region_observation(l,parameter,index,phases=ph,points=p,cache=c,fine_index=i)
               for l,(p,ph,_,c) in zip(laps,prepared))
            if (any(r is None or not _planned_scope(parameter,r) for r in group)
                    or not all(comparable_inputs(a,b) for j,a in enumerate(group) for b in group[j+1:])):
                continue
            labels=tuple((ph.get(index),win.get(index)) for _,ph,win,_ in prepared)
            if len({r.phase for r in group})!=1 or any(w is None for _,w in labels):
                continue
            rows[i]=group
            if runs and i==runs[-1][0][-1]+1 and labels==runs[-1][1]:
                runs[-1][0].append(i)
            else:
                runs.append(([i],labels))
        eligible=[run for run,_ in runs if len(run)>=2]
        if not eligible:
            continue
        support=tuple(min(eligible,key=lambda x:(-len(x),x[0]))[:12])
        anchor=support[0];index=anchor*FINE_BIN_METRES//BIN_METRES
        yield _practice_question(parameter,"experimental",
            f"Три сопоставимых прохода. Проверим {objective} одним обратимым шагом; проблема не установлена.",
            laps,signal="planned_balance_"+parameter,rows=rows[anchor],region=(index*50,(index+1)*50),
            fine_support=support)


def exploratory_wear_baseline(laps):
    """Measured resource trend, not proof of comparable lap pace or a defect.

    A reversible pressure sensitivity test can be attempted in normal
    practice traffic. Require actual spatial traffic measurements, not a
    synthetic exclusion flag or missing roster. A/B confirmation has its
    own considerably stricter conditions.
    """
    from setup_traffic import NEAR, CLEAR
    if not diagnostic_baseline(laps,regional=True):
        return False
    times=[l.lap_time_ms for l in laps]
    if max(times)-min(times)>.02*median(times):
        return False
    if not any("traffic_near" in l.exclusions for l in laps):
        return False
    for l in laps:
        bins=dict(l.traffic_bins)
        length=l.track_length_m or l.conditions.track_length_m
        expected=math.ceil(length/50)
        if (not l.game_completed or l.game_valid is not True or
                l.coverage<.95 or len(bins)<.95*expected or
                any(v not in (NEAR,CLEAR) for v in bins.values()) or
                ("traffic_near" in l.exclusions and NEAR not in bins.values())):
            return False
    return True


def practice_hypotheses(laps):
    """Independent question set for the practice controller (Block B).

    A repeated local symptom with matched inputs -> one-variable experimental
    question. A repeated wear-rate difference -> controlled baseline question
    (not localization at the straight where cumulative wear was read).
    Strong, independently qualified trials retain their direction; weaker
    questions deliberately have none until a bounded trial is planned.
    """
    laps=diagnostic_baseline(laps,regional=True)
    if not laps:
        return ()
    result={}
    # Preserve the old strict directional gate, including its wear spread.
    strict=matched_run(laps,local_traffic=True,live_observation=laps[0].source=="LIVE_RAW")
    if strict and diagnostic_baseline(laps):
        for t in engineering_trials(strict):
            result.setdefault(t.parameter,_practice_question(t.parameter,"directional",t.rationale,laps,
                signal=t.code,rows=t.observations,region=t.region_m,direction=t.direction))
    for p,code,index,rows,meaning,support in _practice_regional(laps):
        if p not in result:
            result[p]=_practice_question(p,"experimental",
                meaning+" Сравнить один параметр, остальное сохранить.",
                laps,signal=code,rows=rows,region=(index*50,(index+1)*50),symptom_laps=support)
    for question in _planned_balance(laps,exclude=result):
        result.setdefault(question.parameter,question)
    exploratory=exploratory_wear_baseline(laps)
    rates=tuple(l.resources.wear_delta_pp for l in laps)
    for i,w in enumerate(PRACTICE_WHEELS):
        j=i^1
        diff=repeated_wear_difference(rates,i,j)
        if diff is not None:
            # A clean stable series already constitutes a baseline for a
            # sensitivity test, not evidence that pressure/camber is wrong.
            times=[l.lap_time_ms for l in laps]
            controlled=all(l.eligible for l in laps) and max(times)-min(times)<=.02*median(times)
            rationale=(f"На трёх кругах износ этой стороны оси выше на {diff:.2f} п.п. за круг (медиана). "
                "Это может быть нормальной нагрузкой поворотов. "
                + ("Есть исходная серия для сравнения одного изменения."
                   if controlled else
                   "Темп стабилен, износ измерен; трафик не исключён. Допустим обратимый пробный шаг давления, без вывода об улучшении."
                   if exploratory else "Сначала нужна контрольная серия: тот же состав, стартовый возраст шин, топливо и стабильный темп."))
            evidence=tuple((l.lap,r[i],r[j]) for l,r in zip(laps,rates))
            # No instant 'change pressure' from accumulated wear or traffic.
            # These are candidate sensitivities with explicit alternative
            # explanations, not two simultaneous changes.
            for p in (w+"_pressure",w.split("_")[0]+"_camber"):
                admitted=controlled or (exploratory and p.endswith("_pressure"))
                explanation=(rationale if admitted or not exploratory else
                    f"На трёх кругах износ этой стороны оси выше на {diff:.2f} п.п. за круг. "
                    "Это может быть нормальной нагрузкой поворотов. Для проверки развала нужны сопоставимые замеры.")
                result.setdefault(p,_practice_question(p,"experimental" if admitted else "needs_controlled_baseline",
                    explanation,laps,signal="repeated_wear_rate_"+w,wear=evidence))
    order={"directional":0,"experimental":1,"needs_controlled_baseline":2}
    return tuple(sorted(result.values(),key=lambda h:(order[h.status],h.parameter)))
