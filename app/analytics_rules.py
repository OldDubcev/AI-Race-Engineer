"""Pure G4 observational driving-state rules. Not a strategy/AI advisor.

Consumes only owner-verified scalar facts from one LIVE snapshot. Results
describe measured controls; they do not infer intent, tyre life, pace or setup.
"""
from dataclasses import dataclass
from verified_facts import VerifiedFact


@dataclass(frozen=True)
class DrivingObservation:
    code: str
    text_ru: str
    session_key: str
    profile_key: str
    evidence_channels: tuple[str, ...]
    confidence: str = "measured"


def driving_observations(facts: tuple[VerifiedFact, ...]) -> tuple[DrivingObservation, ...]:
    """Return at most one measured pedal-state observation for one owner."""
    if not isinstance(facts, tuple) or not facts:
        return ()
    if any(not isinstance(f, VerifiedFact) or f.source != "LIVE"
           or f.confidence != "measured" for f in facts):
        return ()
    ownership = {(f.session_key, f.profile_key) for f in facts}
    if len(ownership) != 1:
        return ()
    values = {f.channel: f.value for f in facts}
    if "throttle" not in values or "brake" not in values:
        return ()
    throttle, brake = values["throttle"], values["brake"]
    if not 0 <= throttle <= 1 or not 0 <= brake <= 1:
        return ()
    if brake >= .2:
        code, message = "BRAKING", "Нажата педаль тормоза"
    elif throttle >= .2:
        code, message = "THROTTLE", "Нажата педаль газа"
    else:
        code, message = "NEUTRAL_PEDALS", "Газ и тормоз почти отпущены"
    session_key, profile_key = next(iter(ownership))
    return (DrivingObservation(
        code=code, text_ru=message, session_key=session_key,
        profile_key=profile_key,
        evidence_channels=("throttle", "brake")),)
