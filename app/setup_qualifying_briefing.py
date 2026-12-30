"""Read-only pre-qualifying evidence briefing, never garage permission.

The caller supplies verified, owner-bound LIVE or archive practice evidence.
Manual A/B remains independently authorized. No new receiver or writes.
"""
from dataclasses import dataclass
from statistics import median

from setup_ab_experiment import _measured, _trial, reference
from setup_intelligence import result_text
from setup_telemetry import configuration_id
from weekend_engineering import PRACTICE, QUALIFYING, SPRINT_QUALIFYING
from session_metadata import SESSION_TYPES


@dataclass(frozen=True)
class Briefing:
    status: str
    text: str


def target_stage(view):
    """Last practice before Q/SQ, or the first stage of either qualifying."""
    if view is None or view.key is None:
        return None
    ctx=view.context
    if ctx.get("network_game")!=0 or ctx.get("spectating")!=0:
        return None
    schedule=ctx.get("schedule",())
    stage=ctx.get("session_type")
    if stage not in schedule or schedule.count(stage)!=1:
        return None
    i=schedule.index(stage)
    qualifying=QUALIFYING | SPRINT_QUALIFYING
    if stage in PRACTICE and i+1<len(schedule) and schedule[i+1] in qualifying:
        target=schedule[i+1]
        return target if schedule.count(target)==1 else None
    if stage in qualifying and any(s in PRACTICE for s in schedule[:i]):
        # Only the beginning of each qualifying phase, not mid Q2/Q3.
        family=QUALIFYING if stage in QUALIFYING else SPRINT_QUALIFYING
        if not any(s in family for s in schedule[:i]):
            return stage
    return None


def _same_weekend(lap,view,target):
    c=lap.conditions
    ctx=lap.context
    current=view.context
    if not _measured(lap) or c is None or not all(ctx[i] for i in (6,7,8)):
        return False
    key=(lap.profile_id,c.team_id)+tuple(ctx[i] for i in (0,1,2,3,4,5,6,7,10))
    schedule=current.get("schedule",())
    if key!=view.key or ctx[9] not in PRACTICE or schedule.count(ctx[9])!=1:
        return False
    if schedule.index(ctx[9])>=schedule.index(target):
        return False
    # If the live stage is still that practice, require the exact session.
    if ctx[9]==current.get("session_type") and (
            ctx[8]!=current.get("session_link") or lap.session_uid!=view.session_uid):
        return False
    return True


