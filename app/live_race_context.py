"""ARE 0.9.3 G4-A: bounded, read-only LIVE session context.

This is NOT a tyre/pace strategy engine and does not issue race advice.
Consumes already owner-verified VerifiedFact tuples on the existing Tk
polling thread. Never binds UDP, calls SQLite, or requests an external API.

Boundary samples are observations, NOT confirmed green/valid complete laps:
those require native safety/validity/pit/flashback evidence in block B.
"""
from collections import deque
from dataclasses import dataclass
import math

from verified_facts import VerifiedFact


@dataclass(frozen=True)
class LapBoundary:
    lap: int
    observed_at: float
    fuel_kg: float | None
    ers_percent: float | None
    last_lap_ms: int | None
    evidence: tuple[str, ...]
    tyre_age_laps: int | None = None
    tyre_wear_max_percent: float | None = None
    tyre_compound: int | None = None


@dataclass(frozen=True)
class LiveRaceContextState:
    session_key: str | None
    profile_key: str | None
    current_lap: int | None
    boundaries: tuple[LapBoundary, ...]
    observed_fuel_deltas_kg: tuple[float, ...]
    evidence_quality: str
    reset_reason: str | None

    @property
    def intervals_observed(self):
        return len(self.observed_fuel_deltas_kg)


