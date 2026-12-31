"""0.9.5 controlled, owner-bound A/B observations, not causal setup optimization."""
from dataclasses import dataclass
from statistics import median
import math

from setup_telemetry import FIELDS, configuration_id

METHOD = "ARE-AB-1"
MIN_LAPS, MAX_LAPS = 3, 8
OBJECTIVES = ("pace", "consistency", "tyre_life", "balanced")


@dataclass(frozen=True)
class ExperimentContext:
    profile_id: str
    car_revision: str
    objective: str
    # Explicit driver attestations, never inferred from telemetry.
    conditions_confirmed: bool = False
    cross_session_confirmed: bool = False


@dataclass(frozen=True)
class LapRef:
    recording_id: str
    session_uid: str
    player_index: int
    lap: int
    start_sequence: int
    end_sequence: int


def reference(lap):
    return LapRef(lap.recording_id, lap.session_uid, lap.player_index,
                  lap.lap, lap.start_sequence, lap.end_sequence)


@dataclass(frozen=True)
class ExperimentRecipe:
    context: ExperimentContext
    baseline: tuple[LapRef, ...]
    variant: tuple[LapRef, ...]


@dataclass(frozen=True)
class ExperimentResult:
    recipe: ExperimentRecipe
    status: str
    reasons: tuple[str, ...] = ()
    method: str = METHOD
    changes: tuple = ()
    paired_delta_ms: tuple = ()
    median_delta_ms: float | None = None
    noise_ms: float | None = None
    baseline_mad_ms: float | None = None
    variant_mad_ms: float | None = None
    baseline_wear_pp: tuple | None = None
    variant_wear_pp: tuple | None = None
    baseline_fuel_kg: float | None = None
    variant_fuel_kg: float | None = None
    pace_status: str | None = None
    consistency_status: str | None = None
    wear_status: str | None = None
    evidence_sources: tuple = ()
    objective_status: str | None = None


def _finite(value, low, high):
    return type(value) in (int,float) and math.isfinite(value) and low <= value <= high


def _wheels(values):
    return (isinstance(values,tuple) and len(values)==4
            and all(_finite(v,0,100) for v in values))


def _mad(values):
    center=median(values)
    return median(abs(v-center) for v in values)


def _measured(lap, *, source="REPLAY", local_traffic=False, regional_controls=False):
    from setup_traffic import TRAFFIC_EXCLUSIONS
    c=lap.conditions
    allowed=TRAFFIC_EXCLUSIONS | ({"controls_unknown"} if regional_controls else set())
    usable=lap.eligible or (local_traffic and set(lap.exclusions)<=allowed)
    if (lap.source!=source or not usable or c is None or lap.context is None or len(lap.context)!=13
            or any(lap.context[i] is None for i in (0,1,2,3,4,5,9,10,11,12))
            or lap.context[9] not in (1,2,3,4) or lap.context[11:]!=(0,0)
            or lap.weather not in (0,1,2) or lap.compound not in (16,17,18)
            or not _finite(lap.lap_time_ms,30000,600000)
            or not _finite(lap.fuel_start_kg,0,200)
            or not _finite(lap.tyre_age_start,0,255)
            or not _wheels(c.wear_start)
            or not _finite(c.team_id,0,65534) or not _finite(c.track_length_m,1000,30000)
            or not isinstance(c.environment,tuple) or len(c.environment)!=4
            or not _finite(c.environment[0],-25,85) or not _finite(c.environment[1],-25,65)
            or c.environment[2] not in (0,1) or c.environment[3] not in range(4)
            or len(c.temperature_range)!=4
            or not all(_finite(v,-25,85) for v in c.temperature_range)
            or not c.temperature_range[0] <= c.environment[0] <= c.temperature_range[1]
            or not c.temperature_range[2] <= c.environment[1] <= c.temperature_range[3]
            or len(c.auxiliary_setup)!=2
            or not all(_finite(v,0,100) for v in c.auxiliary_setup)
            or len(c.setup_values)!=len(FIELDS)):
        return False
    if any(len(s)!=5 or any(type(v) is not int or not 1<=v<=limit for v in s)
           for s,limit in ((c.start_sources,lap.start_sequence),(c.end_sources,lap.end_sequence))):
        return False
    try:
        return configuration_id(dict(zip(FIELDS,c.setup_values)))==lap.setup_id
    except (ValueError,TypeError):
        return False


