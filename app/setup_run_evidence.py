"""0.9.5 A: bounded, non-causal lap evidence from authorized clean Replay.

Consumes Data Core measurements; no database, receiver, UI, ML or garage writes.
Distance bins avoid bias from packet rate. Missing evidence fails closed.
"""
from dataclasses import dataclass, replace
from copy import copy, deepcopy
import math
from statistics import median

from setup_telemetry import configuration_id
from setup_wheel_rotation import RotationDetector, BrakeRotationDetector, WheelFrame
from setup_traffic import classify, merge, CLEAR, NEAR, UNKNOWN, ROSTER_TTL, local_proximity
from dynamics_telemetry import PACKET_CHANNELS
from dynamics_telemetry import SETUP_SIGNAL_CHANNELS as SETUP_CHANNELS

BIN_METRES = 50
FINE_BIN_METRES = 10  # measured subsegments, no interpolation
FINE_RETAIN_LAPS = 12  # bounded recent working set; RAW archive remains unchanged
MAX_LAPS = 256
# Game-clock age, not wall clock. Slow session/setup packets have their own
# cadence. These limits are conservative engineering hypotheses, not physics.
TTL = {0: .25, 1: 2.0, 2: .25, 5: 2.0, 6: .25, 7: .5, 10: 1.0, 13: .25, 16: .5}
MIN_COVERAGE = .85
# Missing interior resource samples are not discontinuities. Require actual
# boundary observations, at least 90% spatial coverage and <=1 s unknown
# stretches; no interpolation, and any observed contradiction still vetoes.
RESOURCE_MIN_COVERAGE = .90
RESOURCE_MAX_GAP_SECONDS = 1.0
RUN_CHANNELS = {
    0: ("g_lateral","g_longitudinal","g_vertical"),
    1: ("weather","safety_car"),
    2: ("lap","lap_distance","lastlap","lap_invalid","pit_status","driver_status"),
    6: ("speed","throttle","brake","steer") +
       tuple("tyre_"+kind+"_"+w for kind in ("surface_temp","inner_temp")
                for w in ("rl","rr","fl","fr")),
    7: ("compound","fuel","age","ers"),
    10: ("damage_max","tyre_wear_max") + tuple("tyre_wear_"+w for w in ("rl","rr","fl","fr")),
    13: ("wheel_slip_ratio_rl","wheel_slip_ratio_rr") +
        tuple("wheel_speed_"+w for w in ("rl","rr","fl","fr")),
}
# Selectively project the existing decoded channels and additional engineering
# fields. Only distance-bin summaries persist; no per-packet history growth.
RUN_CHANNELS[6]+= ("gear","rpm")
for kind in set(PACKET_CHANNELS)|set(SETUP_CHANNELS):
    RUN_CHANNELS[kind]=tuple(sorted(set(RUN_CHANNELS.get(kind,())) |
        set(PACKET_CHANNELS.get(kind,())) | set(SETUP_CHANNELS.get(kind,()))))


@dataclass(frozen=True)
class SensorBlock:
    packet: int
    sequence: int
    game_seconds: float
    values: tuple


@dataclass(frozen=True)
class DistanceSample:
    bin_index: int
    sequence: int
    speed_kph: float
    throttle: float
    brake: float
    steer: float
    rear_slip_wire: tuple | None
    distance_m: float | None = None
    game_seconds: float | None = None
    control_sequence: int | None = None
    lateral_g: float | None = None
    longitudinal_g: float | None = None
    g_sequence: int | None = None
    motion_sequence: int | None = None
    vertical_g: float | None = None
    tyre_surface_c: tuple | None = None
    tyre_inner_c: tuple | None = None
    tyre_wear_pct: tuple | None = None
    damage_sequence: int | None = None
    sensor_blocks: tuple[SensorBlock,...] = ()


@dataclass(frozen=True)
class LapConditions:
    """Additional A/B observations; absent fields never imply equal conditions."""
    setup_values: tuple
    team_id: int
    environment: tuple
    track_length_m: int
    wear_start: tuple
    wear_end: tuple | None
    fuel_end: float | None
    start_sources: tuple
    end_sources: tuple
    temperature_range: tuple
    auxiliary_setup: tuple


