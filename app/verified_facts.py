"""G4 read-only verified telemetry fact boundary (per-channel freshness).

This module performs no UDP, SQLite, Tk, network or filesystem access.
Facts may only be emitted from a current, explicitly owned LIVE snapshot.
An absent, stale or malformed field is unknown, never guessed.
"""
from dataclasses import dataclass
import math
from dynamics_telemetry import UNITS as DYNAMICS_UNITS
from dynamics_telemetry import SETUP_SIGNAL_UNITS


# Deliberately small verified scalar subset; expand only against decoded tests.
SCALAR_UNITS = {
    "session_type_id": "code",
    "speed": "km/h",
    "rpm": "rpm",
    "throttle": "fraction",
    "brake": "fraction",
    "gear": "gear",
    "lap": "lap",
    "position": "position",
    "fuel": "kg",
    "ers": "fraction",
    "lastlap": "ms",
    "age": "laps",
    "compound": "code",
    "tyre_wear_max": "percent",
    "reserve": "laps",
    "total": "laps",
    "gap_ahead": "seconds",
    "gap_behind": "seconds",
    "ahead_lastlap": "ms",
    "behind_lastlap": "ms",
    "damage_max": "percent",
    "weather": "code",
    "safety_car": "code",
    "pit_status": "code",
    "pit_stops": "count",
    "penalties": "seconds",
    "result_status": "code",
}

SCALAR_UNITS.update(DYNAMICS_UNITS)
SCALAR_UNITS.update(SETUP_SIGNAL_UNITS)
# Existing decoder's four-wheel arrays, RL/RR/FL/FR; no synthesized values.
WHEEL_FACTS = {f"tyre_{kind}_{wheel}": (source, index, unit)
               for kind, source, unit in (("surface_temp","surface","C"),
                   ("inner_temp","inner","C"),("wear","wear","percent"))
               for index,wheel in enumerate(("rl","rr","fl","fr"))}
SCALAR_UNITS.update({name: spec[2] for name,spec in WHEEL_FACTS.items()})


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
    data_ages = getattr(snapshot, "data_ages", None)
    if data_ages is not None and not isinstance(data_ages, dict):
        return ()
    facts = _observed_facts(
        data, data_ages=data_ages, age=age, now=now,
        max_age_seconds=max_age_seconds,
        ers_unit=getattr(snapshot, "ers_unit", "fraction"),
        source="LIVE", session_key=session_key, profile_key=profile_key,
        provenance="validated-live-snapshot")
    rewind = getattr(snapshot, "flashback_count", None)
    if type(rewind) is int and rewind >= 0 and facts:
        facts.append(VerifiedFact(
            "flashback_count", float(rewind), "count", "LIVE", session_key,
            profile_key, float(now), 0.0, "native-event-counter"))
    return tuple(facts)



