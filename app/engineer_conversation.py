"""Single owned stream of LIVE radio messages: newest first, never erase history.

All text originates from validated sensor rules. This is deterministic local
dialogue, NOT a language model, prediction, voice capture, or another UDP owner.
A vanished live alert is a *new* fact only when a current verified recovery
reading supports it. The session transcript remains readable after signal loss.
"""
from collections import deque
from dataclasses import dataclass
import math

from live_engineer_feed import LiveEngineerFeed
from measured_race_status import measured_race_status
from verified_facts import VerifiedFact

_VARIANTS = {
    "LOW_ERS": (
        "Заряд ERS снизился. Сейчас {value:.0f}%. Лучше восстановить энергию.",
        "Обрати внимание на ERS: осталось {value:.0f}%. Перед атакой проверь заряд.",
    ),
    "LOW_FUEL": (
        "Топлива осталось {value:.1f} кг. Сверь запас с дистанцией в игре.",
        "Проверь топливо: сейчас {value:.1f} кг. До финиша запас не прогнозирую.",
    ),
}


@dataclass(frozen=True)
class RadioEntry:
    sequence: int
    created_at: float
    lap: int | None
    session_key: str
    profile_key: str
    code: str
    text: str
    evidence: tuple[str, ...]
    priority: int
    simulation: bool


class EngineerConversation:
    """In-memory, bounded per-session radio transcript; consumer of one feed.

    - Newest-first chronology, *not* priority ordering or TTL display.
    - Emit one welcome per verified owner/session, no synthetic race advice.
    - Preserve events after recovery or signal loss; avoid repeated joins.
    - Drain return value to TTS ONCE; rendering/history never retriggers TTS.
    """
    def __init__(self, *, capacity=500, feed=None):
        if type(capacity) is not int or not 20 <= capacity <= 5000:
            raise ValueError("Invalid transcript capacity")
        self.entries = deque(maxlen=capacity)
        self.feed = feed if feed is not None else LiveEngineerFeed()
        self._owner = None
        self._sequence = 0
        self._prev_codes = set()
        self._had_signal = False
        self._last_summary_lap = None

    def _append(self, *, now, code, text, priority=2, evidence=(),
                lap=None, simulation=False):
        self._sequence += 1
        profile, session = self._owner
        entry = RadioEntry(
            self._sequence, float(now), lap, session, profile, code,
            text, tuple(evidence), priority, bool(simulation))
        self.entries.appendleft(entry)
        return entry

    @staticmethod
    def _lap(facts):
        for fact in facts:
            if (fact.channel == "lap" and type(fact.value) in (int, float)
                    and math.isfinite(fact.value) and 1 <= fact.value <= 255
                    and fact.value == int(fact.value)):
                return int(fact.value)
        return None

    def reset(self):
        self.entries.clear()
        self.feed.reset()
        self._owner = None
        self._prev_codes.clear()
        self._had_signal = False
        self._last_summary_lap = None

    def update(self, facts, *, now, context_state=None, simulation=False):
        if type(now) not in (int, float) or not math.isfinite(now):
            return ()
        if (not isinstance(facts, tuple) or not facts
                or any(not isinstance(f, VerifiedFact) or
                       f.source != "LIVE" or f.confidence != "measured"
                       or not f.profile_key or not f.session_key
                       or not math.isfinite(f.age_seconds)
                       or not 0 <= f.age_seconds <= 1 for f in facts)):
            self.feed.update((), now=now)
            if self._owner is not None and self._had_signal:
                self._had_signal = False
                self._prev_codes.clear()
                return (self._append(
                    now=now, code="SIGNAL_LOST", priority=1, simulation=simulation,
                    text="Связь с телеметрией потеряна. Пока новых рекомендаций не даю."),)
            return ()

        owners = {(f.profile_key, f.session_key) for f in facts}
        if len(owners) != 1:
            return self.update((), now=now, simulation=simulation)
        owner = next(iter(owners))
        new = []
        if self._owner != owner:
            self.reset()
            self._owner = owner
        lap = self._lap(facts)
        if not self._had_signal:
            self._had_signal = True
            new.append(self._append(
                now=now, code="RADIO_ON", priority=2, lap=lap,
                simulation=simulation,
                text=("Тестовая телеметрия подключена. Это симуляция, не реальная гонка."
                      if simulation else
                      "На связи, инженер. Телеметрию получаю, работаем.")))
        produced = self.feed.update(facts, now=now, context_state=context_state)
        current_codes = set(self.feed._active)
        status = measured_race_status(facts)
        # Recovery is an evidence-backed event, not a rewrite of earlier text.
        if status is not None and "LOW_ERS" in self._prev_codes:
            charge = status.ers_percent
            if charge is not None and charge >= 35:
                new.append(self._append(
                    now=now, code="ERS_RECOVERED", priority=2,
                    lap=lap, simulation=simulation, evidence=("ers",),
                    text=f"Отлично, ERS восстановился до {charge:.0f}%. Запас энергии снова есть."))
        self._prev_codes = current_codes
        if lap is not None and lap % 2 == 0 and (produced or new):
            self._last_summary_lap = lap
        # A real engineer also provides occasional grounded status, rather
        # than only speaking when something has become abnormal. This is a
        # neutral measurement report, NEVER a weather/tyre strategy claim.
        if (not produced and not new and lap is not None and lap >= 2
                and lap % 2 == 0 and lap != self._last_summary_lap
                and status is not None
                and status.ers_percent is not None
                and status.fuel_kg is not None):
            variants = (
                f"Круг {lap}. ERS {status.ers_percent:.0f} процентов, "
                f"топливо {status.fuel_kg:.1f} килограмма. Продолжаю следить.",
                f"По данным на круге {lap}: заряд ERS {status.ers_percent:.0f} процентов, "
                f"топлива {status.fuel_kg:.1f} килограмма. На связи.",
            )
            new.append(self._append(
                now=now, code="LAP_STATUS", priority=2,
                lap=lap, simulation=simulation, evidence=("ers", "fuel", "lap"),
                text=variants[(lap // 2) % len(variants)]))
            self._last_summary_lap = lap
        for msg in produced:
            body = msg.text
            # Constrained varied speech; never turn unknown signals into claims.
            if status is not None and msg.code in _VARIANTS:
                value = (status.ers_percent if msg.code == "LOW_ERS"
                         else status.fuel_kg)
                if value is not None:
                    body = _VARIANTS[msg.code][self._sequence % 2].format(value=value)
            new.append(self._append(
                now=now, code=msg.code, priority=msg.priority,
                text=body, evidence=msg.evidence,
                lap=lap, simulation=simulation))
        return tuple(new)
