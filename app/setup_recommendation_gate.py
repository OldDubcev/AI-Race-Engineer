"""Conservative preparation of garage hypotheses; no game writes.

UDP cannot establish actual menu editability, slider limits, or revision.
A human confirmation binds to one live generation and expires rapidly.
Callers must revalidate immediately before displaying or dispatching advice.
"""
from dataclasses import dataclass
from decimal import Decimal, DecimalException, ROUND_HALF_UP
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
    # LIVE candidates are confined to the exact timeline/owner. Archive
    # candidates still require the verified cross-session weekend key.
    live_owner: tuple = ()
    session_link: int | None = None
    target: float | None = None  # only an independently measured A/B value
    comparison: tuple = ()  # compact measured previous A/B, no extrapolation
    repeatable_fuel_kg: float | None = None
    trial_lap_seconds: float | None = None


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
    source: str = "driver_confirmed_menu"


def candidate_from_stint(stint, diagnosis_index, parameter):
    """Only a repeated, measured diagnosis with a directional test."""
    if type(diagnosis_index) is not int or not 0<=diagnosis_index<len(stint.report.diagnoses):
        return None
    d=stint.report.diagnoses[diagnosis_index]
    return candidate_from_diagnosis(stint.laps,d,parameter)


def _candidate(laps,parameter,direction,rationale,tradeoff,codes,region,*,owner=(),target=None,refs=None,comparison=()):
    first=laps[0]
    c=first.conditions
    ctx=first.context
    if not owner and not all(ctx[i] for i in (6,7,8)):
        return None
    if owner and (len(owner)!=4 or (first.profile_id,first.session_uid,first.player_index)!=owner[:3]):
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
    from weekend_intelligence import comparable_trial_fuel
    budget=comparable_trial_fuel(laps) if owner else None
    repeatable=bool(budget and budget.fuel_laps is not None and budget.fuel_laps>=3)
    result=Candidate(first.profile_id,first.recording_id,tuple(map(reference,laps)) if refs is None else refs,
                     first.setup_id,key,c.environment[2:],first.weather,temps,c.auxiliary_setup,
                     parameter,direction,rationale,tradeoff,codes,region,owner,ctx[8],target,comparison,
                     first.fuel_start_kg if repeatable else None,budget.lap_seconds if repeatable else None)
    return result if directional_evidence(result) else None


def candidate_from_diagnosis(laps, d, parameter, *, owner=()):
    """Recompute retained RAW/Replay evidence independent of the radio/AI.
    Same-session LIVE does not need cross-session identifiers or car revision.
    """
    match=[h for h in d.possible_tests if h.parameter==parameter and h.direction in ("increase","decrease")]
    if len(match)!=1:
        return None
    evidence={e.lap for e in d.evidence}
    if any(e.excluded_reasons for e in d.evidence) and not owner:
        return None
    laps=tuple(l for l in laps if l.lap in evidence)
    source="LIVE_RAW" if owner else "REPLAY"
    if len(laps)<3 or len(evidence)!=len(laps) or not all(_measured(l,source=source,local_traffic=bool(owner)) for l in laps):
        return None
    if d.engineering_trial is None and (parameter!="on_throttle_diff" or match[0].direction!="decrease"):
        return None
    try:
        if not matched_run(laps,live_observation=bool(owner),local_traffic=bool(owner)):
            return None
    except (ValueError,TypeError):
        return None
    if d.engineering_trial is not None:
        from setup_diagnostics import engineering_trials
        # Recompute the exact detector, not ordering/slicing of display report.
        if d.engineering_trial not in engineering_trials(laps):
            return None
        region=d.engineering_trial.region_m
        codes=("engineering-v1",d.engineering_trial.code)
    else:
        groups=defaultdict(list)
        for lap in laps:
            for event in observe_lap(lap):
                if not owner or event.traffic_state=="clear":
                    groups[(event.code,event.bin_index)].append(event)
        if any(e not in groups.get((e.code,e.bin_index),()) for e in d.evidence):
            return None
        corroboration=traction_corroboration(d.evidence,groups)
        if not corroboration or corroboration!=d.corroboration:
            return None
        codes=tuple(sorted({e.code for e in d.evidence+corroboration}))
        region=(50*d.first_bin,50*(max(d.last_bin,*(e.bin_index for e in corroboration))+1))
    h=match[0]
    return _candidate(laps,parameter,h.direction,h.rationale,h.tradeoff,codes,region,owner=owner)


