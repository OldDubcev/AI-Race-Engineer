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


class BrakeRotationDetector:
    """High-rate per-wheel normalized rotation against measured car speed.

    Calibrates only within one continuous straight braking opportunity. Requires
    ABS off, asphalt, normal -> anomalous -> recovered rotation and measured
    non-vanishing relative wheel load. No conversion of wire speed to m/s.
    """
    def __init__(self):
        self.reset()

    def reset(self):
        self.previous=None
        self.reference=None
        self.reference_count=0
        self.pending={}

    def feed(self,f,*,abs_enabled,surface,forces,status_sequence,motion_sequence):
        if (not _valid(f) or abs_enabled!=0 or surface!=(0,0,0,0)
                or abs(f.steer)>.10 or f.throttle>.15 or not isinstance(forces,tuple)
                or len(forces)!=4 or any(not _finite(v) or abs(v)<=1e-6 for v in forces)
                or any(type(n) is not int or not 1<=n<=f.sequence for n in (status_sequence,motion_sequence))):
            self.reset()
            return ()
        if self.previous:
            prior=self.previous
            if f.game_seconds==prior.game_seconds:
                return ()
            if (not 0<f.game_seconds-prior.game_seconds<=MAX_GAP or f.sequence<=prior.sequence
                    or not -2<=f.distance_m-prior.distance_m<=30):
                self.reset()
        self.previous=f
        ratios=tuple(v/f.speed_kph for v in f.wheel_speed_wire)
        if any(v<0 for v in ratios):
            self.reset()
            return ()
        if self.reference is None:
            if min(ratios)>1e-6 and f.brake<.35:
                self.reference=(f,ratios,forces,status_sequence)
                self.reference_count=1
            return ()
        base,normal,loads,base_status=self.reference
        if f.game_seconds-base.game_seconds>3:
            self.reset()
            return ()
        normalized=tuple(v/r for v,r in zip(ratios,normal))
        if self.reference_count<2:
            if f.brake<.35 and all(.85<=v<=1.15 for v in normalized):
                self.reference_count+=1
            else:
                self.reset()
            return ()
        events=[]
        for i,w in enumerate(WHEELS):
            r=normalized[i]
            state=self.pending.get(w)
            if r<.5 and f.brake>=.5 and abs(forces[i])>=abs(loads[i])*.5:
                if state is None:
                    self.pending[w]=[f,f,1,r,status_sequence]
                elif f.game_seconds-state[0].game_seconds<=MAX_DURATION:
                    state[1]=f;state[2]+=1;state[3]=min(state[3],r)
                else:
                    self.pending.pop(w,None)
            elif .8<=r<=1.2 and state is not None:
                first,last,count,extreme,event_status=state
                duration=last.game_seconds-first.game_seconds
                if count>=3 and MIN_DURATION-1e-9<=duration<=MAX_DURATION:
                    refs=tuple(sorted({base.sequence,base.lap_sequence,base.control_sequence,base_status,
                        first.sequence,first.lap_sequence,first.control_sequence,event_status,
                        last.sequence,f.sequence,f.control_sequence,status_sequence,motion_sequence}))
                    events.append(RotationEpisode("brake_axle_drop",w,first.distance_m,first.speed_kph,
                        first.sequence,last.sequence,duration,count,extreme,refs))
                self.pending.pop(w,None)
            elif r>=.5 or f.brake<.5:
                self.pending.pop(w,None)
        if f.brake<.35 and not self.pending and all(.85<=r<=1.15 for r in normalized):
            self.reference=(f,ratios,forces,status_sequence)
        return tuple(events)
