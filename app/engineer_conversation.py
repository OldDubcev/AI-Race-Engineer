"""Radio policy: actionable, current, evidence-backed calls, not dashboard narration."""
from collections import deque
from dataclasses import dataclass
import math
import re

from live_engineer_feed import LiveEngineerFeed
from verified_facts import VerifiedFact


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
    measurements: tuple[tuple[str, float], ...] = ()


class EngineerConversation:
    def __init__(self, *, capacity=500, feed=None):
        if type(capacity) is not int or not 20 <= capacity <= 5000:
            raise ValueError("Invalid transcript capacity")
        self.entries = deque(maxlen=capacity)
        self.feed = feed if feed is not None else LiveEngineerFeed()
        self._sequence = 0
        self.reset()

    def reset(self):
        self.entries.clear()
        self.feed.reset()
        self._owner = None
        self._generation = None
        self._rewind = None
        self._last = {}
        self._last_spoke = -math.inf
        self._lap_called = None
        self._previous = {}
        self._observed = {}
        self._since = {}
        self._wear_laps = deque(maxlen=4)
        self._pit_count = None

    def _entry(self, now, lap, simulation, code, priority, text, evidence, measurements=()):
        self._sequence += 1
        profile, session = self._owner
        entry = RadioEntry(self._sequence, float(now), lap, session, profile,
                           code, text, tuple(evidence), priority, bool(simulation), tuple(measurements))
        self.entries.appendleft(entry)
        self._last[code] = now
        self._last_spoke = now
        return entry

    def update(self, facts, *, now, context_state=None, simulation=False):
        if type(now) not in (int, float) or not math.isfinite(now):
            return ()
        if (not isinstance(facts, tuple) or not facts or any(
                not isinstance(f, VerifiedFact) or f.source != "LIVE"
                or f.confidence != "measured" or not f.profile_key or not f.session_key
                or not math.isfinite(f.age_seconds) or not 0 <= f.age_seconds <= 1
                or not math.isfinite(f.value) for f in facts)):
            self.feed.update((), now=now)
            self._previous.clear()
            self._since.clear()
            self._wear_laps.clear()
            # Connection status is visual; a pause is NOT a radio incident.
            return ()
        owners = {(f.profile_key, f.session_key) for f in facts}
        if len(owners) != 1 or len({f.channel for f in facts}) != len(facts):
            return self.update((), now=now)
        profile, generation = next(iter(owners))
        # Production session key = UID:player:generation. Native boundary
        # invalidates analytics, not the chronological conversation.
        native = next((f.value for f in facts if f.channel == "flashback_count"
                       and f.provenance == "native-event-counter"), None)
        owner = (profile, generation.rsplit(":", 1)[0] if native is not None else generation)
        v = {f.channel: f.value for f in facts}
        lap = int(v["lap"]) if "lap" in v and 1 <= v["lap"] <= 255 and v["lap"] == int(v["lap"]) else None
        first = self._owner != owner
        boundary = self._generation != generation
        rewound = not first and native is not None and self._rewind is not None and native > self._rewind
        if first:
            self.reset()
            self._owner = owner
        elif boundary or rewound or (lap is not None and self._previous.get("lap", lap) > lap):
            self.feed.reset()
            self._previous.clear()
            old_safety = self._observed.get("safety")
            self._observed.clear()
            if old_safety is not None:
                self._observed["safety"] = old_safety
            self._since.clear()
            self._wear_laps.clear()
            self._pit_count = None
            self._lap_called = None
        self._generation, self._rewind = generation, native
        self.feed.update(facts, now=now, context_state=context_state)
        if first:
            return (self._entry(now, lap, simulation, "RADIO_ON", 2,
                    "Инженер на связи. Работаем.", ()),)
        if rewound:
            return ()  # FLBK: silence while context rebuilds
        self._previous = v.copy()
        if v.get("result_status") in (3, 4, 5, 6, 7):
            return ()
        candidates = []
        def offer(code, priority, text, evidence, cooldown=90):
            if now - self._last.get(code, -math.inf) >= cooldown:
                candidates.append((priority, code, text, evidence))
        def sustained(code, active, seconds):
            if not active:
                self._since.pop(code, None)
                return False
            self._since.setdefault(code, now)
            return now - self._since[code] >= seconds
        wear = v.get("tyre_wear_max")
        damage = v.get("damage_max")
        reserve = v.get("reserve")
        if wear is not None and wear < 35:
            self._observed.pop("wear", None)
        if damage is not None and damage < 5:
            self._observed.pop("damage", None)
        # No raw ERS percentages or recovery calls: only persistent depletion.
        safety = v.get("safety_car")
        pit = v.get("pit_status")
        green = safety == 0 and pit == 0
        # The game emits the actual race status; no attack in a neutralized race.
        last_safety = self._observed.get("safety")
        if safety is not None:
            self._observed["safety"] = safety
        if safety in (1, 2):
            label = "Сейфти-кар" if safety == 1 else "Виртуальный сейфти-кар"
            if last_safety != safety:
                offer("SAFETY_CAR", 1, label + ". Соблюдай дельту.", ("safety_car",), 75)
        elif safety == 0 and last_safety in (1, 2):
            offer("GREEN_FLAG", 1, "Гонка возобновлена.", ("safety_car",), 75)
        stops = v.get("pit_stops")
        if stops is not None:
            if self._pit_count is None or stops < self._pit_count:
                self._pit_count = stops
            elif stops > self._pit_count and pit == 0:
                offer("PIT_COMPLETE", 2, "Пит-стоп завершён. Прогрей шины перед атакой.", ("pit_stops", "pit_status"), 30)
        age, compound = v.get("age"), v.get("compound")
        if not green or wear is None or age is None or compound is None or lap is None:
            self._wear_laps.clear()
        elif not self._wear_laps or self._wear_laps[-1][0] != lap:
            if self._wear_laps:
                prev = self._wear_laps[-1]
                if (lap != prev[0] + 1 or age != prev[1] + 1 or compound != prev[2]
                        or wear < prev[3]):
                    self._wear_laps.clear()
            self._wear_laps.append((lap, age, compound, wear))
        if green and len(self._wear_laps) >= 3 and wear >= 45 and v.get("total", 0) > lap + 3:
            rates = [b[3]-a[3] for a, b in zip(self._wear_laps, list(self._wear_laps)[1:])]
            if all(1 <= rate <= 15 for rate in rates):
                rate = sum(rates) / len(rates)
                remaining = (68-wear)/rate
                if 0 < remaining <= 3:
                    offer("PIT_APPROACH", 2, "Износ растёт. Если темп сохранится, скоро понадобится пит-стоп. Готовься.",
                          ("tyre_wear_max", "lap", "age", "compound", "total"), 240)
        weather = v.get("weather")
        if weather is not None and weather >= 3 and self._observed.get("wet") is not True:
            offer("RAIN", 1, "Начался дождь. Следи за сцеплением, оцени переход на дождевые шины.", ("weather",), 120)
        if weather is not None and weather < 3:
            self._observed["wet"] = False
        penalties = v.get("penalties")
        if penalties is not None and penalties > self._observed.get("penalties", 0):
            offer("PENALTY", 1, f"Накоплено {penalties:.0f} секунд штрафа. Учитывай на финише.", ("penalties",), 45)
        if penalties is not None and penalties < self._observed.get("penalties", 0):
            self._observed["penalties"] = penalties
        if sustained("energy", green and v.get("ers", 1) <= .05 and v.get("speed", 0) > 80, 8):
            offer("ENERGY_LIMITED", 3, "Энергия на исходе. Дай батарее восстановиться.", ("ers", "speed"), 240)
        if damage is not None and damage >= 15 and damage > self._observed.get("damage", 0) + 10:
            offer("CAR_DAMAGE", 1, "Есть повреждение машины. Оцени управляемость.", ("damage_max",), 75)
        if wear is not None:
            if wear >= 70 and self._observed.get("wear", 0) < 70:
                offer("TYRES_CRITICAL", 1, f"Износ шин уже {wear:.0f} процентов. Береги резину, рассмотри пит-стоп.", ("tyre_wear_max",), 90)
            elif wear >= 55 and self._observed.get("wear", 0) < 55:
                offer("TYRES_WORN", 2, f"Износ шин {wear:.0f} процентов. Контролируй скольжение.", ("tyre_wear_max",), 90)
        if sustained("fuel", reserve is not None and reserve < -.15, 4):
            offer("FUEL_DEFICIT", 1, "По оценке игры не хватает топлива до финиша. Экономь на прямых.", ("reserve",), 120)
        if not green:
            self._since.pop("close_behind", None)
            self._since.pop("close_ahead", None)
        if green and lap is not None and lap >= 2 and lap != self._lap_called:
            behind, ahead = v.get("gap_behind"), v.get("gap_ahead")
            own, peer = v.get("lastlap"), v.get("ahead_lastlap")
            if sustained("close_behind", behind is not None and .1 <= behind <= 1.2, 2):
                offer("DEFEND", 2, f"Сзади машина в {behind:.1f} секунды. Готовься защищаться.", ("gap_behind", "lap"), 130)
            elif ahead is not None and ahead <= 2 and own is not None and peer is not None and 30000 <= own <= 300000 and 450 <= peer - own <= 3500:
                offer("CLOSING", 2, f"До машины впереди {ahead:.1f} секунды. На прошлом круге мы были быстрее на {(peer-own)/1000:.1f} секунды.", ("gap_ahead", "lastlap", "ahead_lastlap"), 115)
            elif sustained("close_ahead", ahead is not None and .1 <= ahead <= 1.2, 2):
                offer("ATTACK", 2, f"До машины впереди {ahead:.1f} секунды. Ищи возможность атаки.", ("gap_ahead", "lap"), 130)
        if not candidates:
            return ()
        priority, code, body, evidence = min(candidates)
        if now - self._last_spoke < (2 if priority == 1 else 14):
            return ()
        if code in ("DEFEND", "CLOSING", "ATTACK"):
            self._lap_called = lap
        if code == "PIT_COMPLETE":
            self._pit_count = stops
        if code in ("SAFETY_CAR", "GREEN_FLAG"):
            self._observed["safety"] = safety
        if code == "RAIN":
            self._observed["wet"] = True
        if code == "PENALTY":
            self._observed["penalties"] = penalties
        if code == "CAR_DAMAGE":
            self._observed["damage"] = damage
        if code.startswith("TYRES"):
            self._observed["wear"] = wear
        # Re-arm damage/wear for a newly repaired car or fresh set.
        body = re.sub(r"(?<=\d)\.(?=\d)", ",", body)
        return (self._entry(now, lap, simulation, code, priority, body, evidence,
                            ((k, v[k]) for k in evidence if k in v)),)
