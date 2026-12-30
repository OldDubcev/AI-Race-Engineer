"""Finite LIVE practice assignments and conservative return budget.

Fuel and time are independent of setup/traffic validity. Estimates are based
on observed complete-lap fuel deltas; they are not guarantees, a fuel map or
a command to the game. This controller owns a task, never edits a setup.
"""
from dataclasses import dataclass
from copy import copy
import math

MAX_MEASURED_LAPS = 3
BURN_MARGIN = 1.15
RETURN_LAPS = 1.5
GARAGE_MARGIN_S = 30.
BLOCKED_FUEL = frozenset(("pit_or_non_flying", "partial_start", "partial_finish",
                          "distance_regression", "distance_gap", "lap_time"))
OBJECTIVES = {
    1: "Собираем исходные замеры баланса на входе, в повороте и на выходе.",
    2: "Собираем исходные замеры темпа, расхода и износа шин.",
    3: "Собираем исходные замеры быстрых кругов и стабильности торможения.",
    4: "Собираем исходные замеры баланса и ресурса шин.",
}


def finite(value, low, high):
    return type(value) in (int,float) and math.isfinite(value) and low<=value<=high


@dataclass(frozen=True)
class StintBudget:
    fuel_kg: float
    burn_kg: float | None
    lap_seconds: float | None
    time_left_s: float | None
    fuel_laps: int | None
    time_laps: int | None
    sources: tuple

    @property
    def extra_laps(self):
        limits=[n for n in (self.fuel_laps,self.time_laps) if n is not None]
        return min(limits) if self.fuel_laps is not None and limits else None


def estimate_budget(fuel, left, laps):
    if not finite(fuel,0,200):
        return None
    # Use the largest of the most recent three real full-lap deltas, with
    # an explicit uncertainty margin. Traffic/invalid timing does not
    # erase physically measured fuel consumption. A refuel cannot count.
    measured=[l for l in laps[-8:] if l.game_completed and l.resources
              and not BLOCKED_FUEL.intersection(l.exclusions)
              and "fuel" not in l.resources.changes
              and finite(l.resources.fuel_used_kg,.05,20)][-3:]
    burn=max((l.resources.fuel_used_kg for l in measured),default=None)
    timed=[l.lap_time_ms/1000 for l in laps[-3:] if l.game_completed
           and not BLOCKED_FUEL.intersection(l.exclusions)
           and finite(l.lap_time_ms,30000,600000)]
    seconds=max(timed,default=None)
    left=left if finite(left,0,86400) and left>0 else None
    fuel_laps=max(0,math.floor(fuel/(burn*BURN_MARGIN)-RETURN_LAPS)) if burn else None
    time_laps=max(0,math.floor((left-GARAGE_MARGIN_S)/seconds-RETURN_LAPS)) if seconds and left is not None else None
    return StintBudget(fuel,burn,seconds,left,fuel_laps,time_laps,
                       tuple((l.lap,l.start_sequence,l.end_sequence) for l in measured))


@dataclass(frozen=True)
class StintTask:
    token: int
    phase: str
    lap: int
    at: float
    text: str
    budget: StintBudget
    measurements: int

    @property
    def mandatory(self):
        return self.phase in ("fuel_box","time_box")

    @property
    def returning(self):
        return self.mandatory or self.phase=="review_box"


