"""G4 measured race status from owner-verified LIVE facts.

No advice, predictions, tire degradation claims, network access, or archive IO.
A lap time is *reported by the game*, not asserted as a valid green lap.
"""
from dataclasses import dataclass
from verified_facts import VerifiedFact


@dataclass(frozen=True)
class MeasuredRaceStatus:
    session_key: str
    profile_key: str
    fuel_kg: float | None
    ers_percent: float | None
    tyre_age_laps: int | None
    last_lap_ms: int | None
    lap: int | None
    evidence_channels: tuple[str, ...]
    confidence: str = "measured"


def measured_race_status(facts: tuple[VerifiedFact, ...]) -> MeasuredRaceStatus | None:
    """Return strictly observed current measurements from one owned session.

    Per-channel ages and packet provenance must already be validated by the
    LIVE facts boundary; stale values never enter this function. No attempt
    is made to infer tyre compound, last lap validity, expected fuel usage,
    optimal ERS deployment, race strategy, or remaining laps.
    """
    if not isinstance(facts, tuple) or not facts:
        return None
    if any(not isinstance(f, VerifiedFact) or f.source != "LIVE"
           or f.confidence != "measured"
           or not f.session_key or not f.profile_key for f in facts):
        return None
    owner = {(f.session_key, f.profile_key) for f in facts}
    if len(owner) != 1:
        return None
    values = {}
    for f in facts:
        if f.channel in values:
            return None  # Duplicate values are ambiguous, not "latest wins".
        values[f.channel] = f.value
    def measured(name, minimum, maximum):
        v = values.get(name)
        return v if isinstance(v, (int, float)) and minimum <= v <= maximum else None

    fuel = measured("fuel", 0, 200)
    ers = measured("ers", 0, 1)
    age = measured("age", 0, 255)
    last = measured("lastlap", 1, 3_599_999)
    lap = measured("lap", 1, 255)
    age = int(age) if age is not None and age.is_integer() else None
    last = int(last) if last is not None and last.is_integer() else None
    lap = int(lap) if lap is not None and lap.is_integer() else None
    if all(x is None for x in (fuel, ers, age, last, lap)):
        return None
    session_key, profile_key = next(iter(owner))
    evidence = tuple(name for name, value in
                     (("fuel", fuel), ("ers", ers), ("age", age),
                      ("lastlap", last), ("lap", lap)) if value is not None)
    return MeasuredRaceStatus(
        session_key=session_key, profile_key=profile_key,
        fuel_kg=fuel, ers_percent=ers * 100 if ers is not None else None,
        tyre_age_laps=age, last_lap_ms=last, lap=lap,
        evidence_channels=evidence)