def session_context_key(view, team):
    """Known same-session facts; nullable cross-session links don't veto LIVE."""
    if view is None or type(team) is not int or not 0<=team<65535:
        return None
    names=("packet_format","game_build","formula","game_mode","rule_set","equal_car",
           "season_link","weekend_link","circuit_id")
    values=tuple(view.context.get(k) for k in names)
    if any(values[i] is None for i in (0,1,2,3,4,5,8)):
        return None
    return (view.profile_id,team)+values


def _fresh(snapshot,name,elapsed,limit=1.):
    ages=getattr(snapshot,"data_ages",None)
    data=getattr(snapshot,"data",None)
    if not isinstance(ages,dict) or not isinstance(data,dict):
        return None
    age=ages.get(name)
    if type(age) not in (float,int) or not math.isfinite(age) or age<0 or age+elapsed>limit:
        return None
    return data.get(name)


def _current(candidate,snapshot,profile_id,received_at,now,simulation,*,require_garage=True):
    if (simulation or candidate.profile_id!=profile_id or
            type(received_at) not in (float,int) or type(now) not in (float,int)
            or not math.isfinite(now) or not math.isfinite(received_at)
            or not 0<=now-received_at<=MAX_SNAPSHOT_AGE):
        return None
    elapsed=now-received_at
    view=from_live_weekend(snapshot,profile_id=profile_id)
    if view is None or view.setup is None:
        return None
    if candidate.live_owner:
        if ((profile_id,view.session_uid,view.player_index,view.generation)!=candidate.live_owner
                or view.context.get("session_link")!=candidate.session_link
                or session_context_key(view,_fresh(snapshot,"player_team",elapsed,15.))!=candidate.weekend_key):
            return None
    elif view.key!=candidate.weekend_key:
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
            or (require_garage and (_fresh(snapshot,"speed",elapsed,.5)!=0
                or _fresh(snapshot,"driver_status",elapsed,.5)!=0))):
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
    except (DecimalException,TypeError,ValueError,OverflowError):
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
    if candidate.target is not None:
        return (bool(candidate.live_owner) and wire_value(candidate.parameter,candidate.target)
                and candidate.evidence_codes==("engineering-v1","calibrated-ab")
                and len(candidate.source_refs)>=6)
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


def _target_pair(value,confirmation,candidate):
    if candidate.target is None:
        return _step(value,confirmation,candidate.direction)
    # Reuse an actually tested value, never extrapolate to an untested number.
    # Validate both exact grid points (including the UDP rounding tolerance).
    def canonical(v):
        for direction in ("increase","decrease"):
            pair=_step(v,confirmation,direction)
            if pair is not None:
                return pair[0]
        return None
    old,new=canonical(value),canonical(candidate.target)
    if old is None or new is None or old==new or (new>old)!=(candidate.direction=="increase"):
        return None
    return old,new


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
    pair=_target_pair(view.setup.get(candidate.parameter),confirmation,candidate)
    if pair is None or not all(wire_value(candidate.parameter,v) for v in pair):
        return None
    return Proposal(candidate,confirmation,*pair,confirmation.confirmed_at+TTL_SECONDS)


def still_valid(proposal,snapshot,**kwargs):
    """No queue/dispatch yet. D3 must call before delivery, not just generation."""
    if not isinstance(proposal,Proposal):
        return False
    if proposal.source=="reference_trial_grid":
        checked=prepare_reference(proposal.candidate,snapshot,**kwargs)
        return (checked is not None and kwargs["now"]<proposal.expires_at
                and (checked.before,checked.after)==(proposal.before,proposal.after))
    checked=prepare(proposal.candidate,proposal.confirmation,snapshot,**kwargs)
    if checked is None:
        return False
    if proposal.source=="qualified_menu_catalog":
        from dataclasses import replace
        checked=replace(checked,source=proposal.source)
    return checked==proposal


def legacy_trial_ready(candidate,context=None,*,garage=False):
    """The older directional route needs the same repeatable resources as
    an owned PracticeCycle. Archive-only preparation remains independent."""
    if not directional_evidence(candidate) or not candidate.live_owner:
        return False
    fuel,seconds=candidate.repeatable_fuel_kg,candidate.trial_lap_seconds
    if (type(fuel) not in (int,float) or not math.isfinite(fuel) or fuel<=0
            or type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds<=0):
        return False
    left=(context or {}).get("time_left_s")
    return not (type(left) in (int,float) and left>0 and left<(4 if garage else 5)*seconds+30)