@dataclass(frozen=True)
class ResourceBoundary:
    fuel: float | None
    compound: int | None
    age: int | None
    wear_max: float | None
    wear_wheels: tuple | None
    damage_max: float | None
    status_sequence: int | None
    damage_sequence: int | None


@dataclass(frozen=True)
class LapResources:
    start: ResourceBoundary
    end: ResourceBoundary
    coverage: tuple  # (channel, fraction, largest unobserved gap seconds)
    changes: tuple
    fuel_used_kg: float | None
    wear_delta_pp: tuple | None


def _resource_number(value, low, high):
    return value if type(value) in (int,float) and math.isfinite(value) and low<=value<=high else None


class ResourceTracker:
    """Actual bounded resource observations; never fill missing wire samples."""
    def __init__(self):
        self.start=None
        self.previous={}
        self.bins={k:set() for k in ("status","fuel","tyres","wear","wheels","damage")}
        self.last_ok={k:None for k in self.bins}
        self.missing={k:None for k in self.bins}
        self.gaps={k:0. for k in self.bins}
        self.changes=set()

    @staticmethod
    def boundary(status,damage,status_seq,damage_seq):
        fuel=_resource_number(status.get("fuel"),0,200)
        compound=status.get("compound")
        age=_resource_number(status.get("age"),0,255)
        wear=_resource_number(damage.get("tyre_wear_max"),0,100)
        wheels=tuple(_resource_number(damage.get("tyre_wear_"+w),0,100) for w in ("rl","rr","fl","fr"))
        return ResourceBoundary(fuel,int(compound) if compound in (7,8,16,17,18) else None,
            int(age) if age is not None and age==int(age) else None,wear,
            wheels if None not in wheels else None,
            _resource_number(damage.get("damage_max"),0,100),
            status_seq if status else None,damage_seq if damage else None)

    def detect_changes(self, b):
        # Compare only successive actually measured values, even when another
        # channel in the same packet is missing.
        for name,value in (("fuel",b.fuel),("compound",b.compound),("age",b.age),
                           ("wear",b.wear_max),("wheels",b.wear_wheels)):
            if value is None:
                continue
            old=self.previous.get(name)
            if old is not None and (
                (name=="fuel" and value>old+.1) or
                (name=="compound" and value!=old) or
                (name=="age" and not 0<=value-old<=1) or
                (name=="wear" and value<old-.1) or
                (name=="wheels" and any(v<w-.1 for v,w in zip(value,old)))):
                self.changes.add(name)
            if old is not None and name=="fuel":
                value=min(old,value)
            elif old is not None and name=="wear":
                value=max(old,value)
            elif old is not None and name=="wheels":
                value=tuple(max(v,w) for v,w in zip(value,old))
            self.previous[name]=value
        if b.damage_max is not None and b.damage_max>0:
            self.changes.add("damage")
    def observe(self, boundary, now, bin_index):
        b=boundary
        if self.start is None:
            self.start=b
        self.detect_changes(b)
        available={"status":None not in (b.fuel,b.compound,b.age),
                   "fuel":b.fuel is not None,"tyres":None not in (b.compound,b.age),
                   "wear":b.wear_max is not None,"wheels":b.wear_wheels is not None,
                   "damage":b.damage_max is not None}
        for k,valid in available.items():
            since=self.missing[k]
            if since is not None:
                self.gaps[k]=max(self.gaps[k],now-since)
            if valid:
                self.missing[k]=None
                self.last_ok[k]=now
                if bin_index is not None:
                    self.bins[k].add(bin_index)
            elif since is None:
                self.missing[k]=now if self.last_ok[k] is None else self.last_ok[k]
                self.gaps[k]=max(self.gaps[k],now-self.missing[k])

    def adequate(self, channel, expected):
        return expected>0 and len(self.bins[channel])/expected>=RESOURCE_MIN_COVERAGE and self.gaps[channel]<=RESOURCE_MAX_GAP_SECONDS

    def finish(self, end, expected, full_lap):
        a=self.start
        if a is None:
            return None
        coverage=tuple((k,min(1.,len(v)/expected) if expected else 0.,self.gaps[k])
                       for k,v in self.bins.items())
        fuel=(a.fuel-end.fuel if full_lap and "fuel" not in self.changes and self.adequate("fuel",expected)
              and a.fuel is not None and end.fuel is not None and a.fuel>=end.fuel
              and a.status_sequence!=end.status_sequence else None)
        wear=(tuple(y-x for x,y in zip(a.wear_wheels,end.wear_wheels))
              if full_lap and not self.changes.intersection(("compound","age","wear","wheels"))
              and self.adequate("wheels",expected) and self.adequate("tyres",expected)
              and a.compound is not None and a.compound==end.compound
              and a.age is not None and end.age is not None
              and a.wear_wheels is not None and end.wear_wheels is not None
              and a.damage_sequence!=end.damage_sequence
              and all(y>=x for x,y in zip(a.wear_wheels,end.wear_wheels)) else None)
        return LapResources(a,end,coverage,tuple(sorted(self.changes)),fuel,wear)