def build_briefing(view,reports,*,simulation=False,experiment=None,revision_confirmed=False):
    target=target_stage(view)
    if simulation or target is None:
        return Briefing("unavailable","Брифинг доступен в последней практике перед квалификацией или в начале Q/SQ, при подтверждённом LIVE-уик-энде.")
    if view.setup is None or view.setup_metadata is None:
        return Briefing("unavailable","Ожидаем свежий сетап из игры. Последние сохранённые значения не считаются текущими.")
    cid=configuration_id(view.setup)
    aux=(view.setup_metadata.get("engine_braking_percent"),view.setup_metadata.get("ballast"))
    assists=(view.context.get("steering_assist"),view.context.get("braking_assist"))
    lines=[f"Подготовка: {SESSION_TYPES.get(target,'Квалификация')}.",
           "Практические результаты, не прогноз квалификационного круга."]
    valid=[]
    seen=set()
    for report in reports:
        if report.profile_id!=view.profile_id or report.recording_id in seen:
            continue
        seen.add(report.recording_id)
        for stint in report.stints:
            if any(l.recording_id!=report.recording_id or l.profile_id!=report.profile_id
                   for l in stint.laps):
                continue
            # The same chronological first three to eight laps; don't cherry-pick.
            if len(stint.laps)>=3 and _trial(stint.laps) and all(
                    _same_weekend(l,view,target) for l in stint.laps):
                valid.append(stint)
    current=[s for s in valid if s.laps[0].setup_id==cid
             and s.laps[0].conditions.auxiliary_setup==aux
             and s.laps[0].conditions.environment[2:]==assists]
    if current:
        count=sum(len(s.laps) for s in current)
        lines.append(f"Текущие 20 параметров, дополнительные настройки и помощники совпадают с практикой: {len(current)} серий, {count} кругов.")
        # Show per-series medians with context; never rank heterogeneous stints.
        for s in current[:4]:
            l=s.laps[0]
            temps=l.conditions.environment
            pace=median(x.lap_time_ms for x in s.laps)/1000
            lines.append(f"{SESSION_TYPES.get(l.context[9],'Практика')} · круги {l.lap}–{s.laps[-1].lap}: медиана {pace:.3f} с; топливо в начале {l.fuel_start_kg:.1f} кг; трасса {temps[0]} °C.")
        if len(current)>4:
            lines.append(f"Ещё подтверждённых серий: {len(current)-4}.")
        symptoms=tuple(dict.fromkeys(d.title for s in current for d in s.report.diagnoses))
        if symptoms:
            lines.append("Повторявшиеся симптомы на текущих настройках: "+"; ".join(symptoms[:4])+".")
        else:
            lines.append("В этих сериях повторяющиеся симптомы не подтверждены; это не доказательство оптимальности.")
    else:
        lines.append("Текущий сетап не подтверждён сопоставимой практической серией из загруженных записей.")
    if not valid:
        lines.append("Нет подходящих серий текущего уик-энда (нужно от трёх чистых последовательных кругов).")
    if experiment is None:
        lines.append("A/B: эксперимент не выбран. Преимущество другого сетапа не установлено.")
    elif revision_confirmed is not True:
        lines.append("A/B: подтвердите, что ревизия машины из эксперимента по-прежнему актуальна.")
    else:
        lookup={reference(l):l for s in valid for l in s.laps}
        recipe=experiment.recipe
        refs=recipe.baseline+recipe.variant
        available=(recipe.context.profile_id==view.profile_id and all(r in lookup for r in refs))
        if experiment.status not in ("descriptive","tradeoff") or not available:
            lines.append("A/B: эксперимент не подтверждён для подготовки к этой квалификации.")
        else:
            a,b=lookup[recipe.baseline[0]],lookup[recipe.variant[0]]
            def matches(l):
                return (l.setup_id==cid and l.conditions.auxiliary_setup==aux
                        and l.conditions.environment[2:]==assists)
            side="A" if matches(a) else "B" if matches(b) else None
            if side is None:
                lines.append("A/B: текущие настройки не совпадают ни с серией A, ни с B.")
            else:
                lines.append(f"A/B: текущие настройки соответствуют серии {side}. Ревизия подтверждена пилотом: {recipe.context.car_revision}.")
                lines.append(result_text(experiment))
                if experiment.pace_status=="inconclusive" or experiment.status=="tradeoff":
                    lines.append("Однозначного выбора по темпу и компромиссам нет.")
                else:
                    faster="B" if experiment.pace_status=="observed_faster" else "A"
                    lines.append(f"В этом тесте по темпу преимущество наблюдалось у серии {faster}. Это ориентир для выбора, не команда менять сетап.")
    if current and any(s.laps[0].weather!=view.context.get("weather") for s in current):
        lines.append("Погода отличается от части практических замеров; перенос результата на квалификацию не подтверждён.")
    lines.append("Проверьте фактическую ревизию машины, погоду, шины, топливо и доступность регулировок в меню игры. Parc Fermé не определяется по одному UDP-флагу. Не меняем настройки автоматически.")
    return Briefing("evidence" if current else "insufficient","\n\n".join(lines))


# Corrective E: the automatic briefing is deliberately independent of manual
# archive A/B. This projection never promotes an ordinary timed lap to A/B.
@dataclass(frozen=True)
class WeekendBriefingSource:
    key: tuple
    layout: tuple
    owner: tuple
    stage: int
    link: int
    laps: tuple
    experiments: tuple = ()
    notes: tuple = ()
    origin: str = "live"


@dataclass(frozen=True)
class AutomaticBriefing:
    status: str
    text: str
    radio: str = ""
    evidence: tuple = ()
    signature: tuple = ()


def layout_matches(a,b):
    return not ((a[0] is not None and b[0] is not None and a[0]!=b[0]) or
        (a[1] is not None and b[1] is not None and
         any(abs(x-y)>2 for x,y in zip(a[1],b[1]))))


def practice_stages(view,target):
    schedule=view.context.get("schedule",())
    if target not in schedule or schedule.count(target)!=1:
        return ()
    return tuple(s for s in schedule[:schedule.index(target)] if s in PRACTICE and schedule.count(s)==1)