def trial_radio_payload(proposal,*,location=None,preparation=False):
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
    before=f"{proposal.before:g}"
    where=location.text if location is not None and location.region==c.region_m else "Точное место не подтверждено."
    if c.parameter in ("on_throttle_diff","off_throttle_diff","front_brake_bias","brake_pressure"):
        before=radio_count(proposal.before,("процент","процента","процентов"))
    if c.target is not None:
        text=(f"{where} {c.rationale} "
              f"Если настройка доступна в гараже, попробуй проверенное значение: {CONTROLS[c.parameter].title.lower()} — было {before}, попробуй {number}. "
              "Затем три сопоставимых зачётных круга.")
    elif c.parameter=="on_throttle_diff":
        text=(f"{where} На разгоне повторяются раскрутка заднего колеса и сброс газа. "
              f"Если настройка доступна в гараже, на следующий выезд попробуй: дифференциал под газом — было {before}, попробуй {number}. "
              "Три зачётных круга; сравним тягу и стабильность.")
    else:
        text=(f"{where} {c.rationale} "
              f"Если настройка доступна в гараже, попробуй: {CONTROLS[c.parameter].title.lower()} — было {before}, попробуй {number}. "
              "Три зачётных круга; сравним измерения и темп.")
    if len(text)>400:
        text=(f"{where} Если настройка доступна в гараже, проверь: {CONTROLS[c.parameter].title.lower()} — было {before}, попробуй {number}. "
              "Три сопоставимых круга; сравним основной показатель и темп.")
    if preparation:
        if not legacy_trial_ready(c):
            return None
        text=(f"{text} Только один параметр. Тот же состав и близкий возраст шин. "
              f"На первом зачётном круге около {c.repeatable_fuel_kg:.1f} кг; учти топливо на выезд.")
        if len(text)>400:
            text=(f"{where} Если настройка доступна, {CONTROLS[c.parameter].title.lower()}: "
                  f"было {before}, попробуй {number}. Только один параметр. "
                  f"Тот же состав и близкий возраст шин. На первом зачётном круге около "
                  f"{c.repeatable_fuel_kg:.1f} кг; учти топливо на выезд. Три зачётных круга.")
        if len(text)>400:
            return None
    evidence=("setup_hypothesis",c.parameter,proposal.source,
              "recording:"+c.recording_id,f"region:{c.region_m[0]}-{c.region_m[1]}m")+c.evidence_codes+tuple(
                 f"lap:{r.lap}@{r.start_sequence}-{r.end_sequence}" for r in c.source_refs)
    return text,evidence


def _finite_percent(value):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=100 and value==int(value)


# Verified menu catalog is distinct from a conditional community reference.
# Optional garage qualification populates attested entries; neither UDP nor
# the community reference proves editability or car revision.
MENU_CATALOG_SCHEMA=1
MENU_CONTEXT=("packet_format","game_build","formula","game_mode","rule_set",
              "equal_car","session_type","parc_ferme_rules","network_game")


# Conservative intersection of community references for the observed 2026
# edition. NOT actual editability, car revision or an official menu catalogue.
# A reference trial is always conditional on the pilot seeing the value.
REFERENCE_BUILD=(25,1,27)
REFERENCE_TRIAL_GRIDS=dict(zip(FIELDS,(
    ("1","50","1"),("0","50","1"),("10","100","5"),("10","100","5"),
    ("-3.5","-2.5","0.1"),("-2","-1","0.1"),("0","0.20","0.01"),("0.10","0.25","0.01"),
    ("1","41","1"),("1","41","1"),("1","21","1"),("1","21","1"),
    ("15","35","1"),("40","60","1"),("80","100","1"),("50","70","1"),
    ("20.5","26.5","0.1"),("20.5","26.5","0.1"),("22.5","29.5","0.1"),("22.5","29.5","0.1"),
)))


def reference_grid(view,parameter):
    if (view is None or view.setup is None or view.context.get("packet_format")!=2026
            or view.context.get("game_build")!=REFERENCE_BUILD or view.context.get("formula")!=13):
        return None
    grid=REFERENCE_TRIAL_GRIDS.get(parameter)
    return grid if grid and _valid_grid(grid,parameter,view.setup.get(parameter)) else None


def reference_target_possible(candidate,view):
    """Preflight only: do not call the pilot in for an impossible step.
    The actual fresh garage gate still owns permission and source checks.
    """
    from types import SimpleNamespace
    grid=reference_grid(view,candidate.parameter)
    return bool(grid and _target_pair(view.setup.get(candidate.parameter),
        SimpleNamespace(minimum=grid[0],maximum=grid[1],step=grid[2]),candidate))


