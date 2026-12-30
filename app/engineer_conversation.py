"""Radio policy: actionable, current, evidence-backed calls, not dashboard narration."""
from collections import deque
from dataclasses import dataclass
import math
import re

from live_engineer_feed import LiveEngineerFeed
from verified_facts import VerifiedFact


# Tactical ERS thresholds are tuned heuristics, not an optimal deployment
# model or the game's detection-line entitlement. A charge alone is not advice.
ERS_TACTICAL = frozenset(("ERS_BUILD_ATTACK", "ERS_BUILD_DEFENCE", "ERS_ATTACK_READY"))
ERS_CODES = ERS_TACTICAL | {"ENERGY_LIMITED"}
RACE_ONLY = ERS_TACTICAL | {"DEFEND", "ATTACK", "CLOSING", "PIT_APPROACH", "FUEL_DEFICIT", "GREEN_FLAG", "PENALTY"}

def race_context_confirmed(values):
    return values.get("session_type_id") in (15, 16, 17)


# Spoken cardinal numerals for measured radio values. The numeric evidence
# in RadioEntry.measurements remains unchanged. Do not rely on TTS parsing
# decimal separators or inflecting a bare digit in Russian.
_SMALL = ("ноль", "один", "два", "три", "четыре", "пять", "шесть", "семь",
          "восемь", "девять", "десять", "одиннадцать", "двенадцать", "тринадцать",
          "четырнадцать", "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать")
_TENS = ("", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят",
         "семьдесят", "восемьдесят", "девяносто")
_HUNDREDS = ("", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот",
             "семьсот", "восемьсот", "девятьсот")


def _cardinal(n, *, feminine=False, accusative=False):
    if not 0 <= n <= 999:
        return str(n)  # defensive fallback; radio measurements are bounded
    words = []
    hundreds, rest = divmod(n, 100)
    if hundreds:
        words.append(_HUNDREDS[hundreds])
    if rest >= 20:
        tens, rest = divmod(rest, 10)
        words.append(_TENS[tens])
    if rest or not words:
        if feminine and rest == 1:
            words.append("одну" if accusative else "одна")
        elif feminine and rest == 2:
            words.append("две")
        else:
            words.append(_SMALL[rest])
    return " ".join(words)


def _plural_index(n):
    if 11 <= n % 100 <= 14:
        return 2
    return 0 if n % 10 == 1 else 1 if n % 10 in (2, 3, 4) else 2


def radio_count(value, forms, *, feminine=False, accusative=False):
    n = int(round(value))
    return _cardinal(n, feminine=feminine, accusative=accusative) + " " + forms[_plural_index(n)]


def radio_seconds(value, *, accusative=False):
    """Round exactly as one-decimal telemetry; pronounce the result naturally."""
    whole, tenth = (int(part) for part in f"{max(0., value):.1f}".split("."))
    forms = ("секунду" if accusative else "секунда", "секунды", "секунд")
    if not tenth:
        return radio_count(whole, forms, feminine=True, accusative=accusative)
    if whole == 0 and tenth == 5:
        return "полсекунды"
    fraction = (_cardinal(tenth, feminine=True, accusative=accusative) +
                (" десятую" if accusative else " десятая") if tenth == 1 else
                _cardinal(tenth, feminine=True) + " десятых")
    if whole == 0:
        return fraction + " секунды"
    return radio_count(whole, forms, feminine=True, accusative=accusative) + " и " + fraction


# Speech-only rendering. Journal, UI and evidence remain numeric.

