"""Practice priorities and bounded weekend observations, never setup permissions."""
from dataclasses import dataclass
from statistics import median
from weekend_engineering import PRACTICE, SPRINT_QUALIFYING, weekend_key

LABELS = {
    "balance": "Баланс и управляемость",
    "race": "Гоночный темп и шины",
    "qualifying": "Подготовка быстрого круга",
    "combined": "Комбинированная подготовка",
}
# These are ARE priorities, not FIA practice rules or mandatory driver plans.
def practice_program(context, laps=()):
    stage = context.get("session_type")
    if stage not in PRACTICE:
        return None
    schedule = context.get("schedule", ())
    nominal = ("combined" if stage == 4 or any(s in SPRINT_QUALIFYING for s in schedule)
               else {1:"balance", 2:"race", 3:"qualifying"}[stage])
    # Only actual, consecutive comparable LIVE laps can override the default.
    # Estimate remaining laps from measured consumption, not a universal kg
    # threshold. A short run with low fuel is not proof of qualifying intent.
    from setup_corner_phases import matched_run
    try:
        clean = matched_run(tuple(laps)[-3:], live_observation=True, local_traffic=True)
    except (ValueError, TypeError):
        clean = ()
    mode = "unconfirmed"
    if clean and all(l.resources and l.resources.fuel_used_kg is not None
                     and l.resources.fuel_used_kg > .05 for l in clean):
        burn = median(l.resources.fuel_used_kg for l in clean)
        remaining = clean[-1].fuel_start_kg / burn
        if remaining >= 8:
            mode = "long_fuel"
        elif remaining <= 3:
            mode = "low_fuel"
    focus = {"long_fuel":"race", "low_fuel":"qualifying"}.get(mode,nominal)
    return PracticeProgram(stage,nominal,focus,mode)


@dataclass(frozen=True)
class PracticeProgram:
    stage: int
    nominal: str
    focus: str
    observed_run: str

    @property
    def label(self):
        return LABELS[self.focus]

    def diagnosis_order(self,d):
        # Corroborated actionable observations always outrank weak ones.
        tyre=d.code.startswith("tyre_")
        if self.focus=="race":
            preferred=tyre
        elif self.focus=="qualifying":
            preferred=not d.code.startswith("tyre_wear_")
        elif self.focus=="balance":
            preferred=not tyre
        else:
            preferred=True
        return (not bool(d.corroboration),not preferred,-len(d.evidence),d.first_bin,d.code)


@dataclass(frozen=True)
class PracticeNote:
    uid: str
    stage: int
    session_link: int
    setup_id: str
    code: str
    region_m: tuple
    support: int


class WeekendMemory:
    """Session-limited evidence cache; no disk, no cross-weekend matching.

    Prior sessions inform the current UI/context, not a new live diagnosis or
    a comparison of different car/track conditions. A rewind invalidates
    current-session notes, never earlier verified practice-session notes.
    """
    def __init__(self):
        self.key=None
        self.notes=[]

    def bind(self, profile, context, team):
        key=weekend_key(profile,context,team)
        if key != self.key:
            self.notes.clear()
            self.key=key

    def invalidate_session(self,uid,link=None):
        self.notes[:]=[n for n in self.notes if not
                      (n.uid==uid and (link is None or n.session_link==link))]

    def remember(self,uid,context,setup_id,code,region,support):
        if self.key is None or not context.get("session_link") or len(support)<3:
            return
        note=PracticeNote(uid,context["session_type"],context["session_link"],
                          setup_id,code,region,len(support))
        self.notes[:]=[n for n in self.notes if
                      (n.uid,n.session_link,n.setup_id,n.code,n.region_m)!=
                      (note.uid,note.session_link,note.setup_id,note.code,note.region_m)]
        self.notes.append(note)
        del self.notes[:-24]

    def previous(self,uid,context):
        stage=context.get("session_type")
        if self.key is None or stage not in (2,3):
            return ()
        return tuple(n for n in self.notes if n.stage<stage
                     and n.session_link!=context.get("session_link")
                     and (n.uid!=uid or n.session_link!=context.get("session_link")))


def race_resource_observation(laps):
    """Only repeatable measured axle wear asymmetry, no optimum invented."""
    if len(laps)!=3 or any(not l.eligible or l.resources is None or
                           l.resources.wear_delta_pp is None for l in laps):
        return None
    deltas=[l.resources.wear_delta_pp for l in laps]
    gaps=[(w[0]+w[1]-w[2]-w[3])/2 for w in deltas]
    # Conservative experimental trigger, compared within this stint only.
    if min(gaps)>=1.:
        return "rear_wear", "На этой серии задние шины изнашиваются заметно быстрее передних. Старайся плавнее открывать газ."
    if max(gaps)<=-1.:
        return "front_wear", "На этой серии передние шины изнашиваются заметно быстрее задних. Старайся не перегружать переднюю ось."
    return None
