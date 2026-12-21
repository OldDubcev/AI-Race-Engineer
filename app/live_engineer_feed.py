"""Bounded, local-only LIVE engineer feed from verified measured facts.

Runs on the Tk polling thread outside UDP/SQLite callbacks. These are
observations, not strategy directives; no external model or paid API.
"""
from collections import deque
from dataclasses import dataclass
import math
from measured_race_status import measured_race_status
from live_coaching_rules import assess_live_context
from verified_facts import VerifiedFact


@dataclass(frozen=True)
class EngineerMessage:
    code: str
    priority: int
    title: str
    text: str
    session_key: str
    evidence: tuple[str, ...]
    created_at: float = 0.0
    expires_at: float = float('inf')


class LiveEngineerFeed:
    """Small rolling feed with per-alert cooldown and owner/session reset."""
    def __init__(self, *, capacity=30, cooldown_s=45, ttl_s=60):
        if type(capacity) is not int or not 1 <= capacity <= 100:
            raise ValueError("Invalid message capacity")
        if type(cooldown_s) not in (int, float) or not math.isfinite(cooldown_s) or cooldown_s < 1:
            raise ValueError("Invalid cooldown")
        if type(ttl_s) not in (int, float) or not math.isfinite(ttl_s) or ttl_s < 1:
            raise ValueError("Invalid message TTL")
        self.ttl = float(ttl_s)
        self.messages = deque(maxlen=capacity)
        self.cooldown = float(cooldown_s)
        self._owner = None
        self._emitted = {}
        self._active = set()

    def reset(self):
        self.messages.clear()
        self._emitted.clear()
        self._active.clear()
        self._owner = None

    def update(self, facts, *, now, context_state=None):
        """One bounded verified fact snapshot; stale/unknown clears active alerts.

        No emission happens merely because a channel is absent. A repeated
        low reading cannot spam the feed; it requires both a cooldown and
        an observed recovery before the same alert can re-arm.
        """
        if type(now) not in (int, float) or not math.isfinite(now):
            return ()
        if not isinstance(facts, tuple) or not facts:
            self.messages.clear()
            self._active.clear()
            return ()
        if any(not isinstance(f, VerifiedFact) or f.source != "LIVE"
               or f.confidence != "measured" or f.age_seconds > 1
               or f.age_seconds < 0 for f in facts):
            self.messages.clear()
            self._active.clear()
            return ()
        owners = {(f.profile_key, f.session_key) for f in facts}
        if len(owners) != 1:
            self.reset()
            return ()
        owner = next(iter(owners))
        if self._owner != owner:
            self.reset()
            self._owner = owner
        s = measured_race_status(facts)
        if s is None:
            self.messages.clear()
            self._active.clear()
            return ()
        candidates = []
        if s.ers_percent is not None and s.ers_percent <= 15:
            candidates.append(("LOW_ERS", 2, "Низкий заряд ERS",
                               f"Измеренный запас ERS: {s.ers_percent:.0f}%. "
                               "Доступность энергии ограничена; команда по расходу не рассчитана.",
                               ("ers",)))
        if s.fuel_kg is not None and s.fuel_kg <= 2.0:
            candidates.append(("LOW_FUEL", 1, "Небольшой остаток топлива",
                               f"Измеренное топливо: {s.fuel_kg:.1f} кг. "
                               "Без проверенной дистанции до финиша дефицит не прогнозируем.",
                               ("fuel",)))
        # Coaching consumes only the same owned, verified LIVE context.
        # Different session/profile or missing continuity never leak advice.
        if (context_state is not None
                and context_state.session_key == s.session_key
                and context_state.profile_key == s.profile_key):
            for advice in assess_live_context(context_state):
                candidates.append((
                    advice.code, advice.priority, advice.title_ru,
                    advice.explanation_ru + " " + advice.action_ru
                    + " · Предварительная оценка, условия круга не подтверждены.",
                    advice.supporting_channels))
        present = {c[0] for c in candidates}
        self._active.intersection_update(present)
        # Never leave cards on screen after their verified predicate disappears.
        self.messages = deque((m for m in self.messages
                               if m.code in present and m.expires_at > now),
                              maxlen=self.messages.maxlen)
        produced = []
        for code, priority, title, body, evidence in sorted(candidates, key=lambda x:x[1]):
            if code in self._active:
                continue
            last = self._emitted.get(code)
            self._active.add(code)
            if last is not None and now - last < self.cooldown:
                continue
            message = EngineerMessage(code, priority, title, body,
                                      s.session_key, evidence, now, now + self.ttl)
            self.messages.appendleft(message)
            self._emitted[code] = now
            produced.append(message)
        return tuple(produced)