def prepare_reference(candidate,snapshot,*,profile_id,received_at,now,simulation,source_verified):
    """One conditional click in the supported build, never fake attestation."""
    if not directional_evidence(candidate) or not candidate.live_owner:
        return None
    view=_current(candidate,snapshot,profile_id,received_at,now,simulation)
    grid=reference_grid(view,candidate.parameter)
    if grid is None:
        return None
    value=view.setup.get(candidate.parameter)
    try:
        if source_verified(candidate) is not True:
            return None
    except Exception:
        return None
    # Grid object carries no statement of physical editability or car revision.
    confirmation=GarageConfirmation(profile_id,view.session_uid,view.player_index,
        view.generation,candidate.setup_id,candidate.parameter,*grid,"",False,True,now)
    pair=_target_pair(value,confirmation,candidate)
    if pair is None or not all(wire_value(candidate.parameter,v) for v in pair):
        return None
    return Proposal(candidate,confirmation,*pair,now+TTL_SECONDS,"reference_trial_grid")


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


def capability_for(view,parameter,car_revision,*,catalog=VERIFIED_MENU_CATALOG,scope=None):
    if (view is None or (view.key is None and scope is None) or parameter not in FIELDS
            or not isinstance(car_revision,str) or not car_revision.strip()):
        return None
    context=tuple(view.context.get(k) for k in MENU_CONTEXT)
    if (any(v is None for v in context) or context[-1]!=0 or context[6] not in PRACTICE
            or context[-2] not in (0,1) or (context[-2]==1 and scope is None)):
        return None
    team=scope.anchor[1][1] if scope is not None else view.key[1]
    matches=[e for e in catalog if isinstance(e,MenuCapability) and e.schema==MENU_CATALOG_SCHEMA
            and e.context==context and e.team_id==team and e.parameter==parameter
            and e.car_revision==car_revision and e.wire_mapping_verified is True and e.garage_editable is True
            and e.source_kind in ("official_documentation","owner_garage_qa")
            and isinstance(e.source_ref,str) and bool(e.source_ref.strip())
            and isinstance(e.verified_date,str) and len(e.verified_date)==10]
    return matches[0] if len(matches)==1 else None


def prepare_catalog(candidate,snapshot,*,car_revision,profile_id,received_at,now,simulation,
                    source_verified,catalog=VERIFIED_MENU_CATALOG,scope=None):
    """Same fail-closed current-state/proposal gate with an exact qualified
    context instead of independent manual confirmations. The observed game
    state must still be a fresh stopped garage and restricted modes are off.
    """
    if not directional_evidence(candidate):
        return None
    view=_current(candidate,snapshot,profile_id,received_at,now,simulation)
    if scope is not None:
        if not isinstance(scope,MenuScope) or scope.revision!=car_revision:
            return None
        anchor=menu_anchor(snapshot,profile_id=profile_id,received_at=received_at,now=now,simulation=simulation)
        if anchor is None or anchor[:-1]!=scope.anchor:
            return None
        catalog=scope.catalog
    entry=capability_for(view,candidate.parameter,car_revision,catalog=catalog,scope=scope)
    if entry is None:
        return None
    confirmation=GarageConfirmation(profile_id,view.session_uid,view.player_index,
        view.generation,candidate.setup_id,candidate.parameter,entry.minimum,
        entry.maximum,entry.step,entry.car_revision,True,True,now)
    proposal=prepare(candidate,confirmation,snapshot,profile_id=profile_id,received_at=received_at,
                   now=now,simulation=simulation,source_verified=source_verified)
    if proposal is None:
        return None
    from dataclasses import replace
    return replace(proposal,source="qualified_menu_catalog")


@dataclass(frozen=True)
class Calibration:
    """Compact, same-session outcome of a real one-control experiment.
    Not a universal direction, a physics coefficient or a cross-session model.
    """
    owner: tuple
    key: tuple
    parameter: str
    region: tuple
    worse_id: str
    preferred_id: str
    worse_value: float
    preferred_value: float
    worse_rows: tuple
    worse_conditions: tuple
    source_refs: tuple
    source_end: int
    comparison: tuple = ()


def _calibration_key(lap):
    c=lap.conditions
    return (lap.profile_id,lap.recording_id,lap.session_uid,lap.player_index,lap.context,
            lap.weather,lap.compound,c.team_id,c.track_length_m,c.environment[2:],c.auxiliary_setup)


def _condition_row(lap):
    return (lap.fuel_start_kg,lap.tyre_age_start,lap.conditions.wear_start,lap.conditions.temperature_range)


def _comparable_condition(a,b):
    return (abs(a[0]-b[0])<=6 and abs(a[1]-b[1])<=6
            and all(abs(x-y)<=5 for x,y in zip(a[2],b[2]))
            and all(max(a[3][i+1],b[3][i+1])-min(a[3][i],b[3][i])<=3 for i in (0,2)))


