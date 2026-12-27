"""Conservative preparation of one-step garage hypotheses; no writes or radio.

UDP cannot establish actual menu editability, slider limits, or revision.
A human confirmation binds to one live generation and expires rapidly.
Callers must revalidate immediately before displaying or dispatching advice.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math

from setup_ab_experiment import _measured, reference
from setup_diagnostics import observe_lap, traction_corroboration
from setup_corner_phases import matched_run
from collections import defaultdict
from setup_telemetry import configuration_id
from weekend_engineering import from_live_weekend, PRACTICE

TTL_SECONDS=15.
MAX_SNAPSHOT_AGE=.5


@dataclass(frozen=True)
class Candidate:
    profile_id: str
    recording_id: str
    source_refs: tuple
    setup_id: str
    weekend_key: tuple
    assists: tuple
    weather: int
    temperatures: tuple
    auxiliary_setup: tuple
    parameter: str
    direction: str
    rationale: str
    tradeoff: str
    evidence_codes: tuple[str,...] = ()
    region_m: tuple[int,int] = ()


@dataclass(frozen=True)
class GarageConfirmation:
    profile_id: str
    session_uid: str
    player_index: int
    generation: int
    setup_id: str
    parameter: str
    minimum: str
    maximum: str
    step: str
    car_revision: str
    menu_available: bool
    comparable_conditions: bool
    confirmed_at: float


@dataclass(frozen=True)
class Proposal:
    candidate: Candidate
    confirmation: GarageConfirmation
    before: float
    after: float
    expires_at: float


def candidate_from_stint(stint, diagnosis_index, parameter):
    """Only a repeated, measured diagnosis with a directional test."""
    if type(diagnosis_index) is not int or not 0<=diagnosis_index<len(stint.report.diagnoses):
        return None
    d=stint.report.diagnoses[diagnosis_index]
    match=[h for h in d.possible_tests if h.parameter==parameter and h.direction in ("increase","decrease")]
    if len(match)!=1:
        return None
    evidence={e.lap for e in d.evidence}
    if any(e.excluded_reasons for e in d.evidence):
        return None
    laps=tuple(l for l in stint.laps if l.lap in evidence)
    if len(laps)<3 or len(evidence)!=len(laps) or not all(_measured(l) for l in laps):
        return None
    # Recompute from the retained lap measurements rather than trusting a
    # display-level diagnosis or an isolated throttle lift.
    if parameter!="on_throttle_diff" or match[0].direction!="decrease":
        return None
    try:
        if not matched_run(laps):
            return None
    except (ValueError,TypeError):
        return None
    groups=defaultdict(list)
    for lap in laps:
        for event in observe_lap(lap):
            groups[(event.code,event.bin_index)].append(event)
    if any(e not in groups.get((e.code,e.bin_index),()) for e in d.evidence):
        return None
    corroboration=traction_corroboration(d.evidence,groups)
    if not corroboration or corroboration!=d.corroboration:
        return None
    first=laps[0]
    c=first.conditions
    ctx=first.context
    if not all(ctx[i] for i in (6,7,8)):
        return None
    if any((l.profile_id,l.recording_id,l.setup_id,l.context,l.weather,l.conditions.team_id,
            l.conditions.environment[2:],l.conditions.auxiliary_setup)!=
           (first.profile_id,first.recording_id,first.setup_id,ctx,first.weather,c.team_id,
            c.environment[2:],c.auxiliary_setup) for l in laps):
        return None
    key=(first.profile_id,c.team_id)+tuple(ctx[i] for i in (0,1,2,3,4,5,6,7,10))
    temps=(min(l.conditions.temperature_range[0] for l in laps),
           max(l.conditions.temperature_range[1] for l in laps),
           min(l.conditions.temperature_range[2] for l in laps),
           max(l.conditions.temperature_range[3] for l in laps))
    if temps[1]-temps[0]>2 or temps[3]-temps[2]>2:
        return None
    h=match[0]
    return Candidate(first.profile_id,first.recording_id,tuple(map(reference,laps)),
                     first.setup_id,key,c.environment[2:],first.weather,temps,c.auxiliary_setup,
                     parameter,h.direction,h.rationale,h.tradeoff,
                     tuple(sorted({e.code for e in d.evidence+corroboration})),
                     (50*d.first_bin,50*(max(d.last_bin,*(e.bin_index for e in corroboration))+1)))


def _fresh(snapshot,name,elapsed,limit=1.):
    ages=getattr(snapshot,"data_ages",None)
    data=getattr(snapshot,"data",None)
    if not isinstance(ages,dict) or not isinstance(data,dict):
        return None
    age=ages.get(name)
    if type(age) not in (float,int) or not math.isfinite(age) or age<0 or age+elapsed>limit:
        return None
    return data.get(name)


def _current(candidate,snapshot,profile_id,received_at,now,simulation):
    if (simulation or candidate.profile_id!=profile_id or
            type(received_at) not in (float,int) or type(now) not in (float,int)
            or not math.isfinite(now) or not math.isfinite(received_at)
            or not 0<=now-received_at<=MAX_SNAPSHOT_AGE):
        return None
    elapsed=now-received_at
    view=from_live_weekend(snapshot,profile_id=profile_id)
    if view is None or view.setup is None or view.key!=candidate.weekend_key:
        return None
    ctx=view.context
    if (ctx.get("session_type") not in PRACTICE or ctx.get("network_game")!=0
            or ctx.get("parc_ferme_rules") not in (0,1)
            or ctx.get("weather")!=candidate.weather
            or (ctx.get("steering_assist"),ctx.get("braking_assist"))!=candidate.assists
            or _fresh(snapshot,"weekend",elapsed) is None
            or _fresh(snapshot,"setup",elapsed) is None
            or _fresh(snapshot,"setup_metadata",elapsed) is None
            or _fresh(snapshot,"player_team",elapsed,15.) is None
            or _fresh(snapshot,"speed",elapsed,.5)!=0
            or _fresh(snapshot,"driver_status",elapsed,.5)!=0):
        return None
    if (view.setup_metadata.get("engine_braking_percent"),view.setup_metadata.get("ballast"))!=candidate.auxiliary_setup:
        return None
    for key,lo,hi in (("track",*candidate.temperatures[:2]),("air",*candidate.temperatures[2:])):
        t=_fresh(snapshot,key,elapsed)
        if type(t) not in (int,float) or not math.isfinite(t) or max(hi,t)-min(lo,t)>2:
            return None
    try:
        if configuration_id(view.setup)!=candidate.setup_id:
            return None
    except (ValueError,TypeError):
        return None
    return view


def _step(value,confirmation,direction):
    """Decimal menu grid; tolerate only wire float roundoff, not arbitrary rounding."""
    try:
        raw=(confirmation.minimum,confirmation.maximum,confirmation.step)
        if any(not isinstance(v,str) or len(v)>16 for v in raw):
            return None
        lo,hi,step=(Decimal(v) for v in raw)
        x=Decimal(str(value))
        if (not all(v.is_finite() for v in (lo,hi,step,x)) or not -1000<=lo<hi<=1000
                or not Decimal(".0001")<=step<=hi-lo):
            return None
        ticks=(x-lo)/step
        rounded=ticks.to_integral_value(rounding=ROUND_HALF_UP)
        canonical=lo+rounded*step
        if abs(canonical-x)>Decimal(".00002") or not lo<=canonical<=hi:
            return None
        target=canonical+(step if direction=="increase" else -step)
        if not lo<=target<=hi:
            return None
        return float(canonical),float(target)
    except (InvalidOperation,TypeError,ValueError,OverflowError):
        return None


def directional_evidence(candidate):
    """A prepared radio trial must carry the two measured signal codes."""
    return (isinstance(candidate,Candidate) and candidate.parameter=="on_throttle_diff"
            and candidate.direction=="decrease" and isinstance(candidate.evidence_codes,tuple)
            and "exit_throttle_lift" in candidate.evidence_codes
            and any(code in ("rear_rotation_excess_rl","rear_rotation_excess_rr")
                    for code in candidate.evidence_codes)
            and isinstance(candidate.region_m,tuple) and len(candidate.region_m)==2
            and all(type(v) is int for v in candidate.region_m)
            and 0<=candidate.region_m[0]<candidate.region_m[1]<=30000
            and isinstance(candidate.source_refs,tuple)
            and len(candidate.source_refs)>=3)


def prepare(candidate,confirmation,snapshot,*,profile_id,received_at,now,simulation,source_verified):
    """Return only a provisional target; caller must not infer menu permission."""
    if not directional_evidence(candidate) or not isinstance(confirmation,GarageConfirmation):
        return None
    if (confirmation.menu_available is not True or confirmation.comparable_conditions is not True
            or not isinstance(confirmation.car_revision,str) or not 1<=len(confirmation.car_revision.strip())<=80
            or type(now) not in (float,int) or type(confirmation.confirmed_at) not in (float,int)
            or not math.isfinite(now) or not math.isfinite(confirmation.confirmed_at)
            or not 0<=now-confirmation.confirmed_at<TTL_SECONDS
            or candidate.parameter!=confirmation.parameter or candidate.direction not in ("increase","decrease")):
        return None
    view=_current(candidate,snapshot,profile_id,received_at,now,simulation)
    if view is None or (confirmation.profile_id,confirmation.session_uid,confirmation.player_index,
                        confirmation.generation,confirmation.setup_id)!=(
                        profile_id,view.session_uid,view.player_index,view.generation,candidate.setup_id):
        return None
    try:
        if source_verified(candidate) is not True:
            return None
    except Exception:
        return None
    pair=_step(view.setup.get(candidate.parameter),confirmation,candidate.direction)
    if pair is None or not all(0<=v<=100 and v==int(v) for v in pair):
        # UDP on-throttle differential is an integer percent.
        return None
    return Proposal(candidate,confirmation,*pair,confirmation.confirmed_at+TTL_SECONDS)


def still_valid(proposal,snapshot,**kwargs):
    """No queue/dispatch yet. D3 must call before delivery, not just generation."""
    if not isinstance(proposal,Proposal):
        return False
    return prepare(proposal.candidate,proposal.confirmation,snapshot,**kwargs)==proposal


def trial_radio_payload(proposal):
    """Short Russian test call; retain measured signal and raw-range references."""
    if (not isinstance(proposal,Proposal) or not directional_evidence(proposal.candidate)
            or not _finite_percent(proposal.before) or not _finite_percent(proposal.after)
            or not proposal.after<proposal.before):
        return None
    from engineer_conversation import radio_count
    c=proposal.candidate
    number=radio_count(proposal.after,("процент","процента","процентов"))
    text=("На разгоне повторяются раскрутка заднего колеса и сброс газа. "
          f"На следующий выезд попробуй: дифференциал под газом — {number}. "
          "Проверим тягу и стабильность.")
    evidence=("setup_hypothesis",c.parameter,"driver_confirmed_menu",
              "recording:"+c.recording_id,f"region:{c.region_m[0]}-{c.region_m[1]}m")+c.evidence_codes+tuple(
                 f"lap:{r.lap}@{r.start_sequence}-{r.end_sequence}" for r in c.source_refs)
    return text,evidence


def _finite_percent(value):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=100 and value==int(value)