class LiveRaceContext:
    """Bounded observational memory; no claims about green or valid laps.

    - Per-channel receiver timestamps prevent stale packet-family promotion.
    - Exactly one anchor per observed lap; no interpolation across skipped laps.
    - A rewind/clock rollback resets history, never stitches Flashback.
    - A gap/loss of verified LIVE data invalidates existing context.
    - Duplicate UI polls don't create synthetic samples.
    """

    def __init__(self, *, capacity=16, max_gap_s=3.0, max_field_age_s=1.0):
        if type(capacity) is not int or not 3 <= capacity <= 128:
            raise ValueError("capacity must be 3..128")
        for label, value in (("max_gap_s", max_gap_s),
                             ("max_field_age_s", max_field_age_s)):
            if (type(value) not in (int, float) or not math.isfinite(value)
                    or value <= 0):
                raise ValueError("Invalid " + label)
        self.capacity = capacity
        self.max_gap_s = float(max_gap_s)
        self.max_field_age_s = float(max_field_age_s)
        self._boundaries = deque(maxlen=capacity)
        self._owner = None
        self._last_now = None
        self._last_lap_observed = None
        self._last_lap = None
        self._last_seen = None
        self._reset_reason = None

    def reset(self, reason="unavailable"):
        self._boundaries.clear()
        self._owner = None
        self._last_now = None
        self._last_lap_observed = None
        self._last_lap = None
        self._last_seen = None
        self._reset_reason = reason

    def snapshot(self):
        deltas = []
        prev = None
        for anchor in self._boundaries:
            if (prev is not None and anchor.lap == prev.lap + 1
                    and prev.fuel_kg is not None and anchor.fuel_kg is not None):
                change = prev.fuel_kg - anchor.fuel_kg
                # These are observed boundary deltas, NOT a valid fuel model.
                if 0.02 <= change <= 8:
                    deltas.append(round(change, 5))
            prev = anchor
        return LiveRaceContextState(
            session_key=self._owner[1] if self._owner else None,
            profile_key=self._owner[0] if self._owner else None,
            current_lap=self._last_lap,
            boundaries=tuple(self._boundaries),
            observed_fuel_deltas_kg=tuple(deltas),
            evidence_quality="boundary-observations-only" if self._owner
                             else "unknown",
            reset_reason=self._reset_reason)

    def update(self, facts, *, now):
        """Read one coherent owned snapshot and return immutable state."""
        if type(now) not in (int, float) or not math.isfinite(now):
            self.reset("clock-invalid")
            return self.snapshot()
        if self._last_now is not None and now < self._last_now:
            self.reset("clock-rewind")
        self._last_now = float(now)
        if not isinstance(facts, tuple) or not facts:
            self.reset("signal-unavailable")
            return self.snapshot()
        if any(not isinstance(f, VerifiedFact) or f.source != "LIVE"
               or f.confidence != "measured" or not f.profile_key
               or not f.session_key or not math.isfinite(f.observed_at)
               or not math.isfinite(f.age_seconds)
               or f.age_seconds < 0 or f.observed_at > now + 0.01
               for f in facts):
            self.reset("invalid-provenance")
            return self.snapshot()
        # A stale ancillary channel cannot refresh itself or poison an
        # otherwise current lap boundary. Reject it alone; stale lap data
        # will cause a deliberate loss of continuity below.
        fresh = tuple(f for f in facts
                      if f.age_seconds <= self.max_field_age_s
                      and now - f.observed_at <= self.max_field_age_s + .01)
        owners = {(f.profile_key, f.session_key) for f in facts}
        if len(owners) != 1:
            self.reset("mixed-session")
            return self.snapshot()
        owner = next(iter(owners))
        if self._owner is not None and self._owner != owner:
            self.reset("session-changed")
        if self._last_seen is not None and now - self._last_seen > self.max_gap_s:
            self.reset("signal-gap")
        self._owner = owner
        self._last_seen = float(now)
        unique = {}
        for f in fresh:
            if f.channel in unique:
                self.reset("duplicate-channel")
                return self.snapshot()
            unique[f.channel] = f
        lap_fact = unique.get("lap")
        if lap_fact is None or not lap_fact.value.is_integer() or not 1 <= lap_fact.value <= 255:
            # Unknown lap invalidates continuity, but never guesses it.
            self._boundaries.clear()
            self._last_lap = None
            self._last_lap_observed = None
            self._reset_reason = "lap-unavailable"
            return self.snapshot()
        lap = int(lap_fact.value)
        stamp = lap_fact.observed_at
        if self._last_lap_observed is not None and stamp < self._last_lap_observed - 0.01:
            self.reset("out-of-order-lap")
            self._owner = owner
        if self._last_lap is not None and lap < self._last_lap:
            self.reset("flashback-or-restart")
            self._owner = owner
        if self._last_lap is not None and lap > self._last_lap + 1:
            self._boundaries.clear()
            self._reset_reason = "missing-lap"
        # Some packet families keep updating while the lap packet has not.
        # Avoid creating an anchor from stale lap metadata.
        if self._last_lap == lap:
            self._last_lap_observed = max(
                self._last_lap_observed if self._last_lap_observed is not None else stamp, stamp)
            return self.snapshot()
        def value(channel, lo, hi):
            f = unique.get(channel)
            if f is None or not lo <= f.value <= hi:
                return None
            # All per-lap boundary fields must reflect the lap crossing, not
            # a different packet observed long before this particular lap.
            if abs(f.observed_at - stamp) > self.max_field_age_s:
                return None
            return f.value
        fuel = value("fuel", 0, 200)
        ers = value("ers", 0, 1)
        lastlap = value("lastlap", 1, 3599999)
        tyre_age = value("age", 0, 255)
        tyre_compound = value("compound", 0, 255)
        wear = value("tyre_wear_max", 0, 100)
        # A tyre set can be replaced without a new compound. Either
        # decreasing age or decreasing measured wear breaks the stint.
        if self._boundaries:
            previous = self._boundaries[-1]
            changed = (
                tyre_compound is not None
                and previous.tyre_compound is not None
                and int(tyre_compound) != previous.tyre_compound
            ) or (
                tyre_age is not None
                and previous.tyre_age_laps is not None
                and tyre_age < previous.tyre_age_laps
            ) or (
                wear is not None
                and previous.tyre_wear_max_percent is not None
                and wear < previous.tyre_wear_max_percent - 1.5
            )
            if changed:
                self._boundaries.clear()
                self._reset_reason = "tyre-set-changed"
        boundary = LapBoundary(
            lap=lap, observed_at=stamp, fuel_kg=fuel,
            ers_percent=round(ers * 100, 4) if ers is not None else None,
            last_lap_ms=int(lastlap) if lastlap is not None
                            and lastlap.is_integer() else None,
            evidence=tuple(name for name, val in
                           (("lap", lap), ("fuel", fuel), ("ers", ers),
                            ("lastlap", lastlap), ("age", tyre_age),
                            ("compound", tyre_compound),
                            ("tyre_wear_max", wear)) if val is not None),
            tyre_age_laps=int(tyre_age) if tyre_age is not None
                          and tyre_age.is_integer() else None,
            tyre_compound=int(tyre_compound) if tyre_compound is not None
                          and tyre_compound.is_integer() else None,
            tyre_wear_max_percent=wear)
        self._boundaries.append(boundary)
        self._last_lap = lap
        self._last_lap_observed = stamp
        self._reset_reason = None
        return self.snapshot()