_NUM=r"[+−-]?\d+(?:[.,]\d+)?"
_UNITS={
    "секунда":(("секунда","секунды","секунд"),True),
    "минута":(("минута","минуты","минут"),True),
    "процент":(("процент","процента","процентов"),False),
    "процентный пункт":(("процентный пункт","процентных пункта","процентных пунктов"),False),
    "градус":(("градус","градуса","градусов"),False),
    "килограмм":(("килограмм","килограмма","килограммов"),False),
    "грамм":(("грамм","грамма","граммов"),False),
    "метр":(("метр","метра","метров"),False),
    "фунт на квадратный дюйм":(("фунт на квадратный дюйм","фунта на квадратный дюйм","фунтов на квадратный дюйм"),False),
}
_ALIASES={
    r"процентн(?:ый|ых|ого) пункт(?:а|ов)?":"процентный пункт",
    r"%|процент(?:а|ов)?":"процент",
    r"сек\.|секунд(?:а|ы|у)?":"секунда",
    r"мин\.|минут(?:а|ы|у)?":"минута",
    r"кг|килограмм(?:а|ов)?":"килограмм",
    r"градус(?:а|ов)?|°":"градус",
    r"psi":"фунт на квадратный дюйм",
    r"м(?!\w)|метр(?:а|ов)?":"метр",
}
_DENOM=(("десятая","десятых"),("сотая","сотых"),("тысячная","тысячных"))
_ORD=("нулевой","первый","второй","третий","четвёртый","пятый","шестой","седьмой","восьмой","девятый","десятый","одиннадцатый","двенадцатый","тринадцатый","четырнадцатый","пятнадцатый","шестнадцатый","семнадцатый","восемнадцатый","девятнадцатый","двадцатый","двадцать первый","двадцать второй","двадцать третий","двадцать четвёртый","двадцать пятый","двадцать шестой","двадцать седьмой")

def _words(n,*,feminine=False,accusative=False):
    if n<=999:
        return _cardinal(n,feminine=feminine,accusative=accusative)
    if n<1000000:
        k,rest=divmod(n,1000)
        return radio_count(k,("тысяча","тысячи","тысяч"),feminine=True)+(" "+_cardinal(rest,feminine=feminine,accusative=accusative) if rest else "")
    return " ".join(_cardinal(int(d)) for d in str(n))

def _decimal(raw,unit=None,*,accusative=False):
    raw=raw.replace(",",".").replace("−","-")
    sign="минус " if raw.startswith("-") else "плюс " if raw.startswith("+") else ""
    whole,_,fraction=raw.lstrip("+-").partition(".")
    n=int(whole)
    fraction=fraction.rstrip("0")
    forms,feminine=_UNITS.get(unit,((),False))
    if not fraction:
        if feminine and accusative:
            forms=("секунду" if unit=="секунда" else "минуту",*forms[1:])
        return sign+_words(n,feminine=feminine,accusative=accusative)+(" "+forms[_plural_index(n)] if forms else "")
    if unit=="килограмм" and len(fraction)<=3:
        grams=int(fraction.ljust(3,"0"))
        return sign+(radio_count(n,forms)+" " if n else "")+radio_count(grams,_UNITS["грамм"][0])
    if len(fraction)>3:
        return sign+_words(n)+" запятая "+" ".join(_cardinal(int(d)) for d in fraction)+(" "+forms[1] if forms else "")
    f=int(fraction)
    den=_DENOM[len(fraction)-1]
    # Explicit decimal fractions prevent misplaced stress and clipped digits.
    singular=f%10==1 and f%100!=11
    frac_words=_cardinal(f,feminine=True,accusative=accusative)
    ending=(den[0][:-2]+"ую" if accusative else den[0]) if singular else den[1]
    frac=frac_words+" "+ending
    text=(_words(n,feminine=True,accusative=accusative)+((" целую " if accusative else " целая ") if n%10==1 and n%100!=11 else " целых ") if n else "")+frac
    return sign+text+(" "+forms[1] if forms else "")

def _ordinal(n,case):
    if n>=len(_ORD):
        return _words(n)
    word=_ORD[n]
    if case=="gen":
        if word.endswith("третий"): return word[:-6]+"третьего"
        return word[:-2]+("его" if word.endswith("ий") else "ого")
    if case=="prep":
        if word.endswith("третий"): return word[:-6]+"третьем"
        return word[:-2]+("ем" if word.endswith("ий") else "ом")
    if case=="ins":
        if word.endswith("третий"): return word[:-6]+"третьим"
        return word[:-2]+("им" if word.endswith("ий") else "ым")
    return word