@dataclass(frozen=True)
class LapEvidence:
    recording_id: str
    profile_id: str
    session_uid: str
    player_index: int
    start_sequence: int
    end_sequence: int
    lap: int
    lap_time_ms: int | None
    setup_id: str | None
    context: tuple | None
    weather: int | None
    compound: int | None
    fuel_start_kg: float | None
    tyre_age_start: int | None
    wear_start_percent: float | None
    coverage: float
    samples: tuple[DistanceSample, ...]
    exclusions: tuple[str, ...]
    rotation_episodes: tuple = ()
    conditions: LapConditions | None = None
    traffic_bins: tuple = ()  # ordered (distance bin, context), independent of control sampling
    resources: LapResources | None = None
    source: str = "REPLAY"
    local_traffic_bins: tuple = ()
    track_length_m: int | None = None
    sector_starts_m: tuple | None = None
    game_completed: bool = False  # observed consecutive LapData transition
    game_valid: bool | None = None  # observed validity independently of measurement quality
    # Independently retained first actual sample in each 10 m interval.
    # Its bin_index remains the owning 50 m bin; existing coverage and
    # strict A/B are unchanged. Absent subsegments are not filled.
    fine_samples: tuple[DistanceSample, ...] = ()

    @property
    def eligible(self):
        """Only ready for subsequent matching, NOT proof of comparable runs."""
        return not self.exclusions