def calibration_from_result(owner,baseline,variant,result):
    """Recompute qualification from owned retained raw evidence, not a
    displayed result, synthetic coefficients or an arbitrary LLM direction.
    """
    from live_setup_evaluation import evaluate_live, _within_trial, _same_owner
    from setup_ab_experiment import observed_wear
    a,b=tuple(baseline),tuple(variant)
    if (not _within_trial(a) or not _within_trial(b) or not _same_owner(a,b)
            or (a[0].profile_id,a[0].session_uid,a[0].player_index)!=owner[:3]
            or result is None or result.status!="observed" or len(result.changes)!=1):
        return None
    parameter,old,new=result.changes[0]
    m=result.parameter_effect
    if m is None or m.parameter!=parameter or m.status not in ("better","worse"):
        return None
    # Recompute the exact region from the retained sequence ranges. An
    # observed same-session setup change never proves an optimum.
    checked=evaluate_live(a,b,setup_id=b[0].setup_id,change_sequence=result.change_sequence,
                          region=m.region_m)
    if checked!=result:
        checked=evaluate_live(a,b,setup_id=b[0].setup_id,change_sequence=result.change_sequence)
        if checked!=result:
            return None
    _,_,wear=observed_wear(a,b)
    # Missing wheel wear, contradictory global pace/wear, or an explicitly
    # favourable guard accompanying a primary loss are not a direction.
    if wear is None:
        return None
    if m.status=="better":
        if wear in ("worse","mixed") or result.pace_status=="observed_slower":
            return None
        worse,preferred,rows,x,y=a,b,m.baseline_inputs,old,new
        primary=(m.baseline,m.variant);guard=(m.guard_baseline,m.guard_variant)
    else:
        if m.followup_direction is None or wear in ("better","mixed") or result.pace_status=="observed_faster":
            return None
        worse,preferred,rows,x,y=b,a,m.variant_inputs,new,old
        primary=(m.variant,m.baseline);guard=(m.guard_variant,m.guard_baseline)
    if not all(wire_value(parameter,v) for v in (x,y)) or x==y:
        return None
    return Calibration(owner,_calibration_key(worse[0]),parameter,m.region_m,worse[0].setup_id,
        preferred[0].setup_id,x,y,rows,tuple(map(_condition_row,worse)),
        tuple(map(reference,a+b)),b[-1].end_sequence,
        (("metric",m.metric),("primary_worse",primary[0]),("primary_preferred",primary[1]),
         ("guard",m.guard_metric),("guard_worse",guard[0]),("guard_preferred",guard[1]),
         ("paired_laps",3),("pace_status",result.pace_status),("wear_status",result.wear_status)))


def calibrated_candidate(calibration,laps,owner):
    """Re-use the *tested* better value only if the worse configuration and
    response recur in a fresh comparable window. No extrapolation."""
    from setup_ab_experiment import _trial
    from setup_diagnostics import region_observation,comparable_inputs,RULES
    from live_setup_evaluation import metric_label
    from statistics import median
    c=calibration
    laps=tuple(laps)
    if (not isinstance(c,Calibration) or owner!=c.owner or len(laps)!=3
            or not _trial(laps,source="LIVE_RAW",local_traffic=True)
            or any(l.setup_id!=c.worse_id or _calibration_key(l)!=c.key for l in laps)
            or not all(_comparable_condition(x,_condition_row(y)) for x,y in zip(c.worse_conditions,laps))):
        return None
    # The same observed slower/poorer series may justify immediate reversal.
    # Subsequent windows must have been completed after the prior experiment;
    # a mixed/overlapping partial history cannot authorize another test.
    nowrefs=tuple(map(reference,laps))
    original=all(r in c.source_refs for r in nowrefs)
    if not original and laps[0].start_sequence<c.source_end:
        return None
    index=c.region[0]//50
    rows=tuple(region_observation(l,c.parameter,index) for l in laps)
    if any(r is None for r in rows) or not all(comparable_inputs(a,b) for a,b in zip(c.worse_rows,rows)):
        return None
    pri=tuple(r.primary for r in c.worse_rows)
    guards=tuple(r.guard for r in c.worse_rows)
    p,g=median(pri),median(guards)
    # Require recurrence of the measured operating point and comparable
    # response; do not apply old direction if the response already changed.
    if (any(abs(r.primary-p)>max(abs(p)*.20,max(pri)-min(pri),1e-6) for r in rows)
            or any(abs(r.guard-g)>max(abs(g)*.20,max(guards)-min(guards),1e-6) for r in rows)):
        return None
    if laps[0].conditions.setup_values[FIELDS.index(c.parameter)]!=c.worse_value:
        return None
    values=dict(zip(FIELDS,laps[0].conditions.setup_values))
    values[c.parameter]=c.preferred_value
    if configuration_id(values)!=c.preferred_id:
        return None
    refs=tuple(dict.fromkeys((*c.source_refs,*nowrefs)))
    direction="increase" if c.preferred_value>c.worse_value else "decrease"
    candidate=_candidate(laps,c.parameter,direction,
        f"В прошлом однофакторном сравнении {metric_label(RULES[c.parameter].metric)} — улучшение без выявленного ухудшения контрольного показателя.",
        CONTROLS[c.parameter].tradeoff,("engineering-v1","calibrated-ab"),c.region,
        owner=owner,target=c.preferred_value,refs=refs,comparison=c.comparison)
    return (candidate,rows) if candidate is not None else None


