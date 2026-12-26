"""Presentation-only SETUP LAB model. No IO, no advice, no fake garage edits."""
from dataclasses import dataclass
import math
from setup_telemetry import FIELDS, configuration_id
from weekend_engineering import from_live_weekend

GROUPS = (
    ("Аэродинамика", (("front_wing","Переднее антикрыло",""),("rear_wing","Заднее антикрыло",""))),
    ("Трансмиссия", (("on_throttle_diff","Дифференциал под газом","%"),("off_throttle_diff","Дифференциал без газа","%"))),
    ("Геометрия подвески", (("front_camber","Передний развал","°"),("rear_camber","Задний развал","°"),("front_toe","Переднее схождение","°"),("rear_toe","Заднее схождение","°"))),
    ("Подвеска", (("front_suspension","Передняя подвеска",""),("rear_suspension","Задняя подвеска",""),("front_anti_roll_bar","Передний стабилизатор",""),("rear_anti_roll_bar","Задний стабилизатор",""),("front_ride_height","Передний клиренс",""),("rear_ride_height","Задний клиренс",""))),
    ("Тормоза", (("brake_pressure","Давление","%"),("front_brake_bias","Передний баланс","%"))),
    ("Шины", (("front_left_pressure","Передняя левая"," psi"),("front_right_pressure","Передняя правая"," psi"),("rear_left_pressure","Задняя левая"," psi"),("rear_right_pressure","Задняя правая"," psi"))),
)
PARAMETERS = {k:(label,unit) for _,rows in GROUPS for k,label,unit in rows}
MAX_LIVE_VERSIONS = 128


def format_value(key, value):
    if type(value) not in (int,float) or not math.isfinite(value):
        return "—"
    unit=PARAMETERS[key][1]
    return (f"{value:.2f}" if key.endswith(("camber","toe")) else
            f"{value:.1f}" if unit==" psi" else f"{value:g}")+unit


def format_session_time(seconds):
    """Elapsed game time in minutes:seconds, without rounding into the future."""
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds<0:
        return "—"
    minutes,seconds=divmod(int(seconds),60)
    return f"{minutes:02d}:{seconds:02d}"


class SetupDisplayNumbers:
    """Profile-runtime aliases, independent of observation order in the UI.

    Full content IDs remain the comparison keys. Only distinct configurations
    get an alias, and simulated observations never share a real alias.
    """
    def __init__(self):
        self.clear()

    def clear(self):
        self._numbers={}

    def number_for(self, identity, *, simulation=False):
        key=(bool(simulation),identity)
        if key not in self._numbers:
            self._numbers[key]=len(self._numbers)+1
        return self._numbers[key]

    def label_for(self, identity, *, simulation=False):
        return f"SETUP №{self.number_for(identity,simulation=simulation)}"


def changes(before, after):
    if not before or not after:
        return ()
    return tuple((k,before[k],after[k]) for k in FIELDS
                 if k in before and k in after and before[k]!=after[k])


@dataclass(frozen=True)
class ObservedSetup:
    number: int
    game_seconds: float
    values: tuple
    changed: tuple
    stage: str

    def as_dict(self):
        return dict(self.values)

    @property
    def configuration_id(self):
        return configuration_id(self.as_dict())


class SetupLabModel:
    def __init__(self):
        self.reset()

    def reset(self):
        self.owner=None
        self.view=None
        self.versions=[]
        self.counter=0
        self.highlight_until=0.0
        self.last_changes=()
        self.simulation=False

    def offline(self):
        self.view=None

    def update(self, snapshot, *, profile_id, source, now, simulation=False):
        """Track observed snapshots even with another screen selected.

        Missing data never becomes a change. Source/generation/profile
        boundaries discard live comparison state; a disconnected unchanged
        owner may show its last observation only as historical.
        """
        uid=getattr(snapshot,"session_uid",None)
        idx=getattr(snapshot,"player_car_index",None)
        gen=getattr(snapshot,"generation",None)
        owner=(profile_id,source,uid,idx,gen,bool(simulation))
        if self.owner != owner:
            self.reset()
            self.owner=owner
        self.simulation=bool(simulation)
        self.view=from_live_weekend(snapshot,profile_id=profile_id)
        if not self.view or not self.view.setup:
            return
        data=self.view.setup
        signature=tuple((k,data[k]) for k in FIELDS)
        if self.versions and self.versions[-1].values==signature:
            return
        before=self.versions[-1].as_dict() if self.versions else None
        diff=changes(before,data)
        self.counter+=1
        self.versions.append(ObservedSetup(self.counter,
            self.view.setup_metadata["session_time"],signature,diff,self.view.stage))
        if len(self.versions)>MAX_LIVE_VERSIONS:
            del self.versions[:-MAX_LIVE_VERSIONS]
        self.last_changes=diff
        self.highlight_until=now+5.0 if diff else 0.0

    def current(self):
        if self.view is not None and self.view.setup is not None:
            return "live",self.view.setup
        if self.versions:
            return "historical",self.versions[-1].as_dict()
        return "unknown",{}

def stage_labels(schedule):
    """Sprint name only for a distinct race bracketed by the qualifying stages."""
    from weekend_engineering import SPRINT_QUALIFYING, QUALIFYING, RACE
    names={1:"FP1",2:"FP2",3:"FP3",4:"FP",5:"Q1",6:"Q2",7:"Q3",8:"Q",9:"OSQ",
           10:"SQ1",11:"SQ2",12:"SQ3",13:"SQ",14:"SOSQ",15:"RACE",16:"R2",17:"R3"}
    labels=[names.get(s,"?") for s in schedule]
    sq=[i for i,s in enumerate(schedule) if s in SPRINT_QUALIFYING]
    q=[i for i,s in enumerate(schedule) if s in QUALIFYING]
    races=[i for i,s in enumerate(schedule) if s in RACE]
    if sq and q and len(races)==2 and max(sq)<races[0]<min(q)<=max(q)<races[1]:
        if schedule[races[0]]!=schedule[races[1]]:
            labels[races[0]],labels[races[1]]="SPRINT","RACE"
    return tuple(labels)