class PracticeStintPlanner:
    def __init__(self):
        self.token=None
        self.first_lap=None
        self.started_sequence=None
        self.completed=0
        self.last_end=0
        self._task=None
        self.available=False
        self.started_game=None
        self.budget=None

    def checkpoint(self):
        return copy(self)  # task and budget are immutable

    @property
    def task(self):
        return self._task if self.available else None

    @property
    def return_required(self):
        return bool(self._task and self._task.returning)

    def invalidate(self):
        # A signal gap is not a new sortie. Revalidate on fresh packets,
        # but do not erase a pending return or issue a second initial task.
        self.available=False
        self.budget=None

    def rewind(self, target, retained):
        if self.started_game is None or self.started_game>=target:
            return PracticeStintPlanner()
        p=self.checkpoint()
        p._task=None  # no resource estimate from the abandoned branch
        p.invalidate()
        p.completed=len({l.lap for l in retained if p._counts(l)})
        p.last_end=max([p.started_sequence]+[l.end_sequence for l in retained])
        return p

    def _counts(self,row):
        return (row.end_sequence>self.started_sequence and row.lap>=self.first_lap
                and row.game_completed and "pit_or_non_flying" not in row.exclusions)

    def observe(self, *, now, sequence, lapdata, speed, fuel, context, laps, plan=None, review=None, game=None):
        driver=lapdata.get("driver_status")
        pit=lapdata.get("pit_status")
        lap=lapdata.get("lap")
        stage=context.get("session_type")
        if driver==0 and finite(speed,0,2) and stage in OBJECTIVES:
            self.token=self.first_lap=self.started_sequence=None
            self._task=None
            self.available=False
            self.started_game=None
            self.completed=0
            self.last_end=0
            self.budget=estimate_budget(fuel,context.get("time_left_s"),laps)
            return
        if (driver not in (1,4) or pit!=0 or stage not in OBJECTIVES
                or not finite(lap,1,255) or lap!=int(lap)):
            self.invalidate()
            return
        budget=estimate_budget(fuel,context.get("time_left_s"),laps)
        self.budget=budget
        if budget is None:
            self.invalidate()
            return
        self.available=True
        lap=int(lap)
        if self.token is None:
            self.token=self.started_sequence=sequence
            self.first_lap=lap
            self.started_game=game
            self.last_end=sequence
        # Bound the sortie by actual completed flying laps, including invalid
        # or partially measured ones. Neither proves comparable setup data.
        for row in laps:
            if row.end_sequence>self.last_end:
                if self._counts(row):
                    self.completed+=1
                self.last_end=row.end_sequence
        # An already announced return is not rescinded by a rolling estimate.
        prior=self._task
        # Pending review or a baseline/trial needs enough resources for its
        # finite remaining task; an actual box invitation needs only return.
        remaining=0
        if plan and (plan.stage=="trial" or plan.stage=="baseline" and plan.garage_sequence is not None):
            remaining=max(1,3-plan.completed)
        elif review is not None:
            # A pending model can choose a garage experiment instead; don't
            # pre-empt it just because a new 3-lap *baseline* might not fit.
            remaining=0
        fuel_short=(budget.fuel_laps is not None and budget.fuel_laps<max(1,remaining))
        time_short=(budget.time_laps is not None and budget.time_laps<max(1,remaining))
        if fuel_short:
            phase="fuel_box"
            text=("Топлива на продолжение задания с запасом на возвращение не хватает. "
                  "В конце этого круга вернись в боксы. Новую серию не начинай.")
        elif time_short:
            phase="time_box"
            text=("Времени на продолжение задания и возвращение не хватает. "
                  "В конце этого круга вернись в боксы. Новую серию не начинай.")
        elif prior and prior.mandatory:
            return
        elif plan and plan.stage in ("box","trial","baseline"):
            self._task=None
            return
        elif self.completed>=MAX_MEASURED_LAPS:
            phase="review_box"
            text=("Запланированные круги серии завершены. В конце круга вернись в боксы. "
                  "Сверим баланс, темп и ресурс перед следующим выездом." if stage in (1,4)
                  else "Запланированные круги серии завершены. В конце круга вернись в боксы. Подведём итог темпа и ресурса.")
        elif budget.burn_kg is None:
            phase="measure"
            text=OBJECTIVES[stage]+" Закончи один зачётный круг; уточню расход и длину серии."
        else:
            phase="collect"
            count=min(MAX_MEASURED_LAPS-self.completed,budget.extra_laps or 0)
            # A nonzero remaining budget is proved above. Do not promise
            # that another lap is available if the model is unknown.
            if count<=0:
                self._task=None
                return
            text=OBJECTIVES[stage]+(" Проедь ещё один зачётный круг в стабильном ритме." if count==1
                                  else f" Проедь ещё {count} зачётных круга в стабильном ритме.")+" Затем примем решение о возвращении."
        if prior and prior.phase==phase:
            return
        self._task=StintTask(self.token,phase,lap,now,text,budget,self.completed)