@dataclass(frozen=True)
class MenuScope:
    """Per-session owner attestation, never persisted as permission."""
    anchor: tuple
    revision: str
    catalog: tuple


def menu_anchor(snapshot,*,profile_id,received_at,now,simulation=False):
    if (simulation or type(received_at) not in (int,float) or type(now) not in (int,float)
            or not math.isfinite(now) or not math.isfinite(received_at)
            or not 0<=now-received_at<=MAX_SNAPSHOT_AGE):
        return None
    elapsed=now-received_at
    view=from_live_weekend(snapshot,profile_id=profile_id)
    if view is None or view.setup is None:
        return None
    ctx=view.context
    context=tuple(ctx.get(k) for k in MENU_CONTEXT)
    key=session_context_key(view,_fresh(snapshot,"player_team",elapsed,15.))
    if (key is None or any(v is None for v in context) or context[6] not in PRACTICE
            or context[-1]!=0 or context[-2] not in (0,1)
            or _fresh(snapshot,"weekend",elapsed) is None
            or _fresh(snapshot,"setup",elapsed) is None or _fresh(snapshot,"setup_metadata",elapsed) is None
            or _fresh(snapshot,"speed",elapsed,.5)!=0 or _fresh(snapshot,"driver_status",elapsed,.5)!=0):
        return None
    try:
        return ((profile_id,view.session_uid,view.player_index,view.generation),key,context,
                ctx.get("session_link"),configuration_id(view.setup))
    except (ValueError,TypeError):
        return None


def _valid_grid(row,parameter,current=None):
    if (not isinstance(row,(tuple,list)) or len(row)!=3
            or not all(isinstance(x,str) and 1<=len(x)<=16 for x in row)):
        return False
    try:
        lo,hi,step=map(Decimal,row)
        if (not all(x.is_finite() for x in (lo,hi,step))
                or not -1000<=lo<hi<=1000 or not Decimal(".0001")<=step<=hi-lo
                or (hi-lo)%step!=0
                or not all(wire_value(parameter,float(v)) for v in (lo,hi))):
            return False
        if parameter not in ("front_camber","rear_camber","front_toe","rear_toe",*FIELDS[16:]) and step!=int(step):
            return False
        if current is not None:
            x=Decimal(str(current))
            tick=((x-lo)/step).to_integral_value(rounding=ROUND_HALF_UP)
            value=lo+tick*step
            if not lo<=value<=hi or abs(value-x)>Decimal(".00002"):
                return False
        return True
    except (DecimalException,ValueError,OverflowError,TypeError):
        return False


def qualify_menu(snapshot,*,anchor,revision,rows,confirmed,profile_id,received_at,now,simulation=False):
    """One batch of attested actual grids. Identical fresh garage anchor is
    required on submission; partial menus are allowed, unknown rows omitted.
    Attestation is a driver's explicit action, no positive inference from UDP.
    """
    from datetime import date
    current=menu_anchor(snapshot,profile_id=profile_id,received_at=received_at,now=now,simulation=simulation)
    if (confirmed is not True or current is None or anchor!=current
            or not isinstance(revision,str) or not 1<=len(revision.strip())<=80
            or any(ord(ch)<32 for ch in revision)
            or not isinstance(rows,dict) or not 1<=len(rows)<=len(FIELDS)
            or not set(rows)<=set(FIELDS)):
        return None
    revision=revision.strip()
    values=snapshot.data["setup"]
    entries=[]
    for parameter,grid in rows.items():
        if not _valid_grid(grid,parameter,values.get(parameter)):
            return None
        lo,hi,step=grid
        entries.append(MenuCapability(current[2],current[1][1],revision,parameter,lo,hi,step,
            "owner_garage_qa","profile-owned garage attestation",date.today().isoformat(),True,True))
    return MenuScope(current[:-1],revision,tuple(entries))


