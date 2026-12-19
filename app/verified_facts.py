"""G4 read-only verified telemetry fact boundary (not wired to LIVE yet).

This module performs no UDP, SQLite, Tk, network or filesystem access.
Facts may only be emitted from a current, explicitly owned LIVE snapshot.
An absent, stale or malformed field is unknown, never guessed.
"""
from dataclasses import dataclass
import math
from typing import Optional


# Deliberately small verified scalar subset; expand only against decoded tests.
SCALAR_UNITS = {
    "speed": "km/h",
    "rpm": "rpm",
    "throttle": "fraction",
    "brake": "fraction",
    "gear": "gear",
    "lap": "lap",
    "position": "position",
}


@dataclass(frozen=True)
class VerifiedFact:
    channel: str
    value: float
    unit: str
    source: str
    session_key: str
    profile_key: str
    observed_at: float
    age_seconds: float
    provenance: str
    confidence: str = "measured"


def from_live_snapshot(snapshot, *, session_key: str, profile_key: str,
                       observed_at: float, now: float,
                       max_age_seconds: float = 1.0) -> tuple[VerifiedFact, ...]:
    """Select current finite scalar values, never infer missing fields.

    The caller owns session/profile validation and passes a monotonic receive
    timestamp, NOT an arbitrary UI render timestamp. A status other than LIVE
    fails closed. No telemetry or identity is persisted or transmitted.
    """
    if not isinstance(session_key, str) or not session_key.strip():
        raise ValueError("A verified session key is required")
    if not isinstance(profile_key, str) or not profile_key.strip():
        raise ValueError("A verified profile key is required")
    if (not isinstance(max_age_seconds, (int, float))
            or isinstance(max_age_seconds, bool)
            or not math.isfinite(max_age_seconds) or max_age_seconds <= 0):
        raise ValueError("Invalid freshness limit")
    if any(not isinstance(t, (int, float)) or isinstance(t, bool)
           or not math.isfinite(t) for t in (observed_at, now)):
        return ()
    age = now - observed_at
    if age < 0 or age > max_age_seconds or getattr(snapshot, "status", None) != "LIVE":
        return ()
    data = getattr(snapshot, "data", None)
    if not isinstance(data, dict):
        return ()
    facts = []
    for channel, unit in SCALAR_UNITS.items():
        value = data.get(channel)
        if (not isinstance(value, (int, float)) or isinstance(value, bool)
                or not math.isfinite(value)):
            continue
        if channel in ("throttle", "brake") and not 0 <= value <= 1:
            continue
        if channel in ("speed", "rpm", "lap", "position") and value < 0:
            continue
        facts.append(VerifiedFact(
            channel=channel, value=float(value), unit=unit, source="LIVE",
            session_key=session_key, profile_key=profile_key,
            observed_at=float(observed_at), age_seconds=float(age),
            provenance="validated-live-snapshot"))
    return tuple(facts)
