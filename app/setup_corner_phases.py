"""A2: measured driving phases on contiguous distance samples.

Not a track map, not a tyre model, not an understeer/oversteer classifier.
Only a conservative description of controls, lateral load and speed trends.
No interpolation; every phase has exact raw evidence references. Thresholds
are provisional detection defaults, not universal F1 physics.
"""
from dataclasses import dataclass
import math

from setup_run_evidence import BIN_METRES, LapEvidence, DistanceSample

STEER_MIN = .08
LATERAL_G_MIN = .35
BRAKE_MIN = .15
EXIT_THROTTLE = .6
SPEED_TREND_KPH = 4.
MAX_SAMPLE_INTERVAL = 6.


@dataclass(frozen=True)
class PhasePoint:
    bin_index: int
    distance_m: float
    phase: str
    lap_sequence: int
    control_sequence: int
    g_sequence: int
    speed_kph: float
    brake: float
    throttle: float
    abs_steer: float
    abs_lateral_g: float
    motion_sequence: int | None
    rear_slip_wire: tuple | None


@dataclass(frozen=True)
class CornerPhaseWindow:
    first_bin: int
    last_bin: int
    points: tuple[PhasePoint, ...]


@dataclass(frozen=True)
class PhaseEvidence:
    profile_id: str
    recording_id: str
    session_uid: str
    player_index: int
    lap: int
    setup_id: str | None
    excluded_reasons: tuple[str, ...]
    measured_bins: int
    unclassified_bins: int
    windows: tuple[CornerPhaseWindow, ...]
    # For descriptive calibration only: not a claim of matched clean stints.
    prefilter_pass: bool


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _valid(sample, lap):
    if not isinstance(sample, DistanceSample):
        return False
    numbers = (sample.distance_m, sample.game_seconds, sample.speed_kph,
               sample.steer, sample.brake, sample.throttle, sample.lateral_g)
    if not all(_finite(v) for v in numbers):
        return False
    if (type(sample.bin_index) is not int or sample.bin_index < 0
            or not 0 <= sample.distance_m < 30000
            or sample.bin_index != int(sample.distance_m // BIN_METRES)
            or sample.game_seconds < 0 or not 0 <= sample.speed_kph <= 450
            or not -1 <= sample.steer <= 1
            or not 0 <= sample.brake <= 1 or not 0 <= sample.throttle <= 1
            or abs(sample.lateral_g) > 10):
        return False
    # Control/G samples can precede the first lap-distance row by their TTL.
    # Do not demand >=start here; the collector binds their exact fresh rows
    # in the same owner/chronology. Never accept a future source reference.
    return (type(sample.sequence) is int
            and lap.start_sequence <= sample.sequence < lap.end_sequence
            and all(type(seq) is int and 1 <= seq <= sample.sequence
                    for seq in (sample.control_sequence, sample.g_sequence)))


def _adjacent(a, b):
    return (b.bin_index == a.bin_index + 1
            and 0 < b.distance_m - a.distance_m <= 2*BIN_METRES
            and 0 < b.game_seconds - a.game_seconds <= MAX_SAMPLE_INTERVAL
            and a.sequence < b.sequence)


def _turn(s):
    # Steering alone can represent corrections on a straight; lateral load
    # alone can be noise or a transient. Both must be observed.
    return (s.speed_kph >= 40 and abs(s.steer) >= STEER_MIN
            and abs(s.lateral_g) >= LATERAL_G_MIN)


def _point(s, phase):
    slip = s.rear_slip_wire
    motion = s.motion_sequence
    if (type(motion) is not int or not 1 <= motion <= s.sequence
            or not isinstance(slip, tuple) or len(slip) != 2
            or not all(_finite(v) for v in slip)):
        motion = slip = None
    return PhasePoint(s.bin_index, s.distance_m, phase, s.sequence,
        s.control_sequence, s.g_sequence, s.speed_kph, s.brake, s.throttle,
        abs(s.steer), abs(s.lateral_g), motion, slip)


def _windows(segment):
    """Partition a segment by observed turn samples with optional braking/exit.

    Require a run of at least two consecutive turning bins. Single-bin turns
    stay unknown at this resolution. Do not invent apex location, corner
    number or link distinct steering-sign turns into one.
    """
    n = len(segment)
    i = 0
    previous_end = -1
    while i < n:
        if not _turn(segment[i]):
            i += 1
            continue
        j = i + 1
        while (j < n and _turn(segment[j])
               and segment[j].steer * segment[j-1].steer > 0):
            j += 1
        if j-i < 2:
            i = j
            continue
        begin = i
        # Only directly preceding measured braking, not a fabricated approach.
        if i > previous_end + 1 and segment[i-1].brake >= BRAKE_MIN and not _turn(segment[i-1]):
            begin -= 1
        end = j
        if (j < n and not _turn(segment[j]) and segment[j].brake < BRAKE_MIN
                and segment[j].throttle >= EXIT_THROTTLE
                and segment[j].speed_kph - segment[j-1].speed_kph >= SPEED_TREND_KPH):
            end += 1
        points = []
        for k in range(begin,end):
            s = segment[k]
            if k < i:
                phase = "approach_braking"
            elif k >= j:
                phase = "exit_acceleration"
            else:
                delta = s.speed_kph-segment[k-1].speed_kph if k > 0 else None
                if s.brake >= BRAKE_MIN or (k == i and delta is not None and delta <= -SPEED_TREND_KPH):
                    phase = "turn_entry"
                elif (k >= i+1 and delta is not None and delta >= SPEED_TREND_KPH
                      and s.throttle >= EXIT_THROTTLE and abs(s.steer) <= abs(segment[k-1].steer)):
                    phase = "turn_exit"
                else:
                    phase = "cornering"
            points.append(_point(s,phase))
        yield CornerPhaseWindow(points[0].bin_index,points[-1].bin_index,tuple(points))
        previous_end=end-1
        i=end


def classify_lap_phases(lap):
    """Return descriptive phase evidence; never erase lap exclusions."""
    if not isinstance(lap,LapEvidence):
        raise TypeError("Measured lap evidence required")
    segments=[]
    segment=[]
    valid_count=0
    last_bin=-1
    if len(lap.samples) > 600:
        raise ValueError("Distance sample limit")
    for s in lap.samples:
        if not isinstance(s,DistanceSample) or type(s.bin_index) is not int or s.bin_index <= last_bin:
            raise ValueError("Unordered distance evidence")
        last_bin=s.bin_index
        if not _valid(s,lap):
            if segment:
                segments.append(segment)
                segment=[]
            continue
        valid_count+=1
        if segment and not _adjacent(segment[-1],s):
            segments.append(segment)
            segment=[]
        segment.append(s)
    if segment:
        segments.append(segment)
    windows=tuple(w for part in segments for w in _windows(part))
    classified=sum(len(w.points) for w in windows)
    return PhaseEvidence(lap.profile_id,lap.recording_id,lap.session_uid,lap.player_index,
        lap.lap,lap.setup_id,lap.exclusions,valid_count,
        len(lap.samples)-classified,windows,lap.eligible)


@dataclass(frozen=True)
class RepeatedPhase:
    bin_index: int
    phase: str
    laps: tuple[int, ...]
    points: tuple[PhasePoint, ...]


def matched_run(laps, *, min_laps=3, local_traffic=False, live_observation=False):
    """Select consecutive comparable measured laps within one stable setup run.

    Strict prefilter and same owner/session/configuration/conditions required.
    No comparison of different setups or claim of causal repeatability. A
    future diagnostic must still account for driving and track evolution.
    """
    if type(min_laps) is not int or not 3 <= min_laps <= 12:
        raise ValueError("Require at least three laps for recurring evidence")
    if len(laps)>256:
        raise ValueError("Lap evidence limit")
    if any(not isinstance(l,LapEvidence) for l in laps):
        raise TypeError("Measured laps required")
    from setup_traffic import TRAFFIC_EXCLUSIONS
    # Missing control samples elsewhere do not invalidate a locally covered
    # repeated corner. observe_lap still demands complete local evidence.
    allowed=TRAFFIC_EXCLUSIONS | ({"controls_unknown"} if live_observation else set())
    clean=sorted((l for l in laps if l.source==("LIVE_RAW" if live_observation else "REPLAY")
        and (l.eligible or (local_traffic and set(l.exclusions)<=allowed))),key=lambda l:l.start_sequence)
    if len(clean)<min_laps:
        return ()
    if any(a.end_sequence>b.start_sequence or a.lap>=b.lap for a,b in zip(clean,clean[1:])):
        raise ValueError("Duplicate or overlapping lap evidence")
    if len({(l.profile_id,l.recording_id,l.session_uid,l.player_index,l.setup_id,
             l.context,l.weather,l.compound) for l in clean})!=1:
        raise ValueError("Mixed recurring-phase context")
    if any(a.end_sequence!=b.start_sequence or b.lap!=a.lap+1 for a,b in zip(clean,clean[1:])):
        return ()
    if any(l.setup_id is None or l.context is None or l.weather is None or l.compound is None
           for l in clean):
        return ()
    # Provisional tight within-run bounds, not validated A/B matching.
    for field,limit in (("fuel_start_kg",6. if live_observation else 2.),("tyre_age_start",2.),("wear_start_percent",5.)):
        vals=[getattr(l,field) for l in clean]
        if not all(_finite(v) for v in vals) or max(vals)-min(vals)>limit:
            return ()
    return tuple(clean)


def repeated_phases(laps, *, min_laps=3):
    """Find recurring measured phase/bin pairs within a matched run."""
    clean=matched_run(laps,min_laps=min_laps)
    groups={}
    for l in clean:
        for w in classify_lap_phases(l).windows:
            for p in w.points:
                groups.setdefault((p.bin_index,p.phase),[]).append((l.lap,p))
    return tuple(RepeatedPhase(k[0],k[1],tuple(l for l,_ in pairs),
                 tuple(p for _,p in pairs)) for k,pairs in sorted(groups.items())
                 if len(pairs)>=min_laps)



# D1: conservative version-scoped circuit landmarks, no visual track asset.
PHASES={"approach_braking":"торможение","turn_entry":"вход в поворот",
        "cornering":"дуга поворота","turn_exit":"выход из поворота",
        "exit_acceleration":"разгон на выходе"}

# Hungaroring, F1 25 2026 packet/build 25.1.27, 4378 m timing distance.
# Number order: FIA 2026 Budapest circuit map, p. 2. Distance windows:
# repeated observed owned practice laps (rounded conservatively to 25 m).
# Not transferable to another build, circuit length, direction or sector.
# 1A/12A and gaps deliberately have no numbered claim.
HUNGARY_2026=(
    (1,1,550,700),(2,1,1025,1250),(3,1,1250,1425),
    (4,2,1750,1900),(5,2,1925,2225),(6,2,2325,2400),
    (7,2,2400,2475),(8,2,2525,2650),(9,2,2650,2825),
    (10,2,2850,3000),(11,2,3025,3200),(12,3,3475,3600),
    (13,3,3700,3925),(14,3,3950,4225),
)


@dataclass(frozen=True)
class TrackLocation:
    region: tuple
    sector: int | None
    phase: str | None
    corner: str | None=None
    direction: str | None=None

    @property
    def text(self):
        a,b=self.region
        parts=[]
        if self.corner:
            parts.append(("Связка поворотов " if "–" in self.corner else "Поворот ")+self.corner)
        elif self.direction:
            parts.append(self.direction+" поворот")
        if self.sector:
            parts.append(f"сектор {self.sector}")
        parts.append(f"участок {a:g}–{b:g} метров")
        if self.phase in PHASES:
            parts.append(PHASES[self.phase])
        return ", ".join(parts).capitalize()+"."

    @property
    def topic(self):
        return ("corner",self.corner,self.phase) if self.corner else ("distance",self.region,self.phase)


def locate(context,length,region,phase=None,sector=None,direction=None):
    if (not isinstance(region,tuple) or len(region)!=2 or
            any(type(x) not in (int,float) or not math.isfinite(x) for x in region)
            or not 0<=region[0]<region[1]<=30000):
        return None
    sector=sector if sector in (1,2,3) else None
    corner=None
    if (context.get("packet_format")==2026 and context.get("circuit_id")==9
            and context.get("game_build")== (25,1,27) and length==4378 and sector is not None):
        a,b=region
        # Whole evidence region must belong to one unambiguous landmark.
        rows=[n for n,s,lo,hi in HUNGARY_2026 if s==sector and lo<=a and b<=hi]
        if len(rows)==1:
            corner=str(rows[0])
        elif sector==2 and 2325<=a<2400<b<=2475:
            corner="6–7"
    return TrackLocation(region,sector,phase,corner,direction if direction in ("левый","правый") else None)


def related(region_a,region_b):
    """Same or neighbouring 50 m observation, not arbitrary sector-wide merge."""
    if not region_a or not region_b:
        return region_a==region_b
    return (region_a[0]<region_b[1]+50 and region_b[0]<region_a[1]+50
            and max(region_a[1],region_b[1])-min(region_a[0],region_b[0])<=250)
