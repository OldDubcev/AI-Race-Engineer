"""ARE 0.9.3 G4-B: conservative Russian LIVE coaching from measured trends.

No second calculator: the existing strategy.assess() is the only module that
forecasts fuel and tyres on qualified green laps. LIVE UDP currently lacks
validated safety, pit and lap-validity qualifiers, so the feed deliberately
reports ONLY repeated boundary observations, never a finish forecast,
pit-window or corner-specific driving diagnosis.
"""
from dataclasses import dataclass
import math
import statistics

from live_race_context import LiveRaceContextState


@dataclass(frozen=True)
class ContextAdvice:
    code: str
    priority: int
    title_ru: str
    explanation_ru: str
    action_ru: str
    profile_key: str
    session_key: str
    lap: int
    supporting_channels: tuple[str, ...]
    observed_laps: tuple[int, ...]
    confidence: str = "предварительная"
    caveat: str = "Не подтверждены зелёные круги, пит-стопы и условия трассы."


def assess_live_context(state: LiveRaceContextState) -> tuple[ContextAdvice, ...]:
    """Deterministic, fail-closed local suggestions from consecutive snapshots.

    Three *observed* transitions are needed for trend detection. No advice
    if there was a source reset, missing values or an apparent tyre change.
    The recommendations describe measurements, not causal explanations.
    """
    if not isinstance(state, LiveRaceContextState) or not state.session_key             or not state.profile_key or state.evidence_quality != "boundary-observations-only":
        return ()
    boundaries = state.boundaries[-4:]
    # Short races must not be forced to run four laps merely to expose an
    # *observation*. Two adjacent, same-stint boundaries can support a
    # narrowly worded measurement, never a race strategy prediction.
    if 2 <= len(boundaries) < 4:
        a, b = boundaries[-2:]
        if (a.lap + 1 != b.lap or a.observed_at >= b.observed_at
                or state.current_lap != b.lap
                or a.tyre_compound is None or a.tyre_age_laps is None
                or b.tyre_compound != a.tyre_compound
                or b.tyre_age_laps != a.tyre_age_laps + 1):
            return ()
        short = []
        if (a.ers_percent is not None and b.ers_percent is not None
                and 0 <= b.ers_percent <= 40
                and 0 <= a.ers_percent <= 100
                and a.ers_percent - b.ers_percent >= 18):
            short.append(ContextAdvice(
                code="EARLY_ERS_DROP", priority=2,
                title_ru="Измерено заметное снижение ERS",
                explanation_ru=(f"Между кругами {a.lap} и {b.lap} заряд ERS "
                                f"снизился с {a.ers_percent:.0f}% до {b.ers_percent:.0f}%."),
                action_ru="Проверь запас ERS перед следующей атакой.",
                profile_key=state.profile_key, session_key=state.session_key,
                lap=b.lap, supporting_channels=("ers", "lap", "age", "compound"),
                observed_laps=(a.lap, b.lap)))
        if (a.tyre_wear_max_percent is not None
                and b.tyre_wear_max_percent is not None
                and 0 <= a.tyre_wear_max_percent <= 100
                and 35 <= b.tyre_wear_max_percent <= 100
                and 12 <= b.tyre_wear_max_percent - a.tyre_wear_max_percent <= 35):
            short.append(ContextAdvice(
                code="EARLY_TYRE_WEAR", priority=2,
                title_ru="Измерен рост износа шин",
                explanation_ru=(f"Максимальный износ между кругами {a.lap} и {b.lap} "
                                f"вырос с {a.tyre_wear_max_percent:.0f}% "
                                f"до {b.tyre_wear_max_percent:.0f}%."),
                action_ru="Следи за состоянием шин; пит-окно не рассчитано.",
                profile_key=state.profile_key, session_key=state.session_key,
                lap=b.lap, supporting_channels=("tyre_wear_max", "lap", "age", "compound"),
                observed_laps=(a.lap, b.lap)))
        return tuple(short)
    if len(boundaries) != 4:
        return ()
    if (any(b.lap <= 0 or not math.isfinite(b.observed_at) for b in boundaries)
            or any(b.lap != a.lap + 1 or b.observed_at <= a.observed_at
                   for a, b in zip(boundaries, boundaries[1:]))
            or state.current_lap != boundaries[-1].lap):
        return ()
    # Tyre compound/age are required to rule out an apparent replacement.
    # This still does NOT prove no pit-stop or a valid green lap.
    if any(b.tyre_age_laps is None or b.tyre_compound is None
           for b in boundaries):
        return ()
    if any(b.tyre_compound != a.tyre_compound
           or b.tyre_age_laps != a.tyre_age_laps + 1
           for a, b in zip(boundaries, boundaries[1:])):
        return ()
    result = []
    laps = tuple(b.lap for b in boundaries)

    ers = [b.ers_percent for b in boundaries]
    if all(v is not None and math.isfinite(v) and 0 <= v <= 100 for v in ers):
        losses = [a - b for a, b in zip(ers, ers[1:])]
        if all(d >= 4 for d in losses) and sum(losses) >= 18 and ers[-1] <= 40:
            result.append(ContextAdvice(
                code="ERS_DECLINING", priority=2,
                title_ru="Запас ERS снижается несколько кругов",
                explanation_ru=(
                    f"На трёх последовательных переходах заряд снизился "
                    f"с {ers[0]:.0f}% до {ers[-1]:.0f}% "
                    f"(−{sum(losses):.0f} п.п.)."),
                action_ru="Если планируешь атаку, проверь возможности восстановления ERS.",
                profile_key=state.profile_key, session_key=state.session_key,
                lap=laps[-1], supporting_channels=("ers", "lap", "age", "compound"),
                observed_laps=laps))

    fuel = [b.fuel_kg for b in boundaries]
    if all(v is not None and math.isfinite(v) and 0 <= v <= 200 for v in fuel):
        deltas = [a - b for a, b in zip(fuel, fuel[1:])]
        # Non-refill positive boundaries; still NOT green-lap consumption.
        if (all(.2 <= d <= 8 for d in deltas)
                and statistics.median(deltas) >= 1.5
                and fuel[-1] <= 9):
            result.append(ContextAdvice(
                code="FUEL_TREND", priority=1,
                title_ru="Проверь расход топлива",
                explanation_ru=(
                    f"По трём наблюдаемым переходам расход менялся "
                    f"на {statistics.median(deltas):.2f} кг за круг "
                    f"(медиана). Остаток {fuel[-1]:.1f} кг."),
                action_ru=(
                    "Сверь запас с дистанцией в игре. Прогноз до финиша "
                    "без подтверждённых условий не рассчитан."),
                profile_key=state.profile_key, session_key=state.session_key,
                lap=laps[-1], supporting_channels=("fuel", "lap", "age", "compound"),
                observed_laps=laps))

    wear = [b.tyre_wear_max_percent for b in boundaries]
    if all(v is not None and math.isfinite(v) and 0 <= v <= 100 for v in wear):
        changes = [b - a for a, b in zip(wear, wear[1:])]
        if (all(1 <= d <= 20 for d in changes)
                and sum(changes) >= 9 and wear[-1] >= 35):
            result.append(ContextAdvice(
                code="TYRE_WEAR_RISING", priority=2,
                title_ru="Износ шин растёт",
                explanation_ru=(
                    f"Максимальный измеренный износ за три перехода "
                    f"вырос с {wear[0]:.0f}% до {wear[-1]:.0f}%."),
                action_ru=(
                    "Постарайся снизить нагрузку на шины и следи за их "
                    "температурой. Пит-окно не рассчитано."),
                profile_key=state.profile_key, session_key=state.session_key,
                lap=laps[-1],
                supporting_channels=("tyre_wear_max", "age", "compound", "lap"),
                observed_laps=laps))

    return tuple(sorted(result, key=lambda a: (a.priority, a.code)))