def normalize_radio_speech(text):
    """Expand game-specific numerals, units, timing and corner labels."""
    if not isinstance(text,str):
        return text
    # Ordinal corner labels, including ranges, preserve the displayed numbers.
    def turns(m):
        label,a,b=m.group(1),int(m.group(2)),m.group(3)
        low=label.lower()
        case="gen" if low.endswith(("поворота","поворотов")) else "nom"
        if b:
            return label+" с "+_ordinal(a,"gen")+" по "+_ordinal(int(b),"nom")
        return label+" "+_ordinal(a,case)
    # "поворот 1" reads more naturally as "поворот первый", not "поворот один".
    text=re.sub(r"\b((?:район |связка )?поворот(?:а|ов)?|сектор)\s+(\d+)(?:[–-](\d+))?\b",turns,text,flags=re.I)
    text=re.sub(r"\b(граница секторов)\s+(\d+)\s+и\s+(\d+)\b",
        lambda m:m[1]+" "+_ordinal(int(m[2]),"gen")+" и "+_ordinal(int(m[3]),"gen"),text,flags=re.I)
    text=re.sub(r"\b(между поворотами)\s+(\d+)\s+и\s+(\d+)\b",
        lambda m:"между "+_ordinal(int(m[2]),"ins")+" и "+_ordinal(int(m[3]),"ins")+" поворотами",text,flags=re.I)
    text=re.sub(r"\b(перед поворотом)\s+(\d+)\b",lambda m:"перед "+_ordinal(int(m[2]),"ins")+" поворотом",text,flags=re.I)
    stages=("первая","вторая","третья")
    preps=("первой","второй","третьей")
    text=re.sub(r"\bв (FP|SQ|Q)([123])\b",
        lambda m:"в "+preps[int(m[2])-1]+(" практике" if m[1].upper()=="FP" else " части спринт-квалификации" if m[1].upper()=="SQ" else " части квалификации"),text,flags=re.I)
    text=re.sub(r"\b(FP|SQ|Q)([123])\b",
        lambda m:stages[int(m[2])-1]+(" практика" if m[1].upper()=="FP" else " часть спринт-квалификации" if m[1].upper()=="SQ" else " часть квалификации"),text,flags=re.I)
    text=re.sub(r"\b130R\b","сто тридцать эр",text,flags=re.I)
    text=re.sub(r"\b(Лесмо)[–-]([12])\b",lambda m:m[1]+" "+_ordinal(int(m[2]),"nom"),text,flags=re.I)
    # Lap time: "одна минута, двадцать одна секунда и пятьдесят четыре
    # сотых" is easier to hear than a long decimal in the cockpit.
    def lap_time(m):
        minutes=int(m[1]); sec,_,frac=m[2].replace(",",".").partition(".")
        seconds=int(sec)
        spoken=radio_count(minutes,_UNITS["минута"][0],feminine=True)+", "+radio_count(seconds,_UNITS["секунда"][0],feminine=True)
        if frac and int(frac):
            fraction=_decimal("0."+frac)
            spoken+=" и "+fraction
        return spoken+"."
    text=re.sub(r"\b(\d+)\s*мин\.\s*(\d+(?:[.,]\d+)?)\s*сек\.",lap_time,text,flags=re.I)
    for pattern,unit in _ALIASES.items():
        text=re.sub(r"(?<!\w)(?:(на|в)\s+)?("+_NUM+r")\s*(?:"+pattern+r")(?!\w)",
            lambda m:(m[1]+" " if m[1] else "")+_decimal(m[2],unit,accusative=bool(m[1])),text,flags=re.I)
    text=re.sub(r"(?<!\w)("+_NUM+r")",lambda m:_decimal(m[1]),text)
    return text