def snapshot_memory(core):
    m=core.memory
    if not core.memory_ready or not m.active or m.key is None:
        return None
    return WeekendBriefingSource(m.key,m._layout,core.owner,core.context["session_type"],
        core.context["session_link"],tuple(m.laps),tuple(m.experiments),tuple(m.notes))


def _admissible_source(view,source,target):
    if source is None or source.key!=view.key or source.owner[0]!=view.profile_id:
        return False
    if source.owner[2]!=view.player_index or not layout_matches(source.layout,
            (view.context.get("track_length_m"),view.context.get("sector_starts_m"))):
        return False
    if source.stage not in practice_stages(view,target):
        return False
    if source.stage==view.context.get("session_type"):
        return (source.link==view.context.get("session_link") and source.owner[1]==view.session_uid
                and (source.origin!="live" or source.owner[3]==view.generation))
    return source.link!=view.context.get("session_link")


def archive_source(laps,*,key,layout,owner,stage,link):
    """Rebuild compact descriptive facts + strictly paired actual changes.
    No replay of old AI commands and no assumed revision/edit authority."""
    from weekend_intelligence import WeekendLap,WeekendExperiment,PracticeNote
    from setup_run_evidence import LapEvidence
    from setup_diagnostics import diagnose_run
    from setup_corner_phases import matched_run
    from live_setup_evaluation import _same_owner,_paired_conditions
    from setup_ab_experiment import observed_pace,observed_wear
    from setup_telemetry import FIELDS
    from setup_traffic import TRAFFIC_EXCLUSIONS
    blocked={"partial_start","partial_finish","distance_regression","pit_or_non_flying",
             "invalid_or_unknown","lap_time","caution","caution_or_unknown"}
    rows=[];matching=[]
    for l in laps:
        c=l.conditions;r=l.resources;ctx=l.context
        if (not isinstance(l,LapEvidence) or l.source!="REPLAY" or
            (l.profile_id,l.session_uid,l.player_index)!=(owner[0],owner[1],owner[2])
            or ctx is None or len(ctx)!=13 or (ctx[8],ctx[9])!=(link,stage)
            or tuple(ctx[i] for i in (0,1,2,3,4,5,6,7,10))!=key[2:]
            or ctx[11]!=0 or ctx[12]!=0
            or (c is not None and c.team_id!=key[1])
            or not layout_matches(layout,(l.track_length_m,l.sector_starts_m))):
            continue
        matching.append(l)
        if blocked.intersection(l.exclusions) or not l.lap_time_ms:
            continue
        rows.append(WeekendLap(owner[1],stage,link,l.lap,l.end_sequence,l.setup_id,
            c.auxiliary_setup if c else None,l.lap_time_ms,l.eligible,l.exclusions,l.weather,l.compound,
            l.fuel_start_kg,l.tyre_age_start,r.fuel_used_kg if r else None,
            r.wear_delta_pp if r else None,c.temperature_range if c else None,c.environment[2:] if c else None))
    # Use the last three laps before and first three after an observed edit
    # (no selection by pace). No claim for incomparable or multiedit runs.
    runs=[]
    for l in matching:
        if not l.eligible or l.conditions is None:
            if runs and runs[-1]: runs.append([])
            continue
        if not runs or (runs[-1] and ((l.setup_id,l.context,l.weather,l.compound,l.conditions.auxiliary_setup,l.conditions.environment[2:])!=
                (runs[-1][-1].setup_id,runs[-1][-1].context,runs[-1][-1].weather,runs[-1][-1].compound,
                 runs[-1][-1].conditions.auxiliary_setup,runs[-1][-1].conditions.environment[2:]) or
                l.start_sequence!=runs[-1][-1].end_sequence or l.lap!=runs[-1][-1].lap+1)):
            runs.append([])
        runs[-1].append(l)
    runs=[r for r in runs if r]
    effects=[];notes=[]
    for r in runs:
        w=tuple(r[:3])
        if len(w)==3 and matched_run(w):
            for d in diagnose_run(w).diagnoses[:4]:
                notes.append(PracticeNote(owner[1],stage,link,w[0].setup_id,d.code,
                    (d.first_bin*50,(d.last_bin+1)*50),len({e.lap for e in d.evidence}),w[-1].end_sequence))
    # Like the archive report, preserve measured regional hypotheses even
    # if traffic elsewhere disqualifies the whole lap for strict comparison.
    regional={}
    for i in range(len(matching)-2):
        w=tuple(matching[i:i+3])
        if (all(l.eligible for l in w) or not all(
                set(l.exclusions)<=TRAFFIC_EXCLUSIONS for l in w)
                or len({(l.setup_id,l.context,l.weather,l.compound) for l in w})!=1
                or any(a.end_sequence!=b.start_sequence or b.lap!=a.lap+1
                       for a,b in zip(w,w[1:]))):
            continue
        if not matched_run(w,local_traffic=True):
            continue
        for d in diagnose_run(w,local_traffic=True).diagnoses[:4]:
            region=(d.first_bin*50,(d.last_bin+1)*50)
            regional[w[0].setup_id,d.code,region]=PracticeNote(owner[1],stage,link,
                w[0].setup_id,d.code,region,len({e.lap for e in d.evidence}),w[-1].end_sequence)
    notes.extend(regional.values())
    for x,y in zip(runs,runs[1:]):
        a,b=tuple(x[-3:]),tuple(y[:3])
        if (len(a)!=3 or len(b)!=3 or a[0].setup_id==b[0].setup_id or not matched_run(a)
                or not matched_run(b) or not _trial(a) or not _trial(b)
                or not _same_owner(a,b) or not _paired_conditions(a,b)):
            continue
        c=a[0].conditions
        edits=[(k,v,w) for k,v,w in zip(FIELDS,c.setup_values,b[0].conditions.setup_values) if v!=w]
        if len(edits)!=1:
            continue
        param,before,after=edits[0]
        _,delta,_,_,_,pace=observed_pace(a,b)
        _,_,wear=observed_wear(a,b)
        outcome=("archive_faster" if pace=="observed_faster" and wear in ("better","inconclusive")
                 else "archive_slower" if pace=="observed_slower" and wear in ("worse","inconclusive")
                 else "archive_inconclusive")
        detail=(f"Сопоставимые серии: темп {delta/1000:+.3f} с/круг; " if pace!="inconclusive"
                else "Темп: разница в пределах разброса; ")
        detail+="износ "+{"better":"меньше","worse":"больше","mixed":"разнонаправленный","inconclusive":"без заметной разницы",None:"не сопоставлен"}[wear]+"."
        effects.append(WeekendExperiment(owner[1],stage,link,a[-1].end_sequence,0,a[0].setup_id,b[0].setup_id,
            c.auxiliary_setup,param,"archive_pace",(),"result",before,None,after,outcome,
            a[0].weather,a[0].compound,c.temperature_range,c.environment[2:],tuple(l.end_sequence for l in a+b),
            float(b[-1].end_sequence),detail,origin="archive"))
    return WeekendBriefingSource(key,layout,owner,stage,link,tuple(rows[-240:]),tuple(effects[-16:]),tuple(notes[-24:]),"archive")