class RunEvidenceCollector:
    """Streaming owner-bound collector, accepts consecutive clean batches.

    Construct per authorized reader. A discontinuity drops the open lap;
    no completed lap or setup is synthesized at a seam or end of stream.
    """
    def __init__(self, *, profile_id, recording_id, session_uid, player_index, source="REPLAY"):
        if (not all(isinstance(x, str) and x.strip() for x in
                    (profile_id, recording_id, session_uid))
                or type(player_index) is not int or not 0 <= player_index < 24
                or source not in ("REPLAY","LIVE_RAW")):
            raise ValueError("Invalid evidence owner")
        self.owner = (profile_id, recording_id, session_uid, player_index)
        self.source=source
        self.provenance="clean-raw" if source=="REPLAY" else "live-raw"
        self.previous = None
        self.cache = {}
        self.context = None
        self.length = None
        self.sector_starts_m = None
        self.setup_id = None
        self.setup_values = self.environment = self.team_id = self.team_sequence = None
        self.auxiliary_setup = None
        self.roster = None
        self.current = None
        self.laps = []
        self.rotation = RotationDetector()
        self.brake_rotation = BrakeRotationDetector()
        self.traffic_previous = None

    def checkpoint(self):
        """Bounded LIVE caller snapshot of the observed prefix.

        Samples and cached packet projections are immutable after insertion.
        Copy every mutable accumulator, not the original packet stream or
        completed lap list. Reset high-rate trend detectors across the seam.
        The owner must prove native FLBK and a near, forward resume.
        """
        result=copy(self)
        result.cache=self.cache.copy()
        result.laps=[]
        result.rotation=RotationDetector()
        result.brake_rotation=BrakeRotationDetector()
        result.traffic_previous=None
        c=self.current
        if c is not None:
            current=c.copy()
            for key in ("bins","fine_bins","traffic","local_traffic","reasons","rotations"):
                current[key]=copy(c[key])
            current["resources"]=deepcopy(c["resources"])
            current["ab"]=deepcopy(c["ab"])
            result.current=current
        return result

    def _reset(self):
        self.cache.clear()
        self.rotation.reset()
        self.brake_rotation.reset()
        self.context = self.length = self.setup_id = self.current = None
        self.sector_starts_m = None
        self.setup_values = self.environment = self.team_id = self.team_sequence = None
        self.auxiliary_setup = None
        self.roster = None
        self.traffic_previous = None

    def _get(self, kind, clock):
        entry = self.cache.get(kind)
        if entry is None or not 0 <= clock - entry[0] <= TTL[kind]:
            return {}
        return entry[1]

    def _new_lap(self, lap, row, distance, *, observed_boundary):
        self.rotation.reset()
        self.brake_rotation.reset()
        self.current = dict(lap=lap, start=row.sequence, distance=distance,
                            setup=None, context=self.context, length=self.length, sectors=self.sector_starts_m,
                            weather=None, compound=None, fuel=None, age=None,
                            wear=None, reasons=set(), bins={}, fine_bins={}, rotations=[], ab=None, ab_invalid=False,
                            ab_initialized=False, traffic={}, local_traffic={}, resources=ResourceTracker(), initialized=False, game_valid=None)
        if not observed_boundary or not -20 <= distance <= 100:
            self.current["reasons"].add("partial_start")

    @staticmethod
    def _wheels(damage):
        values = tuple(damage.get("tyre_wear_"+w) for w in ("rl","rr","fl","fr"))
        return values if all(v is not None and 0 <= v <= 100 for v in values) else None

    def _sources(self):
        return tuple(self.cache[k][2] for k in (1,5,7,10)) + (self.team_sequence,)

    def _ab_sample(self, c, now, setup, status, damage):
        env = self.environment if self._get(1,now) else None
        wear = self._wheels(damage)
        environmental_valid = (env is not None and len(env)==4 and
                 all(v is not None for v in env) and -25 <= env[0] <= 85
                 and -25 <= env[1] <= 65 and env[2] in (0,1) and env[3] in range(4)
                 and self.team_id is not None and setup is not None and
                 self.setup_values is not None and self.auxiliary_setup is not None)
        fuel=_resource_number(status.get("fuel"),0,200)
        valid=environmental_valid and wear is not None and fuel is not None
        if not c["ab_initialized"]:
            c["ab_initialized"] = True
            if valid:
                c["ab"] = dict(values=self.setup_values, team=self.team_id, env=env,
                               wear=wear, sources=self._sources(), aux=self.auxiliary_setup,
                               temps=[env[0],env[0],env[1],env[1]], fuel=status["fuel"])
        a = c["ab"]
        if (not environmental_valid or a is None or a["team"] != self.team_id
                or a["values"] != self.setup_values or a["aux"] != self.auxiliary_setup
                or a["env"][2:] != env[2:]
                or (fuel is not None and fuel > a["fuel"]+.1)
                or (wear is not None and any(v < w-.1 for v,w in zip(wear,a["wear"])))):
            c["ab_invalid"] = True
        else:
            t=a["temps"]
            t[:]=[min(t[0],env[0]),max(t[1],env[0]),min(t[2],env[1]),max(t[3],env[1])]

    def _resource_boundary(self, status, damage):
        return ResourceTracker.boundary(status,damage,
            self.cache[7][2] if status else None,self.cache[10][2] if damage else None)

    def _finish(self, row, lastlap):
        c = self.current
        if c is None:
            return
        reasons = c["reasons"]
        if c["length"] is None or c["distance"] < c["length"] - 150:
            reasons.add("partial_finish")
        coverage = (min(1., len(c["bins"]) / math.ceil(c["length"] / BIN_METRES))
                    if c["length"] else 0.)
        if coverage < MIN_COVERAGE:
            reasons.add("coverage")
        if not c["length"] or len(c["traffic"]) < math.ceil(c["length"]/BIN_METRES):
            reasons.add("traffic_unknown")
        if type(lastlap) not in (int, float) or not 30000 <= lastlap <= 600000:
            lastlap = None
            reasons.add("lap_time")
        if len(self.laps) >= MAX_LAPS:
            raise ValueError("Evidence lap limit exceeded")
        expected=math.ceil(c["length"]/BIN_METRES) if c["length"] else 0
        status=self._get(7,row.game_seconds)
        damage=self._get(10,row.game_seconds)
        tracker=c["resources"]
        end=self._resource_boundary(status,damage)
        tracker.observe(end,row.game_seconds,None)
        start=tracker.start
        full=not reasons.intersection(("partial_start","partial_finish","distance_regression","distance_gap","pit_or_non_flying","lap_time"))
        resources=tracker.finish(end,expected,full)
        if (None in (start.fuel,start.compound,start.age,start.wear_max,
                     end.fuel,end.compound,end.age,end.wear_max)
                or not tracker.adequate("status",expected) or not tracker.adequate("wear",expected)):
            reasons.add("tyre_or_fuel_unknown")
        if tracker.changes.intersection(("fuel","compound","age","wear","wheels")):
            reasons.add("tyre_or_fuel_changed")
        if (start.damage_max is None or end.damage_max is None or "damage" in tracker.changes
                or not tracker.adequate("damage",expected)):
            reasons.add("damage_or_unknown")
        a=c["ab"]
        conditions=None
        if (a is not None and not c["ab_invalid"] and end.status_sequence is not None
                and end.damage_sequence is not None and end.fuel is not None
                and end.wear_wheels is not None and tracker.adequate("wheels",expected)
                and not tracker.changes):
            self._ab_sample(c,row.game_seconds,self.setup_id if (5 in self.cache and 0 <= row.game_seconds-self.cache[5][0] <= TTL[5])
                            else None,status,damage)
            if not c["ab_invalid"]:
                conditions=LapConditions(a["values"],a["team"],a["env"],c["length"],
                    a["wear"],self._wheels(damage),status.get("fuel"),a["sources"],
                    self._sources(),tuple(a["temps"]),a["aux"])
        self.laps.append(LapEvidence(
            self.owner[1], self.owner[0], self.owner[2], self.owner[3],
            c["start"], row.sequence, c["lap"], int(lastlap) if lastlap else None,
            c["setup"], c["context"], c["weather"], c["compound"], c["fuel"],
            c["age"], c["wear"], coverage,
            tuple(c["bins"][i] for i in sorted(c["bins"])), tuple(sorted(reasons)),
            tuple(c["rotations"]),conditions,tuple(sorted(c["traffic"].items())),resources,self.source,tuple(sorted(c["local_traffic"].items())),c["length"],c["sectors"],True,c["game_valid"],
            tuple(c["fine_bins"][i] for i in sorted(c["fine_bins"]))))
        # Keep only the recent fine-grained working set, not all 256 laps.
        # Coarse evidence, resource measurements and original recordings
        # remain unchanged. A pending/active experiment retains its own
        # immutable baseline references independently.
        if len(self.laps)>FINE_RETAIN_LAPS:
            i=len(self.laps)-FINE_RETAIN_LAPS-1
            self.laps[i]=replace(self.laps[i],fine_samples=())

    def feed(self, rows):
        for row in rows:
            if (row.profile_id, row.recording_id, row.session_uid, row.player_index) != self.owner:
                self._reset()
                raise ValueError("Evidence owner mismatch")
            if (type(row.sequence) is not int or row.sequence < 1
                    or not math.isfinite(row.game_seconds) or row.game_seconds < 0):
                self._reset()
                raise ValueError("Invalid evidence chronology")
            now = row.game_seconds
            if self.previous:
                seq, clock = self.previous
                if row.sequence <= seq:
                    self._reset()
                    raise ValueError("Out-of-order evidence")
                if row.sequence != seq + 1 or now < clock or now - clock > 1:
                    self._reset()
            if row.break_before:
                self._reset()
            self.previous = (row.sequence, now)
            facts = {}
            for f in row.facts:
                if (f.source != self.source or f.profile_key != self.owner[0]
                        or f.session_key != self.owner[2] or f.observed_at != now
                        or f.provenance != f"{self.provenance}:{self.owner[1]}:{row.sequence}"
                        or not math.isfinite(f.value)):
                    self._reset()
                    raise ValueError("Unverified evidence fact")
                facts[f.channel] = f.value
            kind = row.packet_id
            if kind in TTL:
                self.cache[kind] = (now, facts, row.sequence)
            # Check every actual status/damage packet, even one overwritten
            # before the next lap-distance packet. No fabricated coverage.
            if self.current is not None and kind in (7,10):
                self.current["resources"].detect_changes(ResourceTracker.boundary(
                    facts if kind==7 else {},facts if kind==10 else {},
                    row.sequence if kind==7 else None,row.sequence if kind==10 else None))
            if kind == 1:
                if (self.context != row.session_context or self.length != row.track_length_m):
                    # Same UID can be reused across session stages.
                    self._reset()
                    self.cache[1] = (now, facts, row.sequence)
                self.context, self.length = row.session_context, row.track_length_m
                sectors=getattr(row,"sector_starts_m",None)
                # Geometry is a separate observation; do not invalidate lap
                # timing or setup on a bad split. Contradiction vetoes number.
                if self.current is not None and self.current["sectors"]!=sectors:
                    self.current["sectors"]=None
                self.sector_starts_m=sectors
                self.environment = row.environment
            if kind == 4:
                if self.current and self.team_id != row.team_id:
                    self.current["ab_invalid"] = True
                self.team_id, self.team_sequence = row.team_id, row.sequence
                self.roster = (now,row.roster_count)
            if kind == 5:
                s = row.setup
                if s is not None and (s.session_uid != self.owner[2] or
                                      s.player_index != self.owner[3] or s.session_time != now):
                    self._reset()
                    raise ValueError("Setup evidence owner mismatch")
                self.setup_id = configuration_id(s.as_dict()) if s is not None else None
                self.setup_values = s.values if s is not None else None
                self.auxiliary_setup = (s.engine_braking_percent,s.ballast) if s is not None else None
                if self.current and self.current["setup"] != self.setup_id:
                    self.current["reasons"].add("setup_changed")
                    self.rotation.reset()
                    self.brake_rotation.reset()
            if self.current and kind == 1:
                if facts.get("weather") != self.current["weather"]:
                    self.current["reasons"].add("weather_changed")
                if facts.get("safety_car") != 0:
                    self.current["reasons"].add("caution")
            if kind==13 and self.current is not None:
                lapdata=self._get(2,now)
                controls=self._get(6,now)
                if (lapdata.get("lap")==self.current["lap"]
                        and all(k in controls for k in ("speed","throttle","brake","steer"))
                        and "lap_distance" in lapdata
                        and now-self.cache[2][0]<=.10 and now-self.cache[6][0]<=.10):
                    wheel=tuple(facts.get("wheel_speed_"+w) for w in ("rl","rr","fl","fr"))
                    # Event detector uses observed high-rate Motion Ex, not
                    # the 50 m samples. Missing fresh inputs reset it.
                    frame=WheelFrame(now,row.sequence,self.cache[2][2],
                        self.cache[6][2],lapdata["lap_distance"],controls["speed"],
                        controls["throttle"],controls["brake"],controls["steer"],wheel)
                    status=self._get(7,now)
                    events=self.rotation.feed(frame)+self.brake_rotation.feed(frame,
                        abs_enabled=status.get("abs_enabled"),
                        surface=tuple(controls.get("surface_type_"+w) for w in ("rl","rr","fl","fr")),
                        forces=tuple(facts.get("wheel_vert_force_"+w) for w in ("rl","rr","fl","fr")),
                        status_sequence=self.cache[7][2] if status else None,motion_sequence=row.sequence)
                    for event in events:
                        if len(self.current["rotations"])<128:
                            self.current["rotations"].append(event)
                        else:
                            self.current["reasons"].add("rotation_event_limit")
                else:
                    self.rotation.reset()
                    self.brake_rotation.reset()
            if kind != 2:
                continue
            lap, distance = facts.get("lap"), facts.get("lap_distance")
            if (lap is None or lap != int(lap) or not 1 <= lap <= 255
                    or distance is None or not -100 <= distance <= 30000):
                self.current = None
                self.rotation.reset()
                self.brake_rotation.reset()
                continue
            lap = int(lap)
            if self.current is None:
                self._new_lap(lap, row, distance, observed_boundary=False)
            elif lap != self.current["lap"]:
                consecutive = lap == self.current["lap"] + 1
                if consecutive:
                    # An observed game lap transition is independent of how
                    # many distance bins we measured. A late boundary cannot
                    # prove a complete measurement or authorize strict A/B.
                    if not -20 <= distance <= 100:
                        self.current["reasons"].add("partial_finish")
                    self._finish(row, facts.get("lastlap"))
                self._new_lap(lap, row, distance, observed_boundary=consecutive)
            c = self.current
            r = c["reasons"]
            if distance < c["distance"] - 20:
                r.add("distance_regression")
            if distance > c["distance"] + 150:
                r.add("distance_gap")
            c["distance"] = max(distance, c["distance"])
            context = self._get(1, now)
            status = self._get(7, now)
            damage = self._get(10, now)
            control = self._get(6, now)
            motion = self._get(13, now)
            g_force = self._get(0, now)
            setup = self.setup_id if 5 in self.cache and 0 <= now-self.cache[5][0] <= TTL[5] else None
            boundary=self._resource_boundary(status,damage)
            bin_index=int(distance//BIN_METRES) if self.length and 0<=distance<self.length else None
            c["resources"].observe(boundary,now,bin_index)
            if not c["initialized"]:
                c["initialized"]=True
                c["setup"], c["weather"] = setup, context.get("weather")
                c["compound"], c["fuel"], c["age"], c["wear"] = (
                    boundary.compound,boundary.fuel,boundary.age,boundary.wear_max)
            self._ab_sample(c,now,setup,status,damage)
            if setup is None or setup != c["setup"]:
                r.add("setup_missing_or_changed")
            if (self.context is None or len(self.context) != 13
                    or self.context[9] not in (1,2,3,4)
                    or self.context[11] != 0 or self.length is None):
                r.add("practice_context_unknown")
            if context.get("safety_car") != 0:
                r.add("caution_or_unknown")
            if context.get("weather") is None or context.get("weather") != c["weather"]:
                r.add("weather_missing_or_changed")
            invalid=facts.get("lap_invalid")
            if invalid != 0:
                r.add("invalid_or_unknown")
            if invalid == 1:
                c["game_valid"]=False
            elif invalid == 0 and c["game_valid"] is not False:
                c["game_valid"]=True
            elif c["game_valid"] is not False:
                c["game_valid"]=None
            if facts.get("pit_status") != 0 or facts.get("driver_status") not in (1,4):
                r.add("pit_or_non_flying")
            if self.length is None or not 0 <= distance < self.length:
                continue
            roster_count = (self.roster[1] if self.roster is not None and
                            0 <= now-self.roster[0] <= ROSTER_TTL else None)
            traffic=classify(row.traffic_slots,self.owner[3],self.length,roster_count)
            i = int(distance // BIN_METRES)
            local=local_proximity(row.traffic_slots,self.owner[3],self.length,roster_count,
                                  now,self.traffic_previous,strict=traffic)
            self.traffic_previous=(now,row.traffic_slots)
            c["local_traffic"][i]=merge(c["local_traffic"].get(i,CLEAR),local)
            c["traffic"][i]=merge(c["traffic"].get(i,CLEAR),traffic)
            if traffic != CLEAR:
                r.add("traffic_near" if traffic==NEAR else "traffic_unknown")
            if not all(k in control for k in ("speed","throttle","brake","steer")):
                r.add("controls_unknown")
                continue
            i = int(distance // BIN_METRES)
            fine_i = int(distance // FINE_BIN_METRES)
            if i not in c["bins"] or fine_i not in c["fine_bins"]:
                slip = tuple(motion.get("wheel_slip_ratio_"+w) for w in ("rl","rr"))
                def wheels(data,channel):
                    values=tuple(data.get(channel+"_"+w) for w in ("rl","rr","fl","fr"))
                    return values if any(v is not None for v in values) else None
                sample = DistanceSample(i, row.sequence, control["speed"],
                    control["throttle"], control["brake"], control["steer"],
                    slip if None not in slip else None, distance, now,
                    self.cache[6][2], g_force.get("g_lateral"),
                    g_force.get("g_longitudinal"),
                    self.cache[0][2] if g_force else None,
                    self.cache[13][2] if motion else None,
                    g_force.get("g_vertical"),
                    wheels(control,"tyre_surface_temp"),wheels(control,"tyre_inner_temp"),
                    wheels(damage,"tyre_wear"),self.cache[10][2] if damage else None,
                    tuple(SensorBlock(k,self.cache[k][2],self.cache[k][0],tuple(sorted(data.items())))
                          for k in (0,2,6,7,10,13,16) if (data:=self._get(k,now))))
                # Reuse the identical immutable sample at the coarse anchor.
                # The 30 km validated distance bound caps fine storage at
                # 3,000 rows per lap (typically <600). No per-packet history.
                c["bins"].setdefault(i,sample)
                c["fine_bins"].setdefault(fine_i,sample)
        return tuple(self.laps)

    def finish(self):
        """Discard the unfinished final lap; no file writes."""
        self.current = None
        return tuple(self.laps)


def pace_observation(laps):
    """Descriptive only; keep unqualified laps out and never rank setups."""
    clean = [lap for lap in laps if lap.eligible]
    if not clean:
        return None
    if len({(x.profile_id,x.recording_id,x.session_uid,x.player_index,x.setup_id,
             x.context,x.weather,x.compound) for x in clean}) != 1:
        raise ValueError("Mixed setup or context")
    return dict(laps=len(clean), best_ms=min(x.lap_time_ms for x in clean),
                median_ms=median(x.lap_time_ms for x in clean),
                evidence=tuple((x.start_sequence,x.end_sequence) for x in clean))


def read_run_evidence(cursor, index, *, recording_id, session_uid, player_index, progress=None):
    """Worker-only entry: stream existing authorized clean references in batches.

    The owner must already authorize the recording and validate the index.
    No direct SQLite access, new index, or changes to the source.
    """
    from data_core_replay import MAX_BATCH, read_clean_measurements
    from replay_stream_090 import ReplayTimelineError090

    if len(index.references) > 2_000_000:
        raise ReplayTimelineError090("Run evidence scan limit")
    if index.unresolved_flashback or index.unresolved_restart:
        raise ReplayTimelineError090("Unresolved run evidence chronology")
    cursor._authorized()
    collector = RunEvidenceCollector(profile_id=cursor.profile_id,
        recording_id=recording_id, session_uid=session_uid, player_index=player_index)
    for start in range(0,len(index.references),MAX_BATCH):
        collector.feed(read_clean_measurements(cursor,index,recording_id=recording_id,
            session_uid=session_uid,player_index=player_index,start=start,
            fact_channels_by_packet=RUN_CHANNELS))
        if progress is not None:
            progress(start,min(start+MAX_BATCH,len(index.references)))
    cursor._authorized()
    return collector.finish()