def ers_tactic_valid(code, v, *, active=False):
    """Shared current-snapshot predicate for generation and speech freshness."""
    if v.get("safety_car") != 0 or v.get("pit_status") != 0:
        return False
    if v.get("result_status") in (3, 4, 5, 6, 7):
        return False
    if v.get("speed", 0) < (60 if active else 80):
        return False
    charge = v.get("ers")
    if charge is None or not 0 <= charge <= 1:
        return False
    if code == "ENERGY_LIMITED":
        return charge <= (.08 if active else .05)
    if not race_context_confirmed(v):
        return False
    # Position is required to distinguish the adjacent rival before/after
    # a pass. Missing gap is unknown, not an empty track.
    if v.get("lap", 0) < 2 or not 1 <= v.get("position", 0) <= 24:
        return False
    ahead, behind = v.get("gap_ahead"), v.get("gap_behind")
    if ahead is None or behind is None:
        return False
    if code == "ERS_BUILD_ATTACK":
        return (charge <= (.45 if active else .40) and
                (0.9 if active else 1.1) <= ahead <= (4.5 if active else 4) and
                behind >= (1.3 if active else 1.5) and
                v.get("total", 999) > v["lap"])
    if code == "ERS_BUILD_DEFENCE":
        return (charge <= (.45 if active else .40) and
                (1.0 if active else 1.2) <= behind <= (3.4 if active else 3) and
                ahead >= 1.1)
    if code == "ERS_ATTACK_READY":
        return (charge >= (.50 if active else .60) and
                .1 <= ahead <= (1.3 if active else 1.0) and
                behind >= (1.1 if active else 1.3) and v.get("weather") in (0, 1, 2))
    return False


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
        self._ers_history = deque(maxlen=10)
        self._ers_plan = None
        self._ers_lap_called = None
        self._ers_last_update = None

    def _entry(self, now, lap, simulation, code, priority, text, evidence, measurements=()):
        self._sequence += 1
        profile, session = self._owner
        entry = RadioEntry(self._sequence, float(now), lap, session, profile,
                           code, text, tuple(evidence), priority, bool(simulation), tuple(measurements))
        self.entries.appendleft(entry)
        self._last[code] = now
        self._last_spoke = now
        return entry

    def setup_trial(self, *, profile_id, session_uid, player_index, generation,
                    now, text, evidence, validator):
        """Explicit garage experiment, same owned chronological transcript.

        Producer must have a fresh verified generation and a revocable gate.
        No automatic setup advice from ordinary race observations.
        """
        if (self._owner!=(profile_id,f"{session_uid}:{player_index}")
                or self._generation!=f"{session_uid}:{player_index}:{generation}"
                or not callable(validator) or not isinstance(text,str)
                or type(now) not in (int,float) or not math.isfinite(now)
                or not 1<=len(text)<=400 or not 0<=now-self._last.get("SETUP_TRIAL",-math.inf)
                or now-self._last.get("SETUP_TRIAL",-math.inf)<30):
            return None
        try:
            if validator() is not True:
                return None
        except Exception:
            return None
        return self._entry(now,None,False,"SETUP_TRIAL",3,text,evidence)

    def setup_check(self, advice, *, now, validator):
        """Proactive, bounded non-numerical LIVE practice observation."""
        profile,uid,player,generation=advice.owner
        briefing=advice.code=="qualifying_briefing" and "qualifying_briefing" in advice.evidence
        from weekend_engineering import QUALIFYING,SPRINT_QUALIFYING
        stages={1,2,3,4}|(QUALIFYING|SPRINT_QUALIFYING if briefing else set())
        urgent="practice_resource_box" in advice.evidence
        stint="practice_stint" in advice.evidence
        action=(stint or advice.kind in ("test","result") or advice.code in ("practice_briefing","qualifying_briefing")
                or advice.code.startswith("driver_check:") or ":garage:" in advice.code)
        supplemental=not action and any(x in advice.evidence for x in ("local_ai_selection","local_ai_analysis"))
        category=("PRACTICE_RESOURCE" if urgent else "PRACTICE_STINT" if stint else ("SETUP_GARAGE" if ":garage:" in advice.code else "SETUP_ACTION") if action
                  else "SETUP_AI" if supplemental else "SETUP_PRIMARY")
        cooldown=5 if urgent else 15 if action else 45
        if (self._owner!=(profile,f"{uid}:{player}")
                or self._generation!=f"{uid}:{player}:{generation}"
                or self._previous.get("session_type_id") not in stages
                or briefing and (self._previous.get("driver_status")!=0 or not 0<=self._previous.get("speed",-1)<=2)
                or self._previous.get("result_status") in (3,4,5,6,7)
                or not callable(validator) or not 1<=len(advice.text)<=400
                or now-self._last_spoke<(2 if urgent else 8) or now-self._last.get(category,-math.inf)<cooldown
                or supplemental and now-self._last.get("SETUP_PRIMARY",-math.inf)<12):
            return None
        try:
            if validator() is not True:
                return None
        except Exception:
            return None
        # A separate optional follow-up never resets the primary report
        # cooldown. Keep a short common radio gap for intelligibility.
        self._last[category]=now
        # Preserve the exact location and bounded observed facts in the
        # existing journal (no schema change; old entries remain readable).
        measured=[(k,v) for k,v in getattr(advice,"live_metrics",()) if
            isinstance(k,str) and len(k)<=48 and type(v) in (float,int) and math.isfinite(v)]
        region=getattr(advice,"region_m",())
        if (len(region)==2 and all(type(v) in (int,float) and math.isfinite(v) for v in region)
                and 0<=region[0]<region[1]<=30000):
            measured.extend((("region_start_m",region[0]),("region_end_m",region[1])))
        for lap,distance,speed,metrics,_traffic in getattr(advice,"measured_events",())[:3]:
            values=(("distance_m",distance),("speed_kph",speed),*metrics)
            for name,value in values:
                if (type(lap) is int and 1<=lap<=255 and isinstance(name,str)
                        and len(name)<=48 and type(value) in (int,float) and math.isfinite(value)):
                    measured.append((f"lap_{lap}_{name}",value))
        return self._entry(now,int(self._previous["lap"]) if "lap" in self._previous else None,False,"SETUP_CHECK",1 if urgent else 3,
                           advice.text,advice.evidence,measurements=tuple(measured[:32]))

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
            self._ers_history.clear()
            self._ers_plan = None
            self._ers_last_update = None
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
            self._ers_history.clear()
            self._ers_plan = None
            self._ers_lap_called = None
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
            if code in RACE_ONLY and not race_context_confirmed(v):
                return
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
        # ERS is tactical: build reserve before potential attack or defence.
        safety = v.get("safety_car")
        pit = v.get("pit_status")
        green = safety == 0 and pit == 0
        # The game emits the actual race status; no attack in a neutralized race.
        last_safety = self._observed.get("safety")
        if safety is not None:
            self._observed["safety"] = safety
        if safety in (1, 2):
            label = "Машина безопасности" if safety == 1 else "Виртуальная машина безопасности"
            if last_safety != safety:
                offer("SAFETY_CAR", 1, label + ". Соблюдай дельту.", ("safety_car",), 75)
        elif safety == 0 and last_safety in (1, 2):
            offer("GREEN_FLAG", 1, "Гонка возобновлена.", ("safety_car",), 75)
        stops = v.get("pit_stops")
        if stops is not None:
            if self._pit_count is None or stops < self._pit_count:
                self._pit_count = stops
            elif stops > self._pit_count and pit == 0:
                offer("PIT_COMPLETE", 2, "Пит-стоп завершён. Прогрей шины.", ("pit_stops", "pit_status"), 30)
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
            offer("PENALTY", 1, f"Штраф: {radio_count(penalties, ('секунда', 'секунды', 'секунд'), feminine=True)}. Учитывай на финише.", ("penalties",), 45)
        if penalties is not None and penalties < self._observed.get("penalties", 0):
            self._observed["penalties"] = penalties
        # Sample gap trend in real time, not UI frame count. A change of
        # position/lap, pit/SC, missing data or interruption clears trend.
        # A stalled Tk polling loop is not evidence that a condition persisted.
        if self._ers_last_update is not None and not 0 <= now-self._ers_last_update <= 1.5:
            for key in ("ers_attack", "ers_defence", "ers_ready", "energy"):
                self._since.pop(key, None)
            self._ers_history.clear()
            self._ers_plan = None
        self._ers_last_update = now
        pos, rear = v.get("position"), v.get("gap_behind")
        if not green or pos is None or rear is None or lap is None:
            self._ers_history.clear()
            self._ers_plan = None
        else:
            if self._ers_history and (
                    self._ers_history[-1][1:3] != (pos, lap)
                    or now - self._ers_history[-1][0] > 2.5):
                self._ers_history.clear()
                self._since.pop("ers_defence", None)
            if not self._ers_history or now - self._ers_history[-1][0] >= 1:
                self._ers_history.append((now, pos, lap, rear))
            if self._ers_plan is not None and (
                    self._ers_plan[0] != pos or now - self._ers_plan[1] > 150):
                self._ers_plan = None
        closing_rear = any(3 <= now-t <= 8 and .25 <= old-rear <= 2
                           for t, _, _, old in self._ers_history) if rear is not None else False
        prepare_attack = sustained("ers_attack", ers_tactic_valid("ERS_BUILD_ATTACK", v), 3)
        prepare_defence = sustained("ers_defence",
                                    closing_rear and ers_tactic_valid("ERS_BUILD_DEFENCE", v), 2)
        ready = sustained("ers_ready", ers_tactic_valid("ERS_ATTACK_READY", v), 3)
        empty = sustained("energy", ers_tactic_valid("ENERGY_LIMITED", v), 8)
        since_ers = now - max((self._last.get(c, -math.inf) for c in ERS_CODES), default=-math.inf)
        same_lap = lap == self._ers_lap_called
        # A follow-up is allowed once a suggested charge plan pays off.
        # Otherwise a shared cooldown prevents three variants spamming.
        follow_up = self._ers_plan is not None and since_ers >= 20
        if not same_lap and prepare_defence and since_ers >= 130:
            offer("ERS_BUILD_DEFENCE", 2, "Машина сзади приближается. Сохрани заряд для защиты на прямой.",
                  ("ers", "gap_behind", "gap_ahead", "position", "lap"), 130)
        elif not same_lap and prepare_attack and since_ers >= 130:
            offer("ERS_BUILD_ATTACK", 2, "До машины впереди пока есть запас. Копи заряд для атаки.",
                  ("ers", "gap_ahead", "gap_behind", "position", "lap"), 130)
        elif ready and (follow_up or (not same_lap and since_ers >= 180)):
            offer("ERS_ATTACK_READY", 2, "Запас энергии есть. На прямой используй режим обгона, если он доступен.",
                  ("ers", "gap_ahead", "gap_behind", "position", "lap"), 100)
        elif empty and since_ers >= 240:
            offer("ENERGY_LIMITED", 3, "Энергия на исходе. Дай батарее восстановиться.", ("ers", "speed"), 240)
        if damage is not None and damage >= 15 and damage > self._observed.get("damage", 0) + 10:
            offer("CAR_DAMAGE", 1, "Есть повреждение машины. Оцени управляемость.", ("damage_max",), 75)
        if wear is not None:
            if wear >= 70 and self._observed.get("wear", 0) < 70:
                offer("TYRES_CRITICAL", 1, f"Износ шин — уже {radio_count(wear, ('процент', 'процента', 'процентов'))}. Береги резину, рассмотри пит-стоп.", ("tyre_wear_max",), 90)
            elif wear >= 55 and self._observed.get("wear", 0) < 55:
                offer("TYRES_WORN", 2, f"Износ шин — {radio_count(wear, ('процент', 'процента', 'процентов'))}. Контролируй скольжение.", ("tyre_wear_max",), 90)
        if sustained("fuel", reserve is not None and reserve < -.15, 4):
            offer("FUEL_DEFICIT", 1, "По оценке игры не хватает топлива до финиша. Экономь на прямых.", ("reserve",), 120)
        if not green or not race_context_confirmed(v):
            self._since.pop("close_behind", None)
            self._since.pop("close_ahead", None)
        if race_context_confirmed(v) and green and lap is not None and lap >= 2 and lap != self._lap_called:
            behind, ahead = v.get("gap_behind"), v.get("gap_ahead")
            own, peer = v.get("lastlap"), v.get("ahead_lastlap")
            if sustained("close_behind", behind is not None and .1 <= behind <= 1.2, 2):
                offer("DEFEND", 2, f"Разрыв до машины сзади — {radio_seconds(behind)}. Готовься защищаться.", ("gap_behind", "lap"), 130)
            elif ahead is not None and ahead <= 2 and own is not None and peer is not None and 30000 <= own <= 300000 and 450 <= peer - own <= 3500:
                offer("CLOSING", 2, f"До машины впереди — {radio_seconds(ahead)}. На прошлом круге мы были быстрее на {radio_seconds((peer-own)/1000, accusative=True)}.", ("gap_ahead", "lastlap", "ahead_lastlap"), 115)
            elif sustained("close_ahead", ahead is not None and .1 <= ahead <= 1.2, 2):
                offer("ATTACK", 2, f"До машины впереди — {radio_seconds(ahead)}. Ищи возможность атаки.", ("gap_ahead", "lap"), 130)
        if not candidates:
            return ()
        # Race-critical calls first; within ordinary tactical calls prefer
        # an actionable energy plan over simply reading the gap aloud.
        rival = {"DEFEND", "ATTACK", "CLOSING"}
        priority, code, body, evidence = min(candidates, key=lambda x: (
            x[0], 2 if x[1] in rival else 1 if x[1] in ERS_TACTICAL else 0, x[1]))
        if now - self._last_spoke < (2 if priority == 1 else 14):
            return ()
        if code in rival or code in ERS_TACTICAL:
            self._lap_called = lap
        if code in ERS_TACTICAL:
            self._ers_lap_called = lap
        if code == "ERS_BUILD_ATTACK":
            self._ers_plan = (pos, now)
        elif code in ("ERS_ATTACK_READY", "ERS_BUILD_DEFENCE"):
            self._ers_plan = None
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
        return (self._entry(now, lap, simulation, code, priority, body, evidence,
                            ((k, v[k]) for k in evidence if k in v)),)

