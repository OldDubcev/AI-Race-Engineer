"""High-rate relative wheel rotation observations, not a lockup/slip model.

Ratios compare the same four wire-unit channels; no conversion to m/s,
slip percentage or tyre slip angle. Thresholds are provisional broad gates.
Require observed normal -> sustained anomaly -> normal, no interpolation.
"""
from dataclasses import dataclass
import math
from statistics import median

WHEELS=("rl","rr","fl","fr")
MAX_GAP=.15
MIN_DURATION=.08
MAX_DURATION=2.


@dataclass(frozen=True)
class WheelFrame:
    game_seconds: float
    sequence: int
    lap_sequence: int
    control_sequence: int
    distance_m: float
    speed_kph: float
    throttle: float
    brake: float
    steer: float
    wheel_speed_wire: tuple


@dataclass(frozen=True)
class RotationEpisode:
    code: str
    wheel: str
    distance_m: float
    speed_kph: float
    start_sequence: int
    end_sequence: int
    duration_s: float
    samples: int
    extreme_ratio: float
    source_sequences: tuple[int,...]


def _finite(x):
    return type(x) in (float,int) and math.isfinite(x)


def _valid(f):
    return (isinstance(f,WheelFrame) and all(_finite(x) for x in (
                f.game_seconds,f.distance_m,f.speed_kph,f.throttle,f.brake,f.steer))
            and 0<=f.game_seconds and 0<=f.distance_m<30000 and 50<=f.speed_kph<=450
            and 0<=f.throttle<=1 and 0<=f.brake<=1 and -1<=f.steer<=1
            and type(f.sequence) is int and all(type(n) is int and 1<=n<=f.sequence
                     for n in (f.lap_sequence,f.control_sequence))
            and isinstance(f.wheel_speed_wire,tuple) and len(f.wheel_speed_wire)==4
            and all(_finite(x) and x>=0 for x in f.wheel_speed_wire))


class RotationDetector:
    def __init__(self):
        self.reset()

    def reset(self):
        self.previous=None
        self.normal={}
        self.pending={}

    def feed(self,f):
        if not _valid(f):
            self.reset()
            return ()
        if self.previous is not None:
            dt=f.game_seconds-self.previous.game_seconds
            if dt==0 and f.sequence>self.previous.sequence:
                return ()
            if (not 0<dt<=MAX_GAP or f.sequence<=self.previous.sequence
                    or f.distance_m<self.previous.distance_m-5
                    or f.distance_m>self.previous.distance_m+30):
                self.reset()
        self.previous=f
        speeds=f.wheel_speed_wire
        candidates={}
        for i,w in enumerate(WHEELS):
            others=median(v for j,v in enumerate(speeds) if j!=i)
            if others>1e-6 and f.speed_kph>=60:
                ratio=speeds[i]/others
                if _finite(ratio):
                    candidates[("wheel_rotation_drop",w)]=(ratio,ratio<.45,.75<=ratio<=1.25,
                        f.brake>=.50 and f.throttle<=.15)
        front=(speeds[2]+speeds[3])/2
        if (front>1e-6 and min(speeds[2:])/max(speeds[2:])>=.70
                and 50<=f.speed_kph<=180):
            for i,w in enumerate(WHEELS[:2]):
                ratio=speeds[i]/front
                if _finite(ratio):
                    candidates[("rear_rotation_excess",w)]=(ratio,ratio>1.35,.75<=ratio<=1.25,
                        f.throttle>=.60 and f.brake<=.10)
        for k in tuple(self.pending):
            if k not in candidates:
                del self.pending[k]
        for k in tuple(self.normal):
            if k not in candidates:
                del self.normal[k]
        events=[]
        for key,(ratio,anomaly,normal,gate) in candidates.items():
            state=self.pending.get(key)
            if anomaly and gate:
                if state is None:
                    prior=self.normal.get(key)
                    if prior is not None and prior[1]>=2 and f.game_seconds-prior[0].game_seconds<=MAX_GAP:
                        self.pending[key]=[f,f,1,ratio,prior[0]]
                elif f.game_seconds-state[0].game_seconds<=MAX_DURATION:
                    state[1]=f
                    state[2]+=1
                    state[3]=(min(state[3],ratio) if key[0]=="wheel_rotation_drop"
                              else max(state[3],ratio))
                else:
                    self.pending.pop(key,None)
                self.normal.pop(key,None)
            elif normal:
                if state is not None:
                    first,last,count,extreme,baseline=state
                    duration=last.game_seconds-first.game_seconds
                    if count>=3 and MIN_DURATION-1e-9<=duration<=MAX_DURATION:
                        refs=tuple(sorted(set(n for p in (baseline,first,last,f)
                            for n in (p.sequence,p.lap_sequence,p.control_sequence))))
                        events.append(RotationEpisode(key[0],key[1],first.distance_m,
                            first.speed_kph,first.sequence,last.sequence,duration,count,extreme,refs))
                    self.pending.pop(key,None)
                prior=self.normal.get(key)
                self.normal[key]=(f,min(2,prior[1]+1) if prior else 1)
            else:
                self.normal.pop(key,None)
                self.pending.pop(key,None)
        return tuple(events)