def qualified_rows(store,profile_id,anchor,revision):
    """Read only previously entered grid values, not a grant of permission.
    The driver must affirm the present garage/revision before activation.
    """
    import json
    from pathlib import Path
    if anchor is None or not isinstance(revision,str):
        return {}
    try:
        path=Path(store.recording_dir(profile_id)).parent/"setup_menu_catalog_v1.json"
        if path.is_symlink() or not path.is_file() or path.stat().st_size>65536:
            return {}
        payload=json.loads(path.read_text("utf-8"))
        if payload.get("schema")!=MENU_CATALOG_SCHEMA or payload.get("profile")!=profile_id:
            return {}
        context=list(anchor[2])
        context[1]=list(context[1])
        result={}
        for record in payload.get("entries",[]):
            if (record["context"]!=context or record["team"]!=anchor[1][1]
                    or record["revision"]!=revision.strip()):
                continue
            for k,grid in record["rows"].items():
                if k in FIELDS and _valid_grid(grid,k):
                    result[k]=tuple(grid)
        return result
    except (OSError,RuntimeError,ValueError,TypeError,KeyError,AttributeError):
        return {}


def remember_menu(store,profile_id,scope):
    """Atomic profile-local catalogue of grid data only, not LIVE permissions.
    Never writes recordings, registry schema or an external public catalogue.
    """
    import json
    import os
    import tempfile
    from pathlib import Path
    if not isinstance(scope,MenuScope) or scope.anchor[0][0]!=profile_id:
        return False
    pending=None
    try:
        path=Path(store.recording_dir(profile_id,create=True)).parent/"setup_menu_catalog_v1.json"
        if path.is_symlink():
            return False
        entries=[]
        if path.exists():
            if path.stat().st_size>65536:
                return False
            payload=json.loads(path.read_text("utf-8"))
            if payload.get("schema")!=MENU_CATALOG_SCHEMA or payload.get("profile")!=profile_id:
                return False
            entries=payload.get("entries")
            if not isinstance(entries,list):
                return False
        ctx=list(scope.anchor[2]);ctx[1]=list(ctx[1])
        team=scope.anchor[1][1]
        prior={}
        preserved=[]
        for e in entries:
            if (e["context"],e["team"],e["revision"])==(ctx,team,scope.revision):
                prior.update({k:v for k,v in e["rows"].items() if k in FIELDS and _valid_grid(v,k)})
            else:
                preserved.append(e)
        prior.update({e.parameter:[e.minimum,e.maximum,e.step] for e in scope.catalog})
        preserved.append(dict(context=ctx,team=team,revision=scope.revision,rows=prior))
        data=json.dumps(dict(schema=MENU_CATALOG_SCHEMA,profile=profile_id,entries=preserved[-32:]),
                        ensure_ascii=False,separators=(",",":"))
        if len(data.encode("utf-8"))>65536:
            return False
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
            pending=f.name
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(pending,path)
        return True
    except (OSError,RuntimeError,ValueError,TypeError,KeyError,AttributeError):
        return False
    finally:
        if pending is not None and os.path.exists(pending):
            try: os.unlink(pending)
            except OSError: pass


@dataclass(frozen=True)
class PracticeProbe:
    """One deliberate adjacent *test*, not a directional recommendation."""
    candidate: Candidate
    before: float
    after: float


