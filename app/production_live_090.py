"""Optional G2 production LIVE composition, not a second application.

One v0.9 receiver fans validated UDP frames to in-memory dashboards AND to
v0.8.4 ProfileStore/replay.Archive via RecordingSink090. Host owns this
session and MUST stop it before switching profiles or closing Archive.
The isolated preview constructs LiveTelemetryService090 without this sink.
"""
import math
from dataclasses import replace
import time

from live_service_090 import LiveTelemetryService090
from verified_facts import from_live_snapshot
from weekend_engineering import from_live_weekend
from measured_race_status import measured_race_status
from recording_sink_090 import RecordingSink090
from replay import Archive
from live_setup_advisor import (LiveSetupWorker, practice_owner, independent_practice_advice,
                                PLAN_SECONDS, PLAN_LAPS, LiveSetupAdvice)
from local_engineer_ai import LocalDecisionWorker
from ai_component import ManagedBackend, runtime_enabled, default_cache, default_enabled
from setup_telemetry import configuration_id
from weekend_intelligence import selected_invitation, box_invitation
from setup_recommendation_gate import (menu_anchor, qualify_menu, qualified_rows,
                                       remember_menu, prepare_catalog, prepare_reference, trial_radio_payload,
                                       reference_target_possible, MenuScope, revalidate_practice_probe, probe_values_match, legacy_trial_ready)


def _managed_ai_worker():
    # Normal bootstrap explicitly enables the production-only component.
    # Offline smoke/preview and fake receivers never start downloads.
    if not runtime_enabled():
        return None
    cache=default_cache()
    return LocalDecisionWorker(backend=ManagedBackend(cache),enabled=default_enabled(cache))


def _manual_scope_for(scope,state,parameter):
    # A previous owner/stage's manual grid cannot block a known new build.
    # Within this owner, an explicit grid for this setting takes priority.
    return (scope if isinstance(scope,MenuScope) and scope.anchor[0]==state.owner
            and any(e.parameter==parameter for e in scope.catalog) else None)


def qualified_live_advice(state,snapshot,scope,profile,now,*,received_at=None):
    """Read-only, revalidated on every display and pre-play guard read.
    No numeric recommendation from stale, replay, simulated or AI-made evidence.
    """
    if state.ai_advice is not None and ":garage:" in state.ai_advice.code:
        state=replace(state,ai_advice=None)
    if (state.analysis_disposition in ("pending","inspect","insufficient")
            or state.advice is not None and state.advice.kind=="result"
            or state.effect is not None and state.effect.status=="collecting"):
        return state
    received_at=now if received_at is None else received_at
    # A valid analytical decision may choose a different qualified candidate.
    # An inspection or abstention never silently becomes a numeric edit.
    choices=(state.selected_trial,) if state.analysis_disposition=="directional_trial" else (
        *state.trial_options,state.advice,state.ai_advice)
    for a in choices:
        if (a is None or a.kind!="test" or ":garage:" in a.code or a.owner!=state.owner or a.setup_id!=state.setup_id
                or not 0<=now-a.created_at<=PLAN_SECONDS or state.lap is None
                or state.lap>a.lap+PLAN_LAPS+1):
            continue
        c=a.candidate
        if c is None or c.live_owner!=state.owner or not legacy_trial_ready(c,
                (getattr(snapshot,"data",{}) or {}).get("weekend",{}),garage=True):
            continue
        gate=dict(profile_id=profile,received_at=received_at,now=now,simulation=False,
                  source_verified=lambda candidate: a.candidate is candidate)
        manual=_manual_scope_for(scope,state,c.parameter)
        p=(prepare_catalog(c,snapshot,car_revision=manual.revision,scope=manual,**gate)
           if manual is not None else prepare_reference(c,snapshot,**gate))
        if p is None:
            continue
        payload=trial_radio_payload(p,location=a.location,preparation=True)
        if payload is None:
            continue
        # Keep the original factual report. The existing radio delivery guard
        # independently requests this status again immediately before playing.
        text,refs=payload
        numeric=replace(a,code=a.code+":garage:"+c.parameter+f":{p.after:g}",
                        text=text,evidence=refs+tuple(e for e in a.evidence if e=="local_ai_analysis" or e.startswith("lead:")))
        return replace(state,ai_advice=numeric)
    return state