def automatic_briefing(view,memory=None,archives=(),*,simulation=False,archive_pending=False):
    """Descriptive session summary + qualified past tests, no causal cross-FP ranking."""
    from collections import defaultdict
    from setup_knowledge import CONTROLS
    from weekend_intelligence import STAGE_NAMES
    target=target_stage(view)
    if simulation or target is None:
        return AutomaticBriefing("unavailable","Брифинг доступен в последней практике или начале квалификации при подтверждённом LIVE-уик-энде.")
    if view.setup is None or view.setup_metadata is None:
        return AutomaticBriefing("unavailable","Ожидаем свежий сетап из игры.")
    cid=configuration_id(view.setup)
    aux=(view.setup_metadata.get("engine_braking_percent"),view.setup_metadata.get("ballast"))
    assists=(view.context.get("steering_assist"),view.context.get("braking_assist"))
    stages=practice_stages(view,target)
    actual=view.context.get("session_type")
    sources=[s for s in (memory,*archives) if _admissible_source(view,s,target)]
    # Prefer the complete clean archive for its exact session rather than
    # adding its laps to LIVE counts. Preserve actual LIVE decisions separately.
    grouped={};experiments={};notes={}
    for source in sources:
        local=defaultdict(list)
        for l in source.laps:
            if l.stage in stages and l.lap_time_ms and (l.stage!=actual or
                    (l.uid,l.session_link)==(view.session_uid,view.context.get("session_link"))):
                local[l.stage,l.uid,l.session_link].append(l)
        for session,rows in local.items():
            old=grouped.get(session)
            if old is None or source.origin=="archive" and (old[0]!="archive" or len(rows)>len(old[1])):
                grouped[session]=(source.origin,rows)
        for item in source.experiments:
            if item.stage in stages and (item.stage!=actual or (item.uid,item.session_link)==(view.session_uid,view.context.get("session_link"))):
                experiments[item.origin,item.identity]=item
        for n in source.notes:
            if n.stage in stages and (n.stage!=actual or (n.uid,n.session_link)==(view.session_uid,view.context.get("session_link"))):
                notes[n.uid,n.session_link,n.setup_id,n.code,n.region_m]=n
    # Multiple distinct attempts of an earlier nominal stage are ambiguous.
    # Never combine them into one session or silently pick the quickest.
    ambiguous={i for i in stages if len([k for k in grouped if k[0]==i])>1}
    laps=[l for k,(_,ls) in grouped.items() if k[0] not in ambiguous for l in ls]
    def same(l):
        return l.setup_id==cid and l.auxiliary==aux and l.assists==assists and None not in aux+assists
    lines=[f"Подготовка: {SESSION_TYPES.get(target,'Квалификация')}.",
           "Измеренные данные практики, не прогноз времени квалификации."]
    if archive_pending: lines.append("Проверяем сохранённые практики в фоне; сводка уточнится автоматически.")
    for stage in stages:
        rows=[l for l in laps if l.stage==stage]
        name=STAGE_NAMES.get(stage,"Практика")
        if not rows:
            lines.append(f"{name}: "+("несколько несвязанных попыток; результат не объединён." if stage in ambiguous
                else "нет подтверждённых замеров."))
            continue
        best=min(l.lap_time_ms for l in rows)/1000
        exact=[l for l in rows if same(l)]
        fuel=[l.fuel_used_kg for l in rows if l.fuel_used_kg is not None]
        wear=[l.wear_delta_pp for l in rows if l.wear_delta_pp is not None]
        message=(f"{name}: {len(rows)} замеренных кругов, {sum(l.eligible for l in rows)} чистых; "
                 f"лучший замер {best:.3f} с, медиана {median(l.lap_time_ms for l in rows)/1000:.3f} с. "
                 f"На текущих видимых настройках — {len(exact)}.")
        if fuel: message+=f" Расход: медиана {median(fuel):.2f} кг/круг ({len(fuel)} замеров)."
        if wear:
            front=median((w[2]+w[3])/2 for w in wear);rear=median((w[0]+w[1])/2 for w in wear)
            message+=f" Износ за круг: перед {front:.2f}, зад {rear:.2f} п.п. ({len(wear)} замеров)."
        lines.append(message)
    exact=[l for l in laps if same(l)]
    if exact:
        lines.append(f"Текущий сетап: {len(exact)} замеренных кругов с теми же видимыми настройками и помощниками. "
            "Это фактическая история, а не подтверждение оптимальности.")
    else:
        lines.append("На текущем сетапе нет подтверждённых замеров с совпадающими дополнительными настройками и помощниками.")
    past=[e for e in experiments.values() if e.stage not in ambiguous and
          (e.stage,e.uid,e.session_link) in grouped]
    # Retain live decisions rather than duplicate archive observations of
    # the same actual setting pair and parameter.
    live_pairs={(e.stage,e.uid,e.session_link,e.parameter,e.setup_id,e.variant_id)
                for e in past if e.origin=="live" and e.confirmed_after is not None}
    past=[e for e in past if e.origin=="live" or
          (e.stage,e.uid,e.session_link,e.parameter,e.setup_id,e.variant_id) not in live_pairs]
    results=sorted([e for e in past if e.status=="result" and e.confirmed_after is not None],
                   key=lambda e:(e.stage,e.game_seconds))
    unresolved=[e for e in past if e.origin=="live" and (
        e.status!="result" or e.confirmed_after is None or e.outcome in ("inconclusive","compromise","local_only"))]
    if results:
        lines.append("Измеренные изменения:")
        for e in results[-4:]:
            title=CONTROLS[e.parameter].title
            desc=e.detail
            if e.origin=="live":
                for marker in ("Пока оставим","Локально лучше;","Вернись в боксы",
                               "Есть компромисс.","Выигрыш не подтверждён.","В боксы;"):
                    desc=desc.split(marker)[0]
                desc=desc.strip()+" "+{
                    "keep_for_check":"Вариант оставлен для дополнительной проверки.",
                    "revert_for_check":"В тесте прежний вариант показал более полезный результат.",
                    "compromise":"Выявлен компромисс.",
                    "local_only":"Локальное улучшение, общий эффект не подтверждён.",
                    "inconclusive":"Выигрыш не подтверждён."}.get(e.outcome,"")
            lines.append(f"{STAGE_NAMES.get(e.stage,'Практика')} · {title}: {e.before} → {e.confirmed_after}. {desc}")
    if unresolved:
        lines.append("Незавершённые или неоднозначные проверки: "+", ".join(dict.fromkeys(
            CONTROLS[e.parameter].title.lower() for e in unresolved[-4:]))+".")
    final=next((e for e in reversed(results) if cid in (e.setup_id,e.variant_id)
                and e.auxiliary==aux and e.assists==assists and None not in aux+assists),None)
    strategy="Преимущество другого сетапа не установлено. Не меняй настройки вслепую перед квалификацией."
    radio_action="Новое изменение без подтверждения не предлагаю."
    if final and final.weather==view.context.get("weather"):
        title=CONTROLS[final.parameter].title.lower()
        favorable=final.outcome in ("keep_for_check","archive_faster")
        adverse=final.outcome in ("revert_for_check","archive_slower")
        if favorable and cid==final.variant_id or adverse and cid==final.setup_id:
            strategy=f"По проверке «{title}» текущий вариант показал более полезный измеренный результат в практике. При сохранении условий это рабочая основа; преимущество в квалификации не доказано."
            radio_action=f"По проверке «{title}» текущий вариант — рабочая основа."
        elif favorable or adverse:
            # No exact edit, especially not in Q/SQ. Explicitly describe the
            # measured historical alternative, not permission/causation.
            strategy=f"По проверке «{title}» другой фактически испытанный вариант показал более полезный результат в том тесте. Перед изменением проверь условия и доступность в меню; в квалификации не даём команд на изменение."
            radio_action=f"По проверке «{title}» другой вариант показал лучший результат. Проверь вывод в SETUP LAB."
    lines.append(strategy)
    relevant=[n for n in notes.values() if n.stage not in ambiguous and
              (n.stage,n.uid,n.session_link) in grouped and n.setup_id==cid and not n.effect]
    checks={"steering_response":"повтори скорость входа и траекторию",
            "loaded_steering_reversal":"избегай лишних встречных коррекций",
            "exit_throttle_lift":"плавно открывай газ на выходе",
            "brake_reapplication":"держи привычную точку торможения и плавное отпускание педали"}
    check=next((checks[n.code] for n in reversed(relevant) if n.code in checks),None)
    if check: lines.append("На первом быстром круге: "+check+". Это проверка пилотирования, не диагноз сетапа.")
    lines.append("Не переносим результаты между разной погодой, шинами и топливом как A/B. Ревизия болида не подтверждена из UDP; Parc Fermé и доступность регулировок проверяй в игре.")
    if not laps:
        return AutomaticBriefing("collecting" if archive_pending else "insufficient","\n\n".join(lines))
    count=len(laps)
    radio=f"Перед квалификацией. Практик с замерами: {len({l.stage for l in laps})}. Кругов: {count}."
    if exact:
        latest=max(l.stage for l in exact)
        recent=[l for l in exact if l.stage==latest]
        best=min(l.lap_time_ms for l in recent)
        seconds=best/1000
        # A measured anchor on the visible current configuration, not a
        # predicted target. Russian time units are spoken by the voice layer.
        radio+=f" На текущем сетапе в {STAGE_NAMES.get(latest,'практике')} лучший замер — {int(seconds//60)} мин. {seconds%60:.2f} сек."
    else:
        radio+=" Текущие настройки не сопоставлены с замерами практики."
    radio+=" "+radio_action
    if check: radio+=" На быстром круге "+check+"."
    radio=radio if len(radio)<=400 else radio[:radio.rfind(".",0,400)+1]
    evidence=("qualifying_briefing","weekend_measured",f"practice_laps:{count}",f"practice_stages:{len({l.stage for l in laps})}")
    signature=(target,cid,aux,assists,view.context.get("weather"),
               tuple((k,rows[-1].source_end,len(rows)) for k,(_,rows) in sorted(grouped.items())),
               final.identity if final else None,final.outcome if final else None)
    return AutomaticBriefing("evidence","\n\n".join(lines),"" if archive_pending else radio,evidence,signature)