def _observed_facts(data, *, data_ages, age, now, max_age_seconds, ers_unit,
                    source, session_key, profile_key, provenance, channels=None):
    """One scalar validation/normalization policy for observed LIVE and RAW."""
    facts = []
    selected = SCALAR_UNITS.items() if channels is None else (
        (channel, SCALAR_UNITS[channel]) for channel in channels if channel in SCALAR_UNITS)
    for channel, unit in selected:
        if channel == "tyre_wear_max":
            wheel_wear = data.get("wear")
            value = (max(wheel_wear)
                     if isinstance(wheel_wear, (tuple, list))
                     and len(wheel_wear) == 4
                     and all(type(w) in (float, int)
                             and math.isfinite(w) and 0 <= w <= 100
                             for w in wheel_wear) else None)
            age_key = "wear"
        elif channel in WHEEL_FACTS:
            age_key,index,_ = WHEEL_FACTS[channel]
            wheels=data.get(age_key)
            value=(wheels[index] if isinstance(wheels,(tuple,list)) and len(wheels)==4 else None)
            if (type(value) not in (int,float) or not math.isfinite(value)
                    or not (0 <= value <= 100 if age_key=="wear" else 0 < value <= 200)):
                continue
        else:
            value = data.get(channel)
            age_key = channel
        # Extended channels require actual per-channel receive timestamps.
        if (channel in DYNAMICS_UNITS or channel in WHEEL_FACTS) and data_ages is None:
            continue
        channel_age = age
        if data_ages is not None:
            channel_age = data_ages.get(age_key)
            if (not isinstance(channel_age, (int, float))
                    or isinstance(channel_age, bool)
                    or not math.isfinite(channel_age)
                    or channel_age < 0 or channel_age > max_age_seconds):
                continue
        if (not isinstance(value, (int, float)) or isinstance(value, bool)
                or not math.isfinite(value)):
            continue
        if channel == "ers":
            # Never guess from magnitude. 1% and a full store (1.0) overlap.
            unit_in = ers_unit
            if unit_in == "percent":
                if not 0 <= value <= 100:
                    continue
                value = value / 100.0
            elif unit_in != "fraction":
                continue
        if channel in ("throttle", "brake", "ers") and not 0 <= value <= 1:
            continue
        if channel in ("speed", "rpm", "lap", "position", "fuel", "age") and value < 0:
            continue
        # Zero is the decoder's "not measured" sentinel for last lap time.
        # Do not report it as an actual completed lap.
        if channel == "lastlap" and not 0 < value < 3_600_000:
            continue
        if channel == "position" and not 1 <= value <= 24:
            continue
        if channel == "age" and value > 255:
            continue
        if channel in ("gap_ahead", "gap_behind") and not 0 < value < 120:
            continue
        if channel in ("ahead_lastlap", "behind_lastlap") and not 30000 <= value <= 300000:
            continue
        if channel in ("weather", "safety_car", "pit_status", "pit_stops", "penalties", "result_status"):
            limit = {"weather": 5, "safety_car": 3, "pit_status": 2,
                     "pit_stops": 255, "penalties": 255, "result_status": 7}[channel]
            if not 0 <= value <= limit or value != int(value):
                continue
        if channel == "reserve" and not -100 <= value <= 100:
            continue
        if channel == "total" and not 1 <= value <= 255:
            continue
        if channel in ("tyre_wear_max", "damage_max") and not 0 <= value <= 100:
            continue
        if channel == "compound" and (type(value) is not int or value not in (7, 8, 16, 17, 18)):
            continue
        facts.append(VerifiedFact(
            channel=channel, value=float(value), unit=unit, source=source,
            session_key=session_key, profile_key=profile_key,
            observed_at=float(now - channel_age), age_seconds=float(channel_age),
            provenance=provenance))
    return facts


def from_replay_observation(data, *, session_key, profile_key, game_seconds,
                            recording_id, sequence, channels=None):
    """For verified retained packets from the owned clean Replay reader.

    All values come from this packet, not an interpolated multi-packet state.
    observed_at uses game time, not the LIVE monotonic clock.
    """
    if (not all(isinstance(v, str) and v.strip()
                for v in (session_key, profile_key, recording_id))
            or type(sequence) is not int or sequence < 1
            or type(game_seconds) not in (int, float)
            or not math.isfinite(game_seconds) or game_seconds < 0
            or not isinstance(data, dict)):
        return ()
    return tuple(_observed_facts(
        data, data_ages={k: 0.0 for k in data}, age=0.0,
        now=game_seconds, max_age_seconds=1.0, ers_unit="percent",
        source="REPLAY", session_key=session_key, profile_key=profile_key,
        provenance=f"clean-raw:{recording_id}:{sequence}", channels=channels))



def from_live_raw_observation(data, *, session_key, profile_key, game_seconds,
                              recording_id, sequence, channels=None):
    """Owned live packet evidence in game-clock domain, never a Replay fact
    or a wall-clock LIVE dashboard fact.
    """
    if (not all(isinstance(v,str) and v.strip() for v in (session_key,profile_key,recording_id))
            or type(sequence) is not int or sequence<1 or type(game_seconds) not in (int,float)
            or not math.isfinite(game_seconds) or game_seconds<0 or not isinstance(data,dict)):
        return ()
    return tuple(_observed_facts(data,data_ages={k:0.0 for k in data},age=0.,
        now=game_seconds,max_age_seconds=1.,ers_unit="percent",source="LIVE_RAW",
        session_key=session_key,profile_key=profile_key,
        provenance=f"live-raw:{recording_id}:{sequence}",channels=channels))