def build_practice_probes(laps,questions,owner,context,*,allow_directional=False):
    """Independently recompute measured questions once; derive adjacent
    reversible candidates for each requested question. A sensitivity
    direction is NOT a prediction. A directional question only permits its
    previously qualified direction. No inference can create a third value."""
    from setup_diagnostics import diagnostic_baseline, PracticeHypothesis, practice_hypotheses
    from types import SimpleNamespace
    if (not diagnostic_baseline(laps,regional=True) or laps[0].source!="LIVE_RAW"
            or len(owner)!=4 or (laps[0].profile_id,laps[0].session_uid,laps[0].player_index)!=owner[:3]
            or context.get("packet_format")!=2026 or context.get("game_build")!=REFERENCE_BUILD
            or context.get("formula")!=13 or context.get("network_game")!=0
            or context.get("parc_ferme_rules") not in (0,1)):
        return ()
    from weekend_intelligence import comparable_trial_fuel
    budget=comparable_trial_fuel(laps)
    if budget is None or budget.fuel_laps is None or budget.fuel_laps<3:
        # A fresh control baseline can still be selected, but not an edit
        # whose requested comparison cannot be safely completed.
        return ()
    verified=practice_hypotheses(laps)
    first=laps[0]; ctx=first.context; c=first.conditions
    temps=tuple(v for i in (0,2) for v in (
        min(l.conditions.temperature_range[i] for l in laps),
        max(l.conditions.temperature_range[i+1] for l in laps)))
    if temps[1]-temps[0]>2 or temps[3]-temps[2]>2:
        return ()
    refs=tuple((l.lap,l.start_sequence,l.end_sequence) for l in laps)
    key=(first.profile_id,c.team_id)+tuple(ctx[i] for i in (0,1,2,3,4,5,6,7,10))
    result=[]
    for h in questions:
        if (not isinstance(h,PracticeHypothesis) or h.parameter not in FIELDS
                or h.source_ranges!=refs or h not in verified):
            continue
        if h.status=="experimental" and h.direction is None:
            directions=("increase","decrease")
        elif allow_directional and h.status=="directional" and h.direction in ("increase","decrease"):
            directions=(h.direction,)
        else:
            continue
        grid=REFERENCE_TRIAL_GRIDS[h.parameter]
        value=c.setup_values[FIELDS.index(h.parameter)]
        if not _valid_grid(grid,h.parameter,value):
            continue
        g=SimpleNamespace(minimum=grid[0],maximum=grid[1],step=grid[2])
        probes=[]
        for direction in directions:
            pair=_step(value,g,direction)
            if pair is not None and all(wire_value(h.parameter,v) for v in pair):
                candidate=Candidate(first.profile_id,first.recording_id,tuple(map(reference,laps)),
                    first.setup_id,key,c.environment[2:],first.weather,temps,c.auxiliary_setup,
                    h.parameter,direction,h.rationale,h.tradeoff,("practice-probe",h.signal),
                    h.region_m,owner,ctx[8])
                probes.append(PracticeProbe(candidate,*pair))
        if probes:
            result.append((h,tuple(probes)))
    return tuple(result)


def build_practice_probe(laps,h,owner,context):
    """Existing independent fallback: increase first, decrease at the bound."""
    options=build_practice_probes(laps,(h,),owner,context)
    return options[0][1][0] if options else None


def revalidate_practice_probe(probe,snapshot,*,profile_id,received_at,now,simulation,
                              source_verified,scope=None,garage=True):
    """Separate gate: never accepted by prepare()/directional_evidence().

    An explicit manual grid overrides the reference; disagreement stops the
    experiment, not silently changing its pinned target.
    """
    from types import SimpleNamespace
    if not isinstance(probe,PracticeProbe):
        return False
    c=probe.candidate
    if (not c.live_owner or c.target is not None or c.parameter not in FIELDS
            or len(c.evidence_codes)!=2 or c.evidence_codes[0]!="practice-probe"
            or c.direction not in ("increase","decrease") or len(c.source_refs)!=3):
        return False
    view=_current(c,snapshot,profile_id,received_at,now,simulation,require_garage=garage)
    if view is None:
        return False
    try:
        if source_verified(probe) is not True:
            return False
    except Exception:
        return False
    grid=reference_grid(view,c.parameter)
    if scope is not None:
        # The saved context must be verified anew in the garage. On track
        # accept it only if its owner/context still matches the current view.
        if not isinstance(scope,MenuScope) or scope.anchor[0]!=c.live_owner:
            return False
        entry=capability_for(view,c.parameter,scope.revision,catalog=scope.catalog,scope=scope)
        if entry is None:
            return False
        if garage:
            anchor=menu_anchor(snapshot,profile_id=profile_id,received_at=received_at,now=now,simulation=simulation)
            if anchor is None or anchor[:-1]!=scope.anchor:
                return False
        grid=(entry.minimum,entry.maximum,entry.step)
    if not grid or not _valid_grid(grid,c.parameter,view.setup.get(c.parameter)):
        return False
    pair=_step(view.setup.get(c.parameter),SimpleNamespace(minimum=grid[0],maximum=grid[1],step=grid[2]),c.direction)
    return pair==(probe.before,probe.after)


def probe_values_match(probe,baseline_values,observed_values):
    """Actual single decoded change, preserving all other 19 values."""
    if not isinstance(probe,PracticeProbe) or observed_values is None or len(observed_values)!=20:
        return False
    i=FIELDS.index(probe.candidate.parameter)
    return (abs(baseline_values[i]-probe.before)<=.00002
            and abs(observed_values[i]-probe.after)<=.00002
            and all(x==y for j,(x,y) in enumerate(zip(baseline_values,observed_values)) if j!=i))
