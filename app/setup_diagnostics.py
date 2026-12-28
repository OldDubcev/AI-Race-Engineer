"""B1: descriptive symptoms plus repeated, non-causal engineering hypotheses.

50 m sampling does NOT resolve wheel lockup or rapid countersteer reliably.
Wheel slip wire values are not interpreted as percentages or physical units.
No recommendation, garage range, execution, radio or optimising an unsafe lap.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
import math
from statistics import median

from setup_corner_phases import classify_lap_phases, matched_run, _valid, _adjacent
from setup_knowledge import CONTROLS
from setup_run_evidence import LapEvidence, BIN_METRES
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
    return tuple(replace(e,traffic_state=event_state(bins,e.bin_index,
                     radius=0 if e.code.startswith("tyre_") else 2)) for e in out)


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
    # Bounded display payload: order by support and distance, not a fabricated
    # severity. Full observations remain available to audit.
    result.sort(key=lambda d:(not bool(d.corroboration),-len(d.evidence),d.first_bin,d.code))
    def family(d):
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

