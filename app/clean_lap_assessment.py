"""G4 read-only assessment of an already authorized Flashback-clean timeline.

Reuse the existing lap_analytics and strategy calculations, never duplicate
their fuel/tyre/pace models. This is a pure boundary: the Replay owner must
verify the selected profile, archive fingerprint and clean index BEFORE call.
No SQL, socket, Tk, API, profile mutation or user file access occurs here.
"""
from dataclasses import dataclass
import math

from lap_analytics import completed_laps, pace_summary, pace_trend
from strategy import assess as strategy_assess, valid as valid_strategy_state

MAX_ASSESSMENT_ROWS = 100_000


@dataclass(frozen=True)
class CleanLapAssessment:
    profile_id: str
    recording_id: str
    source: str
    completed_laps: int
    best_lap: int | None
    best_lap_ms: int | None
    median_lap_ms: float | None
    pace_trend: tuple
    fuel_samples: int
    fuel_kg_per_lap: float | None
    tyre_samples: int
    wear_pp_per_lap: tuple | None
    excluded_caution_laps: int
    detected_tyreset_transitions: int
    limitations: tuple[str, ...]
    evidence: str = "caller-attested-clean-snapshot-timeline"


def assess_clean_laps(rows, *, profile_id, recording_id,
                      owner_verified=False, clean_index_verified=False):
    """Return observed metrics or None; never accept unverified RAW input.

    This API cannot itself authorize a filesystem source: the caller must
    attest BOTH active ownership and Flashback-clean index verification.
    A negative time/lap jump is rejected rather than silently repaired.
    The existing strategy engine independently handles gaps, neutralizations,
    and tyre-set changes. Without a known safety flag on every frame, fuel
    and wear rates are not published because 'unknown' is not green.
    """
    if not owner_verified or not clean_index_verified:
        return None
    if not isinstance(profile_id, str) or not profile_id.strip():
        return None
    if not isinstance(recording_id, str) or not recording_id.strip():
        return None
    if not isinstance(rows, (list, tuple)) or not 2 <= len(rows) <= MAX_ASSESSMENT_ROWS:
        return None
    previous_clock = None
    previous_lap = None
    known_safety = True
    for entry in rows:
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            return None
        clock, state = entry
        if (type(clock) not in (int, float) or not math.isfinite(clock)
                or (previous_clock is not None and clock < previous_clock)):
            return None
        previous_clock = clock
        if not isinstance(state, dict) or not isinstance(state.get("data"), dict):
            return None
        data = state["data"]
        lap = data.get("lap")
        if type(lap) is not int or not 1 <= lap <= 255:
            return None
        if previous_lap is not None and lap < previous_lap:
            return None
        previous_lap = lap
        if type(data.get("safety")) is not int:
            known_safety = False
    laps = completed_laps(rows)
    pace = pace_summary(laps)
    trend = pace_trend(laps)
    # Only expose strategy estimates when all incoming flags and current
    # snapshot data are known. The legacy assessor remains authoritative.
    strategy = strategy_assess(rows) if known_safety else None
    if strategy and strategy.get("status") != "ok":
        strategy = None
    fuel = strategy["fuel"] if strategy else None
    tyres = strategy["tyres"] if strategy else None
    fuel_rate = fuel.get("kg_per_lap") if fuel else None
    wear_rate = tyres.get("pp_per_lap") if tyres else None
    limits = ["Времена кругов измерены игрой; пит/in/out круги не исключены без подтверждённых маркеров."]
    if not known_safety:
        limits.append("Нет достоверных флагов нейтрализации: расход топлива и износ не рассчитываются.")
    elif not strategy:
        limits.append("Недостаточно проверенных данных состояния шин/топлива для расчёта расхода.")
    if fuel_rate is None:
        limits.append("Недостаточно полных подходящих кругов для оценки расхода топлива.")
    if wear_rate is None:
        limits.append("Недостаточно полных кругов текущего комплекта для оценки износа.")
    if not laps:
        limits.append("Нет подтверждённых переходов между кругами с измеренным временем.")
    return CleanLapAssessment(
        profile_id=profile_id, recording_id=recording_id,
        source="authorized-flashback-clean-replay",
        completed_laps=pace["count"], best_lap=pace["best_lap"],
        best_lap_ms=pace["best_ms"], median_lap_ms=pace["median_ms"],
        pace_trend=tuple((p["lap"], p["time_ms"], p["moving_mean_ms"])
                         for p in trend),
        fuel_samples=fuel["sample_laps"] if fuel else 0,
        fuel_kg_per_lap=fuel_rate,
        tyre_samples=tyres["sample_laps"] if tyres else 0,
        wear_pp_per_lap=tuple(wear_rate) if wear_rate is not None else None,
        excluded_caution_laps=strategy["excluded_caution_laps"] if strategy else 0,
        detected_tyreset_transitions=strategy["pit_transitions_detected"] if strategy else 0,
        limitations=tuple(limits))