def _garage_debrief(state,snapshot,profile,now,received_at):
    """Respond to a real garage arrival even when no setup edit is justified.
    The key is stable for the measured series; no repeated polling messages.
    No assumption about menu permission follows from a stationary car.
    """
    received_at=now if received_at is None else received_at
    if (practice_owner(snapshot,profile)!=state.owner or not 0<=now-received_at<=.5
            or not 0<=now-state.updated_at<=2 or not state.garage_laps):
        return state
    data=snapshot.data; ages=snapshot.data_ages
    if (data.get("speed")!=0 or data.get("driver_status")!=0
            or any(not 0<=ages.get(k,float("inf"))+now-received_at<=.5
                   for k in ("speed","driver_status","weekend"))):
        return state
    rows=state.garage_laps
    latest=rows[-1]
    best=min(r[1] for r in rows)/1000
    mins=int(best//60); secs=best-60*mins
    time_text=f"{mins} мин. {secs:.2f} сек." if mins else f"{secs:.2f} сек."
    text=f"По последним замерам лучший круг — {time_text} "
    selected=selected_invitation(state)
    if state.effect and state.effect.status=="collecting":
        text+="Продолжаем оценку изменённого сетапа. Не меняй другие параметры; нужны сопоставимые зачётные круги."
    elif selected is not None:
        from setup_knowledge import CONTROLS
        title=CONTROLS[selected.parameter].title.lower()
        text+=f"Проверяем настройку «{title}», но доступный шаг не подтверждён. Не меняй её вслепую."
    elif state.analysis_disposition=="pending":
        text+="Проверка гипотез ещё идёт. Пока оставь настройки без изменений."
    else:
        # A late garage visit must not launch an impossible control series.
        # The practice/Q briefing and measured history remain available.
        from statistics import median
        left=(data.get("weekend") or {}).get("time_left_s")
        if type(left) in (int,float) and left>0 and left<4*median(r[1] for r in rows)/1000+30:
            text+="До конца практики не хватает времени на новый выезд с тремя зачётными кругами. Оставь настройки."
        else:
            text+="Доказательств для изменения сетапа пока недостаточно. Оставь настройки. На следующем выезде проедь три зачётных круга в одном ритме; сравним темп и износ."
    refs=("live_stint_report","garage_debrief")+tuple(f"lap:{n}@{a}-{b}" for n,_,a,b in rows)
    # Do not replace a measured result that still needs to be delivered.
    if state.advice is not None and state.advice.kind=="result":
        return state
    advice=LiveSetupAdvice(state.owner,None,latest[0],state.updated_at,
        "observation",f"practice:garage:debrief:{latest[3]}",(),tuple(r[0] for r in rows),text,refs)
    return replace(state,ai_advice=advice)


def _practice_cycle_advice(state,snapshot,scope,profile,now,received_at):
    """One owned plan, one pending driver task. Every UI/playback read runs
    the real snapshot gate; nothing writes the game or asserts delivery."""
    p=state.practice_plan
    if p is None:
        return None
    if (practice_owner(snapshot,profile)!=p.owner or state.owner!=p.owner
            or not 0<=now-state.updated_at<=2 or not 0<=now-received_at<=.5):
        return replace(state,advice=None,ai_advice=None)
    data=snapshot.data
    ages=snapshot.data_ages
    if any(not 0<=ages.get(k,float("inf"))+now-received_at<=.5 for k in ("speed","driver_status","weekend")):
        return replace(state,advice=None,ai_advice=None)
    # Never use a cached task after a session/team/auxiliary/setup change.
    view=from_live_weekend(snapshot,profile_id=profile)
    try:
        observed_id=configuration_id(view.setup) if view and view.setup else None
    except (ValueError,TypeError,KeyError):
        observed_id=None
    if (view is None or view.setup is None or view.context.get("session_link")!=state.session_link
            or view.context.get("network_game")!=0 or view.context.get("parc_ferme_rules") not in (0,1)
            or any(not 0<=ages.get(k,float("inf"))+now-received_at<=1. for k in ("setup","setup_metadata"))
            or observed_id is None or observed_id!=state.setup_id
            or state.setup_aux!=(view.setup_metadata.get("engine_braking_percent"),view.setup_metadata.get("ballast"))):
        return replace(state,advice=None,ai_advice=None)
    h=p.hypothesis
    from statistics import median
    from setup_knowledge import CONTROLS
    wear_signal="Повторяется разница темпа износа шин."
    if h.primary_metric=="wear_delta_pp_per_lap" and h.baseline:
        wheel=h.signal.removeprefix("repeated_wear_rate_")
        names={"rear_left":"Задняя левая","rear_right":"Задняя правая",
               "front_left":"Передняя левая","front_right":"Передняя правая"}
        if wheel in names:
            diff=median(a-b for _,a,b in h.baseline)
            wear_signal=f"{names[wheel]} шина изнашивается быстрее другой на этой оси: на {diff:.2f} процентного пункта за круг."
    title=CONTROLS[h.parameter].title.lower()
    old=p.baseline[0]
    if p.stage!="result" and (
            view.context.get("weather")!=old.weather
            or (view.context.get("steering_assist"),view.context.get("braking_assist"))!=old.conditions.environment[2:]
            or data.get("player_team")!=old.conditions.team_id
            or not 0<=ages.get("player_team",float("inf"))+now-received_at<=15.
            or state.setup_aux!=old.conditions.auxiliary_setup):
        return replace(state,advice=None,ai_advice=None)
    garage=data.get("speed")==0 and data.get("driver_status")==0
    on_track=data.get("driver_status") in (1,4)
    location=None
    if h.region_m and h.primary_metric!="wear_delta_pp_per_lap":
        from setup_corner_phases import locate_laps
        location=locate_laps(data["weekend"],old.track_length_m or old.conditions.track_length_m,
            h.region_m,h.phase,h.sector,p.baseline)
    where=(location.text+" ") if location else ""
    refs=("practice_experiment",h.parameter,h.signal,p.stage)+tuple(
        f"lap:{n}@{a}-{b}" for n,a,b in p.source_ranges)+p.review_evidence
    phase=p.stage; kind="test"
    # Pin the next run's resources BEFORE the driver leaves the garage.
    # The first timed lap (not the garage fuel gauge) must match the
    # baseline; the outlap is extra and the return reserve is preserved.
    from weekend_intelligence import comparable_trial_fuel
    budget=comparable_trial_fuel(p.baseline)
    repeatable_fuel=bool(budget and budget.fuel_laps is not None and budget.fuel_laps>=3)
    preparation=(f"Тот же состав и близкий возраст шин. На первом зачётном круге около "
                 f"{old.fuel_start_kg:.1f} кг; учти топливо на выезд.")
    planned=bool(h.fine_support)
    task=""
    if planned:
        task={
            "on_throttle_diff":"На этом разгоне повтори передачу и подачу газа.",
            "off_throttle_diff":"На входе повтори скорость, передачу и сброс газа.",
            "brake_pressure":"Повтори точку и усилие торможения, передачи.",
            "front_brake_bias":"Повтори точку и усилие торможения, передачи.",
        }.get(h.parameter,"Повтори скорость входа и траекторию.")
    alternative=((" Контролируем: " if planned else " Возможная другая причина: ")+
                 p.review_alternative.lower()+".") if p.review_alternative else ""
    if p.stage=="result":
        text=(where if location and h.primary_metric!="wear_delta_pp_per_lap" else "")+p.result
        kind="result"
        if p.rollback_status=="requested" and garage and state.setup_id==p.variant_id:
            phase="rollback_garage"
            unit=(" процентов" if h.parameter in ("on_throttle_diff","off_throttle_diff","brake_pressure","front_brake_bias")
                  else " градуса" if h.parameter.endswith(("_toe","_camber"))
                  else " PSI" if h.parameter.endswith("_pressure") else "")
            text=(f"Проверка завершена. Если настройка доступна, верни исходное значение: {title} — "
                  f"{p.probe.before:g}{unit}. Остальное не меняй. Подтвержу сетап на трассе.")
        elif p.rollback_status in ("restored","superseded","not_confirmed"):
            phase="rollback_"+p.rollback_status
            text={"restored":"Исходный сетап снова подтверждён на трассе. Результат пробы сохранён.",
                  "superseded":"Обнаружен другой сетап; возврат исходного значения не подтверждён.",
                  "not_confirmed":"Возврат исходного сетапа не подтверждён. Результат пробы сохранён."}[p.rollback_status]
    elif p.stage=="baseline":
        if state.setup_id!=old.setup_id or not (garage or on_track):
            return replace(state,advice=None,ai_advice=None)
        from live_setup_evaluation import metric_label
        finding=("Есть сопоставимые проходы для плановой проверки баланса." if planned else
                 wear_signal if h.primary_metric=="wear_delta_pp_per_lap" else
                 f"Повторяется отклонение: {metric_label(h.primary_metric)}.")
        left=view.context.get("time_left_s")
        if garage and type(left) in (int,float) and left>0 and left<4*median(l.lap_time_ms for l in p.baseline)/1000+30:
            phase="baseline_unavailable"
            text=f"{finding} До конца практики не хватает времени на контрольный выезд. Сетап оставь без изменений."
        elif garage and not repeatable_fuel:
            phase="baseline_garage"
            text=(f"{finding} Сетап не меняй. Для контрольного выезда нужны тот же состав шин "
                  "и запас топлива на три зачётных круга, выезд и возвращение. "
                  + ("Исходный низкий запас не повторяй." if budget and budget.fuel_laps is not None else
                     "Расход в исходной серии не подтверждён."))
        elif garage or p.garage_sequence is not None:
            phase="baseline_garage"
            # The actual garage transition is recorded separately. A driver
            # on the track cannot be credited for the requested controlled run
            # until that transition occurred.
            text=(f"{where}{finding}{alternative} Сетап не меняй. "
                  f"Следующий выезд: {preparation} "
                  "Три зачётных круга в одном ритме; при помехе оставь запас до машины впереди.")
        else:
            phase="baseline_box"
            text=(f"{where}{finding}{alternative} В конце круга вернись в боксы. "
                  "Сетап не меняй. Подготовим короткий контрольный выезд и "
                  + ("подтвердим исходную серию." if planned else "проверим этот признак."))
    else:
        probe=p.probe
        values=data.get("setup")
        from setup_telemetry import FIELDS
        variant=(isinstance(values,dict) and all(k in values for k in FIELDS)
                 and state.setup_id==p.variant_id and p.garage_sequence is not None
                 and probe_values_match(probe,old.conditions.setup_values,tuple(values[k] for k in FIELDS)))
        if variant and (garage or on_track):
            phase="trial"
            text=(f"Пробное изменение «{title}» обнаружено. Другие настройки не меняй. "
                  "Сохраняй ритм, пока не наберём три сопоставимых зачётных круга; я сравню результат.")
            if planned:
                text=f"{where}{text} {task}"
        elif p.stage=="box" and state.setup_id==old.setup_id and (garage or on_track):
            manual=_manual_scope_for(scope,state,h.parameter)
            admissible=revalidate_practice_probe(probe,snapshot,profile_id=profile,
                received_at=received_at,now=now,simulation=False,
                source_verified=lambda candidate: candidate is p.probe,scope=manual,garage=garage)
            lap_times=[l.lap_time_ms for l in p.baseline if l.lap_time_ms]
            left=view.context.get("time_left_s")
            too_late=(garage and type(left) in (int,float) and left>0 and lap_times
                      and left<4*median(lap_times)/1000+30)
            if too_late:
                phase="garage_unavailable"
                text=(f"Проверку «{title}» перенесём: до конца практики не хватает времени "
                      "на выезд и три зачётных круга. Оставь сетап без изменений.")
            elif garage and not repeatable_fuel:
                phase="garage_unavailable"
                text=(f"Проверку «{title}» переносим: на исходном запасе топлива нельзя "
                      "обоснованно повторить три зачётных круга с резервом на возвращение. "
                      "Сетап не меняй. Нужна новая исходная серия с достаточным запасом.")
            elif not admissible:
                if not garage:
                    return replace(state,advice=None,ai_advice=None)
                phase="garage_unavailable"
                text=f"Проверка «{title}»: доступный шаг или условия не подтверждены. Оставь значение без изменений."
            elif garage:
                phase="garage"
                unit=(" процентов" if h.parameter in ("on_throttle_diff","off_throttle_diff","brake_pressure","front_brake_bias")
                      else " градуса" if h.parameter.endswith(("_toe","_camber"))
                      else " PSI" if h.parameter.endswith("_pressure") else "")
                text=(f"Пробный тест, не гарантированное улучшение. Если значение доступно, {title}: "
                      f"было {probe.before:g}{unit}, попробуй {probe.after:g}{unit}. "
                      f"Только один параметр. {preparation} Затем три зачётных круга в одном ритме.")
                if planned:
                    text=f"{where}{text} {task}"
            else:
                from live_setup_evaluation import metric_label
                phase="box"
                # Keep this actionable and do not claim a root cause.
                from setup_diagnostics import PLANNED_BALANCE
                signal=(("Есть три сопоставимых прохода. Проверим "+PLANNED_BALANCE[h.parameter]+".")
                        if planned else wear_signal
                        if h.primary_metric=="wear_delta_pp_per_lap" else {
                            "steering_response":"Угол руления растёт, боковая нагрузка не увеличивается.",
                            "loaded_steering_reversal":"Есть встречная коррекция рулём при боковой нагрузке.",
                            "vertical_load_change":"Есть резкий перепад вертикальной нагрузки.",
                            "exit_throttle_lift":"После начала разгона повторяется сброс газа.",
                            "brake_reapplication":"После отпускания тормоза повторяется нажатие педали.",
                            "tyre_surface_front_left":"Повторяется повышенная температура передней левой шины.",
                            "tyre_surface_front_right":"Повторяется повышенная температура передней правой шины.",
                            "tyre_surface_rear_left":"Повторяется повышенная температура задней левой шины.",
                            "tyre_surface_rear_right":"Повторяется повышенная температура задней правой шины.",
                        }.get(h.signal,"Повторяется признак: "+h.rationale.split(". ")[0].rstrip(".")+"."))
                if len(signal)>145:
                    signal=("Есть измеренная исходная серия." if planned else
                            "Повторяется отклонение: "+metric_label(h.primary_metric)+".")
                if len(h.symptom_laps)==2:
                    signal+=" На двух из трёх проходов."
                text=(f"{where}{signal}{alternative} В конце круга вернись в боксы. "
                      f"Проверим один шаг настройки «{title}», затем три зачётных круга.")
        else:
            return replace(state,advice=None,ai_advice=None)
    if p.historical_review and phase in ("box","baseline_box"):
        prefix=("В прошлой практике уже планировали такую проверку. " if planned else
                "В прошлой практике уже отслеживали этот признак. ")
        if len(prefix)+len(text)<=400:
            text=prefix+text
    # Stable code per stage/experiment; no per-tick/per-lap re-announcement.
    # Results carry the actual present setup ID (including a cancelled change).
    code=f"practice_cycle:{p.tag}:{phase}"
    if phase=="garage":
        code+=f":garage:{h.parameter}:{p.probe.after:g}"
    elif phase=="rollback_garage":
        code+=f":garage:{h.parameter}:{p.probe.before:g}"
    if len(text)>400:
        # Keep the actual task even when localization/alternative is verbose.
        if alternative and alternative in text:
            text=text.replace(alternative,"",1)
        # Remove location qualifier next, never truncate the driver's action.
        if len(text)>400 and where and text.startswith(where):
            text=text[len(where):]
        if len(text)>400:
            return replace(state,advice=None,ai_advice=None)
    advice=LiveSetupAdvice(state.owner,state.setup_id,state.lap or old.lap,p.stage_at,
        kind,code,h.region_m,tuple(n for n,_,_ in p.source_ranges),text,refs,
        h.rationale,parameter=h.parameter,phase=h.phase,sector=h.sector,location=location)
    # Own the task/radio while active; an unrelated old recommendation cannot
    # race a planned garage edit. The measured progress remains in state/UI.
    return replace(state,advice=None,ai_advice=advice)


def _directed_setup_practice(state,snapshot,scope,profile,now,*,received_at=None):
    """Translate a chosen experiment into an actual driver task. Do not
    override a model abstention or an older completed comparison."""
    received_at=now if received_at is None else received_at
    if state.practice_review is not None:
        # Keep immediate measured observations available, but an older AI
        # selection/directional hint cannot race the pending pinned review.
        factual=state.advice if state.advice and state.advice.kind=="observation" else None
        return replace(state,advice=factual,ai_advice=None,trial_options=(),selected_trial=None,
                       analysis_disposition="pending")
    cycle=_practice_cycle_advice(state,snapshot,scope,profile,now,received_at)
    if cycle is not None:
        return cycle
    state=qualified_live_advice(state,snapshot,scope,profile,now,received_at=received_at)
    if state.ai_advice is not None and ":garage:" in state.ai_advice.code:
        return state
    a=selected_invitation(state)
    if a is None:
        state=replace(state,ai_advice=None) if state.ai_advice and state.ai_advice.kind=="test" else state
        return _garage_debrief(state,snapshot,profile,now,received_at)
    data=getattr(snapshot,"data",{}) or {}
    ages=getattr(snapshot,"data_ages",{}) or {}
    ctx=data.get("weekend",{})
    view=from_live_weekend(snapshot,profile_id=profile)
    if (view is None or (view.profile_id,view.session_uid,view.player_index,view.generation)!=state.owner
            or ctx.get("network_game")!=0 or ctx.get("parc_ferme_rules") not in (0,1)
            or not legacy_trial_ready(a.candidate,ctx)
            or ctx.get("weather")!=a.candidate.weather or ctx.get("session_link")!=a.candidate.session_link
            or view.setup is None or configuration_id(view.setup)!=a.setup_id
            or (ctx.get("steering_assist"),ctx.get("braking_assist"))!=a.candidate.assists
            or (view.setup_metadata or {}).get("engine_braking_percent")!=a.candidate.auxiliary_setup[0]
            or (view.setup_metadata or {}).get("ballast")!=a.candidate.auxiliary_setup[1]
            or not 0<=now-a.created_at<=PLAN_SECONDS or state.lap is None or state.lap>a.lap+PLAN_LAPS+1
            or any(not 0<=ages.get(k,float("inf"))<=.5 for k in ("speed","driver_status"))):
        state=replace(state,ai_advice=None) if state.ai_advice and state.ai_advice.kind=="test" else state
        return _garage_debrief(state,snapshot,profile,now,received_at)
    # In the garage the existing numeric gate is authoritative. If no
    # attested number is available, do not tell a stationary driver to box.
    if data.get("speed")==0 and data.get("driver_status")==0:
        state=replace(state,ai_advice=None) if state.ai_advice and state.ai_advice.kind=="test" else state
        return _garage_debrief(state,snapshot,profile,now,received_at)
    if data.get("driver_status") not in (1,4):
        return replace(state,ai_advice=None) if state.ai_advice and state.ai_advice.kind=="test" else state
    if _manual_scope_for(scope,state,a.parameter) is None and not reference_target_possible(a.candidate,view):
        # Do not call to box for a step which the supported catalogue cannot
        # even provisionally represent. Keep the factual driving observation.
        return replace(state,ai_advice=None) if state.ai_advice and state.ai_advice.kind=="test" else state
    return replace(state,ai_advice=box_invitation(a))


def _stint_advice(state,snapshot,profile,now,received_at):
    """Fresh resource instructions are independent of CarSetup and Qwen."""
    task=state.stint_task
    data=snapshot.data
    ages=snapshot.data_ages or {}
    if (task is None or practice_owner(snapshot,profile)!=state.owner
            or not 0<=now-state.updated_at<=2 or not 0<=now-received_at<=.5
            or any(not 0<=ages.get(k,float("inf"))+now-received_at<=.5
                   for k in ("driver_status","pit_status","fuel","weekend"))
            or data.get("driver_status") not in (1,4) or data.get("pit_status")!=0):
        return None
    fuel=data.get("fuel")
    if type(fuel) not in (int,float) or not math.isfinite(fuel) or not 0<=fuel<=200:
        return None
    b=task.budget
    refs=("practice_stint",task.phase)+tuple(f"lap:{n}@{a}-{z}" for n,a,z in b.sources)
    if task.mandatory:
        refs+=("practice_resource_box",)
    if task.returning:
        refs+=("practice_stint_box",)
    metrics=tuple((k,v) for k,v in (("fuel_kg",b.fuel_kg),
        ("max_measured_burn_kg_per_lap",b.burn_kg),("time_left_s",b.time_left_s),
        ("max_measured_lap_seconds",b.lap_seconds),("fuel_budget_laps",b.fuel_laps),
        ("time_budget_laps",b.time_laps),("measured_laps",task.measurements)) if v is not None)
    return LiveSetupAdvice(state.owner,None,task.lap,task.at,"observation",
        f"practice_stint:{state.session_link}:{task.token}:{task.phase}",(),tuple(n for n,_,_ in b.sources),
        task.text,refs,live_metrics=metrics)


def directed_practice(state,snapshot,scope,profile,now,*,received_at=None):
    received_at=now if received_at is None else received_at
    task=_stint_advice(state,snapshot,profile,now,received_at)
    if task is not None and state.stint_task.mandatory:
        # Do not race an outstanding setup instruction. Request a return,
        # even with incomplete setup packets or a pending/accepted AI review.
        return replace(state,advice=task,ai_advice=None,trial_options=(),selected_trial=None)
    directed=_directed_setup_practice(state,snapshot,scope,profile,now,received_at=received_at)
    if task is None:
        if (state.stint_return_required and snapshot.data.get("driver_status") in (1,4)
                and 0<=now-state.updated_at<=2 and 0<=now-received_at<=.5
                and not (directed.ai_advice and directed.ai_advice.kind=="result")):
            return replace(directed,advice=None,ai_advice=None,trial_options=(),selected_trial=None)
        return directed
    active=directed.ai_advice
    # An actual valid experiment is more useful than a general stint review.
    # While on track a control-only baseline cannot override a planned return.
    if active and (active.kind=="result" or active.kind=="test" and
            (":box" in active.code or ":trial" in active.code or ":garage:" in active.code or ":baseline_box" in active.code or ":baseline_garage" in active.code)):
        return directed
    if state.stint_task.returning:
        plan=state.practice_plan
        if plan and plan.stage=="baseline" and active and ":baseline" in active.code:
            # The setup-side gate has verified this baseline and its evidence;
            # reuse only the finding, not its currently unusable on-track task.
            h=plan.hypothesis
            if h.primary_metric=="wear_delta_pp_per_lap" and h.baseline:
                finding=active.text.split(" Сетап не меняй.",1)[0]
                text=(finding+" В конце круга вернись в боксы. Сетап пока не меняй; "
                      "подготовим контрольный выезд на том же составе шин.")
                if len(text)<=400:
                    task=replace(task,text=text,evidence=task.evidence+active.evidence)
        return replace(directed,advice=task,ai_advice=None)
    if state.practice_plan is None and state.practice_review is None and not (
            active and active.kind in ("test","result") or directed.advice and directed.advice.kind=="result"):
        return replace(directed,ai_advice=task)
    return directed



class ProductionLive090:
    def __init__(self, *, context, receiver_factory=LiveTelemetryService090,
                 host="0.0.0.0", port=20777, completed_only=False, ai_factory=None):
        if not callable(receiver_factory):
            raise TypeError("Receiver factory must be callable")
        if not callable(getattr(context, "is_recording", None)):
            raise TypeError("Original production context required")
        self.context=context
        self.receiver_factory=receiver_factory
        self.host=host
        self.port=port
        self.completed_only=bool(completed_only)
        # Real production owns its private local runtime; never connect to a
        # global Ollama installation. Fake receivers and probes remain offline.
        self.ai_factory=(_managed_ai_worker if ai_factory is None and
                         receiver_factory is LiveTelemetryService090 else ai_factory)
        if self.ai_factory is not None and not callable(self.ai_factory):
            raise TypeError("Local AI factory must be callable")
        self.receiver=None
        self.sink=None
        self.setup_worker=None
        self._closed=False
        self._menu_scope=None
        self._briefing_archives=(None,(),False)
        self._started=False

    def start(self):
        if self._closed or self._started:
            raise RuntimeError("LIVE already started or closed")
        self._started=True
        try:
            if self.completed_only:
                if self.context.is_recording():
                    raise RuntimeError("Other recorder is active")
                pending = self.context.store.recording_dir(
                    self.context.identity.profile_id, create=True) / ".pending"
                archive = Archive(pending)
            else:
                archive = self.context.archive
            self.sink=RecordingSink090(
                store=self.context.store,
                identity=self.context.identity,
                archive=archive,
                completed_only=self.completed_only)
            if self.completed_only:
                self.context.set_recording_probe(
                    lambda: self.sink.is_recording)
            # Callback runs on receiver's single writer thread AFTER the
            # packet has updated LiveAccumulator090. The deep-copy snapshot
            # is the same verified model used by visible LIVE screens.
            # Do not let the Tk thread access Archive or write SQLite.
            ai=None
            if self.ai_factory is not None:
                try:
                    ai=self.ai_factory()
                except (OSError,RuntimeError):
                    # Optional local runtime must never prevent UDP from starting.
                    pass
            self.setup_worker=LiveSetupWorker(ai=ai)
            def receive_and_record(packet, now):
                snapshot=self.receiver.latest()
                accepted=self.sink.accept(packet,now,snapshot=snapshot)
                if accepted:
                    # The recorder preserves native events and stale RAW frames.
                    # Only accumulator-accepted packets may become LIVE evidence.
                    live_packet=packet if getattr(self.receiver,"last_packet_accepted",True) else b""
                    self.setup_worker.offer(live_packet,now,practice_owner(snapshot,self.context.identity.profile_id),
                        rewind_count=getattr(snapshot,"flashback_count",0),
                        timeline_epoch=getattr(snapshot,"setup_timeline_epoch",None),
                        rewinds=getattr(snapshot,"setup_rewinds",()),
                        confirmed_setup_change=getattr(self.receiver,"last_confirmed_setup_change",False))
                return accepted
            self.receiver=self.receiver_factory(
                host=self.host,port=self.port,
                on_valid_packet=receive_and_record,
                on_receiver_stopped=self.sink.close)
            self.receiver.start()
        except BaseException:
            # If shutdown cannot join a worker, never close its SQLite
            # connection concurrently; escalate to host fail-closed state.
            self._closed=True
            try:
                if self.receiver is not None:
                    self.receiver.close()
            finally:
                if self.setup_worker is not None:
                    self.setup_worker.close()
            if self.sink is not None:
                self.sink.close()
            if self.completed_only:
                self.context.set_recording_probe(None)
            raise

    def capture_radio(self, entry):
        if self._closed or self.sink is None:
            return False
        return self.sink.capture_radio(entry)

    def latest(self):
        if self._closed or self.receiver is None:
            raise RuntimeError("LIVE not available")
        return self.receiver.latest()

    def latest_facts(self):
        """Read-only, bounded G4 view of the existing LIVE snapshot.

        Does not bind a second UDP socket, write SQLite, or alter the recorder.
        A changed profile, stopped receiver or stale packet fails closed.
        """
        if self._closed or self.receiver is None or getattr(self.context, "_failed", False):
            return ()
        if getattr(self.context, "_closed", False):
            return ()
        identity = self.context.identity
        profile_id = getattr(identity, "profile_id", None)
        if not profile_id:
            return ()
        active = self.context.store.active()
        if active is None or active.profile_id != profile_id:
            return ()
        snapshot = self.receiver.latest()
        if (snapshot.status != "LIVE" or not snapshot.session_uid
                or snapshot.player_car_index is None
                or snapshot.age_seconds is None
                or not math.isfinite(snapshot.age_seconds)
                or not isinstance(getattr(snapshot, "data_ages", None), dict)):
            return ()
        now = time.monotonic()
        key = (f"{snapshot.session_uid}:"
               f"{snapshot.player_car_index}:{snapshot.generation}")
        return from_live_snapshot(
            snapshot, session_key=key, profile_key=str(profile_id),
            observed_at=now - snapshot.age_seconds, now=now)

    def latest_weekend(self):
        """Read-only SETUP LAB domain; same existing receiver and owner."""
        if (self._closed or self.receiver is None
                or getattr(self.context, "_closed", False)
                or getattr(self.context, "_failed", False)):
            return None
        identity = self.context.identity
        active = self.context.store.active()
        if active is None or active.profile_id != identity.profile_id:
            return None
        return from_live_weekend(self.receiver.latest(),
                                 profile_id=identity.profile_id)

    def local_ai_status(self):
        ai=self.setup_worker.ai if self.setup_worker is not None else None
        return ai.status if ai is not None and not self._closed else (False,"disabled",None)

    def set_local_ai_enabled(self,enabled):
        ai=self.setup_worker.ai if self.setup_worker is not None else None
        if self._closed or ai is None:
            return False
        ai.set_enabled(bool(enabled))
        return True

    def menu_qualification_view(self):
        if self._closed or self.receiver is None or self.error is not None:
            return None
        profile=self.context.identity.profile_id
        active=self.context.store.active()
        if active is None or active.profile_id!=profile:
            return None
        snapshot=self.receiver.latest()
        now=time.monotonic()
        anchor=menu_anchor(snapshot,profile_id=profile,received_at=now,now=now)
        return (anchor,dict(snapshot.data["setup"])) if anchor is not None else None

    def saved_menu_rows(self,anchor,revision):
        view=self.menu_qualification_view()
        if view is None or view[0]!=anchor:
            return {}
        return qualified_rows(self.context.store,self.context.identity.profile_id,anchor,revision)

    def qualify_setup_menu(self,anchor,revision,rows,confirmed):
        if self.menu_qualification_view() is None:
            return False,"Требуется свежий LIVE-сетап в остановленном гараже."
        profile=self.context.identity.profile_id
        snapshot=self.receiver.latest()
        now=time.monotonic()
        scope=qualify_menu(snapshot,anchor=anchor,revision=revision,rows=rows,
                           confirmed=confirmed,profile_id=profile,received_at=now,now=now)
        if scope is None:
            return False,"Контекст изменился или сетка меню не совпадает с текущими значениями."
        self._menu_scope=scope
        saved=remember_menu(self.context.store,profile,scope)
        return True,f"Подтверждено {len(scope.catalog)}/20 параметров для этой сессии. "+(
            "Сетки сохранены в профиле." if saved else "Сетки действуют только в этой сессии; сохранить не удалось.")

    def clear_setup_menu(self):
        self._menu_scope=None

    def set_weekend_briefing_sources(self,key,sources,pending=False):
        # Main UI poll publishes only bounded, verified archive projections.
        # Voice reads this immutable tuple without SQLite access.
        self._briefing_archives=(key,tuple(sources),bool(pending))

    def weekend_memory(self):
        read=getattr(self.setup_worker,"weekend_snapshot",None)
        return read() if callable(read) else None

    def latest_weekend_briefing(self,snapshot=None):
        from setup_qualifying_briefing import automatic_briefing
        if self._closed or self.receiver is None or self.error is not None:
            return automatic_briefing(None)
        view=from_live_weekend(snapshot if snapshot is not None else self.receiver.latest(),
                              profile_id=self.context.identity.profile_id)
        key,archives,pending=getattr(self,"_briefing_archives",(None,(),False))
        return automatic_briefing(view,self.weekend_memory(),archives if view and key==view.key else (),
                                  archive_pending=bool(view and key==view.key and pending))

    def _briefing_status(self,state,snapshot,now):
        from setup_qualifying_briefing import target_stage
        from live_setup_advisor import LiveSetupStatus,LiveSetupAdvice
        from weekend_engineering import PRACTICE
        view=from_live_weekend(snapshot,profile_id=self.context.identity.profile_id)
        target=target_stage(view)
        if target is None:
            return state
        brief=self.latest_weekend_briefing(snapshot)
        if brief.status=="unavailable":
            return state
        ctx=view.context;data=snapshot.data;ages=snapshot.data_ages or {}
        stage=ctx["session_type"]
        practice=stage in PRACTICE
        if state is None and practice:
            return None
        owner=(view.profile_id,view.session_uid,view.player_index,view.generation)
        if state is None:
            state=LiveSetupStatus(owner,configuration_id(view.setup),data.get("lap"),0,"unknown",None,
                                  now,None,session_link=ctx.get("session_link"))
        state=replace(state,briefing=brief.text)
        # Retire the old three-lap-only radio. Do not interrupt an active
        # experiment/result or issue any setup change in qualification.
        if state.advice and state.advice.code=="practice_briefing":
            state=replace(state,advice=None,options=(),ai_advice=None)
        if (not brief.radio or not all(type(ages.get(k)) in (int,float) and 0<=ages[k]<=.5
                 for k in ("speed","driver_status","lap")) or data.get("driver_status")!=0
                or not 0<=data.get("speed",-1)<=2):
            return state
        if practice:
            if (not 0<ctx.get("time_left_s",0)<=180 or state.practice_plan is not None
                    or state.advice and state.advice.kind in ("test","result") or state.selected_trial):
                return state
        elif not 0<=data.get("lap",999)<=1:
            return state
        # One report per actual qualification target (not per rolling lap).
        advice=LiveSetupAdvice(owner,configuration_id(view.setup),data.get("lap",0),now,
            "observation","qualifying_briefing",(),(),brief.radio,brief.evidence,
            proof=(view.key,target))
        return replace(state,advice=advice,options=(),ai_advice=None)

    def latest_setup_status(self, *, check_profile=True):
        """Fresh practice advice from the bounded side worker, not Replay.
        
        Voice validates the service instance/generation without SQLite I/O;
        UI checks active profile, as does every recorded incoming packet.
        """
        if (self._closed or self.receiver is None or self.setup_worker is None
                or getattr(self.context,"_closed",False) or getattr(self.context,"_failed",False)
                or self.error is not None):
            return None
        profile=self.context.identity.profile_id
        if check_profile:
            active=self.context.store.active()
            if active is None or active.profile_id!=profile:
                return None
        received_at=time.monotonic()
        snapshot=self.receiver.latest()
        owner=practice_owner(snapshot,profile)
        state=self.setup_worker.latest(time.monotonic(),owner)
        if state is None:
            return self._briefing_status(None,snapshot,time.monotonic())
        ctx=snapshot.data["weekend"]
        if state.program is None or state.program.stage!=ctx["session_type"] or state.session_link!=ctx.get("session_link"):
            return None
        if state.setup_id is not None:
            setup=snapshot.data.get("setup")
            age=(snapshot.data_ages or {}).get("setup")
            same=False
            try:
                meta=snapshot.data.get("setup_metadata") or {}
                same=(isinstance(setup,dict) and type(age) in (float,int)
                      and 0<=age<=2.
                      and (snapshot.data_ages or {}).get("weekend",float("inf"))<=1.
                      and state.setup_id==configuration_id(setup)
                      and state.setup_aux==(meta.get("engine_braking_percent"),meta.get("ballast"))
                      and (state.advice is None or state.advice.setup_id==state.setup_id))
            except (ValueError,KeyError,TypeError):
                pass
            if not same:
                # A temporary missing setup does not mean the owned experiment
                # disappeared. Never replace its instruction by a contradictory
                # generic garage debrief while waiting for fresh values.
                pending_task=state.practice_plan is not None or state.practice_review is not None
                # Keep owned, measured practice facts, never a stale setup
                # recommendation, A/B result or setup-specific AI advice.
                options=tuple(a for a in state.options if independent_practice_advice(a))
                factual=(state.advice if independent_practice_advice(state.advice)
                         else options[0] if options else None)
                extra=state.ai_advice if independent_practice_advice(state.ai_advice) and factual==state.advice else None
                state=replace(state,advice=factual,options=options,ai_advice=extra,effect=None,trial_options=(),analysis_context=None,
                    analysis_summary=state.analysis_summary+" Сетап: нет свежего подтверждения; анализ практики продолжается.",
                    analysis_disposition="",selected_trial=None,briefing="",practice_plan=None,practice_review=None)
                resource=_stint_advice(state,snapshot,profile,time.monotonic(),received_at)
                if resource is not None and state.stint_task.returning:
                    return self._briefing_status(replace(state,advice=resource,ai_advice=None),snapshot,time.monotonic())
                if pending_task or (state.stint_return_required and 0<=time.monotonic()-state.updated_at<=2.):
                    state=replace(state,advice=None,options=(),ai_advice=None,
                        analysis_summary=state.analysis_summary+" Ожидаем подтверждение сетапа для текущей проверки.")
                    return self._briefing_status(state,snapshot,time.monotonic())
                return self._briefing_status(_garage_debrief(state,snapshot,profile,time.monotonic(),received_at),snapshot,time.monotonic())
        state=directed_practice(state,snapshot,getattr(self,"_menu_scope",None),profile,time.monotonic(),received_at=received_at)
        return self._briefing_status(state,snapshot,time.monotonic())

    def latest_race_status(self):
        """Read-only measured fuel/ERS/lap status, using the same LIVE owner."""
        return measured_race_status(self.latest_facts())

    @property
    def error(self):
        if self.sink is not None and self.sink.failure is not None:
            return self.sink.failure
        return self.receiver.error if self.receiver is not None else None

    def stop(self):
        if self._closed:
            return
        # join UDP worker BEFORE shutting down its SQLite connection.
        # If join fails, retain Archive and allow host to retry shutdown.
        if self.receiver is not None:
            self.receiver.close()
        if self.setup_worker is not None:
            self.setup_worker.close()
        if self.sink is not None:
            self.sink.close()
        self._closed=True
        if self.completed_only:
            self.context.set_recording_probe(None)

    close=stop