def _trial(laps, *, source="REPLAY", local_traffic=False, regional_controls=False):
    first=laps[0]
    def key(l):
        c=l.conditions
        return (l.recording_id,l.session_uid,l.player_index,l.setup_id,l.context,
                l.weather,l.compound,c.team_id,c.environment[2:],c.track_length_m,c.auxiliary_setup)
    return (all(_measured(l,source=source,local_traffic=local_traffic,regional_controls=regional_controls) for l in laps)
            and all(key(l)==key(first) for l in laps)
            and all(a.end_sequence==b.start_sequence and a.lap+1==b.lap
                    for a,b in zip(laps,laps[1:]))
            and all(l.start_sequence<l.end_sequence for l in laps)
            and all(0<=b.tyre_age_start-a.tyre_age_start<=1 and b.fuel_start_kg<=a.fuel_start_kg+.1
                    and all(y>=x-.1 for x,y in zip(a.conditions.wear_start,b.conditions.wear_start))
                    for a,b in zip(laps,laps[1:])))


def _wear(laps):
    # Average measured per-lap change for each wheel; a missing or negative
    # measurement invalidates the entire wear metric, not just one wheel.
    changes=[]
    for l in laps:
        c=l.conditions
        if not _wheels(c.wear_end) or any(b<a for a,b in zip(c.wear_start,c.wear_end)):
            return None
        changes.append(tuple(b-a for a,b in zip(c.wear_start,c.wear_end)))
    return tuple(sum(row[i] for row in changes)/len(changes) for i in range(4))


def _fuel(laps):
    deltas=[]
    for l in laps:
        end=l.conditions.fuel_end
        if not _finite(end,0,l.fuel_start_kg):
            return None
        deltas.append(l.fuel_start_kg-end)
    return sum(deltas)/len(deltas)


def observed_pace(a,b):
    """Paired measured lap times; no causal claim or universal optimum."""
    at,bt=tuple(l.lap_time_ms for l in a),tuple(l.lap_time_ms for l in b)
    delta=tuple(v-u for u,v in zip(at,bt))
    mid=median(delta)
    am,bm=_mad(at),_mad(bt)
    noise=max(150,2*am,2*bm,2*_mad(delta))
    votes=sum(d<0 if mid<0 else d>0 for d in delta)
    pace=("observed_faster" if mid<0 else "observed_slower") if (
        abs(mid)>noise and votes*4>=len(delta)*3) else "inconclusive"
    return delta,mid,am,bm,noise,pace


def observed_wear(a,b):
    aw,bw=_wear(a),_wear(b)
    wear=None
    if aw is not None and bw is not None:
        wd=tuple(v-u for u,v in zip(aw,bw))
        wear=("mixed" if max(wd)>.2 and min(wd)<-.2 else "worse" if max(wd)>.2
              else "better" if min(wd)<-.2 else "inconclusive")
    return aw,bw,wear


