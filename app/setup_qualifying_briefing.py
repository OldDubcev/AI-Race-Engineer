"""Read-only pre-qualifying evidence briefing, never garage permission.

The caller supplies verified, owner-bound practice reports and an explicitly
selected, recomputed experiment. No new receiver, scan, prediction or writes.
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
