"""Conservative preparation of one-step garage hypotheses; no writes or radio.

UDP cannot establish actual menu editability, slider limits, or revision.
A human confirmation binds to one live generation and expires rapidly.
Callers must revalidate immediately before displaying or dispatching advice.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math

from setup_ab_experiment import _measured, reference
from setup_diagnostics import observe_lap, traction_corroboration, diagnose_run
from setup_telemetry import FIELDS
from setup_knowledge import CONTROLS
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
    # Recompute the retained measurements rather than trusting a display
    # report, language-model response, or arbitrary parameter/direction.
    if d.engineering_trial is None and (parameter!="on_throttle_diff" or match[0].direction!="decrease"):
        return None
    try:
        if not matched_run(laps):
            return None
    except (ValueError,TypeError):
        return None
    if d.engineering_trial is not None:
        verified=next((r for r in diagnose_run(laps).diagnoses if r==d),None)
        if verified is None:
            return None
        corroboration=()
        region=d.engineering_trial.region_m
        codes=("engineering-v1",d.engineering_trial.code)
    else:
        groups=defaultdict(list)
        for lap in laps:
            for event in observe_lap(lap):
                groups[(event.code,event.bin_index)].append(event)
        if any(e not in groups.get((e.code,e.bin_index),()) for e in d.evidence):
            return None
        corroboration=traction_corroboration(d.evidence,groups)
        if not corroboration or corroboration!=d.corroboration:
            return None
        codes=tuple(sorted({e.code for e in d.evidence+corroboration}))
        region=(50*d.first_bin,50*(max(d.last_bin,*(e.bin_index for e in corroboration))+1))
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
                     codes,region)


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
    """Proof codes encode a qualified rule; caller still independently
    verifies source evidence immediately before preparing/repeating a trial."""
    if (not isinstance(candidate,Candidate) or candidate.parameter not in FIELDS
            or candidate.direction not in ("increase","decrease")
            or not isinstance(candidate.evidence_codes,tuple)
            or not isinstance(candidate.region_m,tuple) or len(candidate.region_m)!=2
            or not all(type(v) is int for v in candidate.region_m)
            or not 0<=candidate.region_m[0]<candidate.region_m[1]<=30000
            or not isinstance(candidate.source_refs,tuple) or len(candidate.source_refs)<3):
        return False
    if candidate.parameter=="on_throttle_diff" and candidate.direction=="decrease" and "exit_throttle_lift" in candidate.evidence_codes:
        return any(code in ("rear_rotation_excess_rl","rear_rotation_excess_rr") for code in candidate.evidence_codes)
    from setup_diagnostics import RULES
    expected={
        "front_wing":{"increase":"steering_response_and_yaw"},
        "rear_wing":{"increase":"correction_and_chassis_yaw"},
        "off_throttle_diff":{"increase":"coast_correction_and_yaw","decrease":"coast_response_and_yaw"},
        "front_anti_roll_bar":{"decrease":"steering_response_and_yaw"},
        "rear_anti_roll_bar":{"decrease":"correction_and_chassis_yaw"},
        "front_suspension":{"decrease":"travel_acceleration_and_load"},
        "rear_suspension":{"decrease":"travel_acceleration_and_load"},
        "front_ride_height":{"increase":"edge_height_travel_and_load"},
        "rear_ride_height":{"increase":"edge_height_travel_and_load"},
        "brake_pressure":{"decrease":"both_axles_brake_rotation"},
        "front_brake_bias":{"decrease":"front_axle_brake_rotation","increase":"rear_axle_brake_rotation"},
    }
    code=expected.get(candidate.parameter,{}).get(candidate.direction)
    return (candidate.direction in RULES[candidate.parameter].direct and code is not None
            and set(candidate.evidence_codes)=={"engineering-v1",code})


def wire_value(parameter,v):
    """Broad wire sanity, never garage bounds. A verified grid is separate."""
    if type(v) not in (int,float) or not math.isfinite(v):
        return False
    if parameter in ("on_throttle_diff","off_throttle_diff","brake_pressure","front_brake_bias"):
        return 0<=v<=100 and v==int(v)
    if parameter.endswith(("_camber","_toe")):
        return -20<=v<=20
    if parameter.endswith("_pressure"):
        return 0<v<=100
    return parameter in FIELDS and 0<=v<=255 and v==int(v)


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
    if pair is None or not all(wire_value(candidate.parameter,v) for v in pair):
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
            or not all(wire_value(proposal.candidate.parameter,v) for v in (proposal.before,proposal.after))
            or ((proposal.after>proposal.before) != (proposal.candidate.direction=="increase"))
            or proposal.after==proposal.before):
        return None
    from engineer_conversation import radio_count
    c=proposal.candidate
    if c.parameter in ("on_throttle_diff","off_throttle_diff","front_brake_bias","brake_pressure"):
        number=radio_count(proposal.after,("процент","процента","процентов"))
    else:
        number=f"{proposal.after:g}"+(" градуса" if c.parameter.endswith(("_camber","_toe")) else
                                      " PSI" if c.parameter.endswith("_pressure") else "")
    if c.parameter=="on_throttle_diff":
        text=("На разгоне повторяются раскрутка заднего колеса и сброс газа. "
              f"На следующий выезд попробуй: дифференциал под газом — {number}. "
              "Проверим тягу и стабильность.")
    else:
        text=(f"Участок {c.region_m[0]}–{c.region_m[1]} метров. {c.rationale} "
              f"В гараже попробуй: {CONTROLS[c.parameter].title.lower()} — {number}. "
              "Сравним измерения и темп следующей серии.")
    evidence=("setup_hypothesis",c.parameter,"driver_confirmed_menu",
              "recording:"+c.recording_id,f"region:{c.region_m[0]}-{c.region_m[1]}m")+c.evidence_codes+tuple(
                 f"lap:{r.lap}@{r.start_sequence}-{r.end_sequence}" for r in c.source_refs)
    return text,evidence


def _finite_percent(value):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=100 and value==int(value)


# Versioned, evidence-backed menu data. This branch deliberately ships no
# unverified range, editability, sign convention or car revision. One garage
# qualification populates these entries; no per-lap driver confirmation.
MENU_CATALOG_SCHEMA=1
MENU_CONTEXT=("packet_format","game_build","formula","game_mode","rule_set",
              "equal_car","session_type","parc_ferme_rules","network_game")


@dataclass(frozen=True)
class MenuCapability:
    context: tuple
    team_id: int
    car_revision: str
    parameter: str
    minimum: str
    maximum: str
    step: str
    source_kind: str
    source_ref: str
    verified_date: str
    # Exact observed mapping between menu and UDP; never infer toe sign.
    wire_mapping_verified: bool
    garage_editable: bool
    schema: int=MENU_CATALOG_SCHEMA


VERIFIED_MENU_CATALOG=()


def capability_for(view,parameter,car_revision,*,catalog=VERIFIED_MENU_CATALOG):
    if (view is None or view.key is None or parameter not in FIELDS
            or not isinstance(car_revision,str) or not car_revision.strip()):
        return None
    context=tuple(view.context.get(k) for k in MENU_CONTEXT)
    if any(v is None for v in context) or context[-2:]!=(0,0) or context[6] not in PRACTICE:
        return None
    matches=[e for e in catalog if isinstance(e,MenuCapability) and e.schema==MENU_CATALOG_SCHEMA
            and e.context==context and e.team_id==view.key[1] and e.parameter==parameter
            and e.car_revision==car_revision and e.wire_mapping_verified is True and e.garage_editable is True
            and e.source_kind in ("official_documentation","owner_garage_qa")
            and isinstance(e.source_ref,str) and bool(e.source_ref.strip())
            and isinstance(e.verified_date,str) and len(e.verified_date)==10]
    return matches[0] if len(matches)==1 else None


def prepare_catalog(candidate,snapshot,*,car_revision,profile_id,received_at,now,simulation,
                    source_verified,catalog=VERIFIED_MENU_CATALOG):
    """Same fail-closed current-state/proposal gate with an exact qualified
    context instead of independent manual confirmations. The observed game
    state must still be a fresh stopped garage and restricted modes are off.
    """
    if not directional_evidence(candidate):
        return None
    view=_current(candidate,snapshot,profile_id,received_at,now,simulation)
    entry=capability_for(view,candidate.parameter,car_revision,catalog=catalog)
    if entry is None:
        return None
    confirmation=GarageConfirmation(profile_id,view.session_uid,view.player_index,
        view.generation,candidate.setup_id,candidate.parameter,entry.minimum,
        entry.maximum,entry.step,entry.car_revision,True,True,now)
    return prepare(candidate,confirmation,snapshot,profile_id=profile_id,received_at=received_at,
                   now=now,simulation=simulation,source_verified=source_verified)