def evaluate(context, baseline, variant):
    a,b=tuple(baseline),tuple(variant)
    if not isinstance(context.profile_id,str) or not context.profile_id.strip():
        raise ValueError("Invalid experiment profile")
    if any(l.profile_id!=context.profile_id for l in a+b):
        raise ValueError("Experiment owner mismatch")
    recipe=ExperimentRecipe(context,tuple(map(reference,a)),tuple(map(reference,b)))
    def reject(status,reason):
        return ExperimentResult(recipe,status,(reason,))
    if not MIN_LAPS<=len(a)==len(b)<=MAX_LAPS:
        return reject("insufficient","equal_3_to_8_consecutive_laps_required")
    if not isinstance(context.car_revision,str) or not context.car_revision.strip() or context.conditions_confirmed is not True:
        return reject("insufficient","driver_conditions_confirmation_required")
    if context.objective not in OBJECTIVES:
        return reject("insufficient","unknown_objective")
    if not _trial(a) or not _trial(b):
        return reject("incomparable","invalid_or_mixed_trial")
    x,y=a[0],b[0]
    if x.setup_id==y.setup_id:
        return reject("incomparable","same_configuration")
    same_record=x.recording_id==y.recording_id
    same_session=x.session_uid==y.session_uid and x.context==y.context
    if same_record and (not same_session or x.player_index!=y.player_index
                        or a[-1].end_sequence>=b[0].start_sequence):
        return reject("incomparable","overlap_or_wrong_trial_order")
    if not same_record and same_session and a[-1].lap>=b[0].lap:
        return reject("incomparable","overlapping_session_laps")
    if not same_record or not same_session:
        if context.cross_session_confirmed is not True:
            return reject("insufficient","cross_recording_confirmation_required")
        if not all(x.context[i] and x.context[i]==y.context[i] for i in (6,7)):
            return reject("incomparable","weekend_not_verified")
    if any(x.context[i]!=y.context[i] for i in (0,1,2,3,4,5,10,11,12)):
        return reject("incomparable","different_game_or_circuit_context")
    xc,yc=x.conditions,y.conditions
    changes=tuple((k,u,v) for k,u,v in zip(FIELDS,xc.setup_values,yc.setup_values) if u!=v)
    if not 1<=len(changes)<=2:
        return reject("incomparable","one_or_two_setup_changes_required")
    if (xc.team_id!=yc.team_id or xc.environment[2:]!=yc.environment[2:]
            or xc.track_length_m!=yc.track_length_m or xc.auxiliary_setup!=yc.auxiliary_setup):
        return reject("incomparable","different_car_assists_or_hidden_setup")
    for l,r in zip(a,b):
        lc,rc=l.conditions,r.conditions
        if l.weather!=r.weather or l.compound!=r.compound:
            return reject("incomparable","different_weather_or_compound")
        if any(max(lc.temperature_range[i+1],rc.temperature_range[i+1])-
               min(lc.temperature_range[i],rc.temperature_range[i])>2 for i in (0,2)):
            return reject("incomparable","temperature_mismatch")
        if abs(l.fuel_start_kg-r.fuel_start_kg)>1:
            return reject("incomparable","fuel_mismatch")
        if abs(l.tyre_age_start-r.tyre_age_start)>1 or any(
                abs(u-v)>2 for u,v in zip(lc.wear_start,rc.wear_start)):
            return reject("incomparable","tyre_age_or_wear_mismatch")
    delta,mid,am,bm,noise,pace=observed_pace(a,b)
    consistency=None if len(a)<5 else ("better" if am-bm>100 else "worse" if bm-am>100 else "inconclusive")
    aw,bw,wear=observed_wear(a,b)
    status="descriptive"
    if (pace=="observed_faster" and (wear in ("worse","mixed") or consistency=="worse")
            or pace=="observed_slower" and (wear in ("better","mixed") or consistency=="better")):
        status="tradeoff"
    objective_status={"pace":pace,"consistency":consistency,"tyre_life":wear,
                      "balanced":("tradeoff" if status=="tradeoff" else "inconclusive")}[context.objective]
    if objective_status is None:
        objective_status="insufficient_metric"
    return ExperimentResult(recipe,status,changes=changes,paired_delta_ms=delta,
        median_delta_ms=mid,noise_ms=noise,baseline_mad_ms=am,variant_mad_ms=bm,
        baseline_wear_pp=aw,variant_wear_pp=bw,baseline_fuel_kg=_fuel(a),variant_fuel_kg=_fuel(b),
        pace_status=pace,consistency_status=consistency,wear_status=wear,objective_status=objective_status,
        evidence_sources=tuple((reference(l),l.conditions.start_sources,l.conditions.end_sources) for l in a+b))


def recompute_owned(recipe, *, authorize, read_laps):
    """Re-evaluate explicit source ranges; no implicit latest/fastest selection.

    Caller must use the registered profile recording reader, not a raw file path.
    Authorization is checked before and after loading and before returning.
    """
    profile=recipe.context.profile_id
    refs=recipe.baseline+recipe.variant
    if not MIN_LAPS<=len(recipe.baseline)==len(recipe.variant)<=MAX_LAPS:
        raise ValueError("Invalid experiment selection")
    recordings=tuple(dict.fromkeys(r.recording_id for r in refs))
    def check():
        if not all(authorize(profile,r) for r in recordings):
            raise PermissionError("Experiment recording not authorized")
    check()
    selected=[]
    for rid in recordings:
        source=tuple(read_laps(profile,rid))
        if any(l.profile_id!=profile or l.recording_id!=rid for l in source):
            raise ValueError("Experiment reader owner mismatch")
        for ref in (r for r in refs if r.recording_id==rid):
            matches=[l for l in source if reference(l)==ref]
            if len(matches)!=1:
                raise ValueError("Experiment source range no longer unique")
            selected.append((ref,matches[0]))
        check()
    lookup=dict(selected)
    result=evaluate(recipe.context,tuple(lookup[r] for r in recipe.baseline),
                    tuple(lookup[r] for r in recipe.variant))
    check()
    return result

