"""Optional loopback-only decision support for confirmed practice evidence.

No free-text model output enters radio, no remote inference, commands,
tools or game writes. Provisioning belongs to the dedicated AI component. The model compares measured engineering hypotheses, cites evidence and
selects a falsifiable trial or inspection. Radio and edit permission are separate. All numeric facts and guard decisions remain deterministic.
"""
from dataclasses import dataclass
from collections import deque
from statistics import median
import math
import http.client
import json
import re
from threading import Condition, Thread
import time
from setup_telemetry import FIELDS

MODEL="qwen3:4b-instruct"
# Ollama's published Q4_K_M manifest ID. Do not silently select another model.
MODEL_DIGEST_PREFIX="0edcdef34593"
MODEL_DIGEST="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
PORT=11434
MAX_REPLY=65536
MAX_REQUEST=16384
CONTEXT=2048
ANALYSIS_CONTEXT=4096
# Inference is independent of the immediate factual radio path. The longer
# budget is a provisional protective ceiling, not a GPU benchmark. A result
# also needs current owner, generation, setup and decision token. Tune on
# measured target hardware; do not gate immediate factual radio on inference.
WAIT_SECONDS=150.0
REQUEST_TIMEOUT=2.0
DECISION_TIMEOUT=120.0
COOLDOWN_SECONDS=0.  # evidence identity and latest-only queue already deduplicate
RETRY_SECONDS=60.
KEEP_ALIVE="5m"

SYSTEM=(
    "You are the local F1 practice engineer's decision helper. Select exactly one"
    " of the already verified choices for the current practice programme."
    " Balance: diagnose repeatable handling; race: tyre life and repeatable pace;"
    " qualifying: clean short-run preparation. Prioritize actionable evidence,"
    " confidence and observed tradeoffs. The first choice is the safe default."
    " Do not invent a setting, event, number, cause or radio text. Do not add"
    " instructions. Return only the JSON object with the permitted choice index."
)


@dataclass(frozen=True)
class Decision:
    token: tuple  # local only, never serialized to the model
    context: dict
    choices: tuple[dict,...]


def decision_schema(n):
    if not 2<=n<=6:
        raise ValueError("Decision requires 2–6 verified alternatives")
    return {"type":"object","properties":{"choice":{"type":"integer","enum":list(range(n))}},
            "required":["choice"],"additionalProperties":False}


def parse_choice(content,n):
    if not isinstance(content,str) or len(content)>256:
        raise ValueError("Invalid choice")
    value=json.loads(content)
    if (not isinstance(value,dict) or set(value)!={"choice"} or
            type(value["choice"]) is not int or not 0<=value["choice"]<n):
        raise ValueError("Unverified choice")
    return value["choice"]


# These are driving checks, not setup changes or diagnoses. The model may
# compose an additional check only for its selected measured observation.
CHECK_TEXT = {
    "repeat_line": "На следующем круге повтори траекторию и скорость входа.",
    "smooth_steering": "На следующем круге проверь плавность руления.",
    "smooth_throttle": "На следующем круге плавнее открывай газ на выходе.",
    "repeat_braking": "Повтори точку торможения и плавно отпускай тормоз.",
    "compare_pace": "Следующие два зачётных круга проедь в одном ритме, сравним разброс.",
    "check_clear_track": "На следующем свободном зачётном круге повтори замер, проверим влияние трафика.",
    "observe_wear": "Проедь ещё три зачётных круга на том же комплекте и сетапе, сравним темп износа.",
    "observe_temperature": "Проедь ещё два зачётных круга на том же комплекте в одном ритме, сравним температуру шин.",
    "observe_fuel": "Проедь ещё два зачётных круга в том же ритме, проверим расход топлива.",
    "repeat_conditions": "Не меняй сетап. Проедь три зачётных круга на одном комплекте в стабильном темпе.",
    "none": "",
}


@dataclass(frozen=True)
class Assessment:
    index: int
    check: str


def permitted_checks(code):
    topic=code.removeprefix("driving_").rsplit(":",1)[-1].removeprefix("driving_")
    if topic in ("steering_response","loaded_steering_reversal","vertical_load_change"):
        return ("repeat_line","smooth_steering","check_clear_track","none")
    if topic=="exit_throttle_lift" or topic.startswith("rear_rotation_excess_"):
        return ("smooth_throttle","check_clear_track","none")
    if topic=="brake_reapplication" or topic.startswith("wheel_rotation_drop_"):
        return ("repeat_braking","check_clear_track","none")
    if topic=="pace":
        return ("compare_pace","none")
    if topic=="fuel":
        return ("observe_fuel","none")
    if topic.startswith("tyre_surface_"):
        return ("observe_temperature","none")
    if topic in ("wear","front_wear","rear_wear") or topic.startswith("tyre_wear_"):
        return ("observe_wear","none")
    if topic=="setup_pace" or code.startswith("effect:"):
        return ("repeat_conditions","none")
    return ("none",)


def _unique_json(content):
    def pairs(rows):
        result={}
        for k,v in rows:
            if k in result:
                raise ValueError("Duplicate response field")
            result[k]=v
        return result
    return json.loads(content,object_pairs_hook=pairs)


def assessment_actions(choices):
    if not 1<=len(choices)<=6:
        raise ValueError("Assessment requires measured observations")
    return {f"O{i}_{check}":Assessment(i,check)
            for i,c in enumerate(choices) for check in permitted_checks(c["code"])}


def assessment_schema(choices):
    return {"type":"object","properties":{"review":{
        "type":"string","enum":list(assessment_actions(choices))}},
        "required":["review"],"additionalProperties":False}


def parse_assessment(content,choices):
    if not isinstance(content,str) or len(content)>256:
        raise ValueError("Invalid assessment")
    row=_unique_json(content)
    if not isinstance(row,dict) or set(row)!={"review"} or type(row["review"]) is not str:
        raise ValueError("Unverified assessment")
    selected=assessment_actions(choices).get(row["review"])
    if selected is None:
        raise ValueError("Unverified assessment")
    return selected


# Versioned engineering reasoning contract. The model links independently
# measured facts, competing hypotheses and a qualified experiment. It cannot
# authorize a new parameter, physical fact, menu range or numerical adjustment.
@dataclass(frozen=True)
class EngineeringAssessment:
    hypothesis_id: str
    status: str
    evidence_ids: tuple
    alternative_id: str
    parameter: str | None
    direction: str | None
    test_id: str


def _inspection_tests(h):
    """A trial token is never an inspection. Default check is non-editing."""
    checks=tuple(dict.fromkeys(t for t in h.get("test_ids",(h["test_id"],))
                               if t in CHECK_TEXT and t!="none"))
    return checks or ("repeat_conditions",)


def _qualified_direction(h,rows):
    return (h["directional_allowed"] is True and h["parameter"] in FIELDS
            and h["direction"] in ("increase","decrease")
            and h["test_id"]==h["id"]+"T"
            and len({e["lap"] for e in rows})>=3
            and all(e.get("traffic")=="clear" for e in rows))


def engineering_reviews(hypotheses):
    """Version 2: each review atomically binds hypothesis, verdict, plausible
    competing cause and permitted experiment. No independent parameter/direction
    fields can contradict the verdict. The model chooses a lead measured row;
    the whole independently qualified source set remains attached.
    """
    if not 1<=len(hypotheses)<=4:
        raise ValueError("Bounded engineering context required")
    reviews={}
    for h in hypotheses:
        if (not re.fullmatch(r"H[0-3]",h["id"]) or not 2<=len(h["evidence"])<=6
                or not 1<=len(h["alternatives"])<=3
                or len({e["id"] for e in h["evidence"]})!=len(h["evidence"])
                or len({a["id"] for a in h["alternatives"]})!=len(h["alternatives"])):
            raise ValueError("Malformed engineering evidence")
        ids=tuple(e["id"] for e in h["evidence"])
        checks=_inspection_tests(h)
        directions=_qualified_direction(h,h["evidence"])
        for i,a in enumerate(h["alternatives"]):
            if directions:
                reviews[f'{h["id"]}_trial_A{i}']=EngineeringAssessment(
                    h["id"],"directional_trial",ids,a["id"],h["parameter"],h["direction"],h["test_id"])
            for j,check in enumerate(checks[:3]):
                reviews[f'{h["id"]}_inspect{j}_A{i}']=EngineeringAssessment(
                    h["id"],"inspect",ids,a["id"],None,None,check)
            reviews[f'{h["id"]}_insufficient_A{i}']=EngineeringAssessment(
                h["id"],"insufficient",ids,a["id"],None,None,checks[0])
    if not reviews:
        raise ValueError("No engineering reviews")
    return reviews


def engineering_schema(hypotheses):
    reviews=engineering_reviews(hypotheses)
    return {"type":"object","properties":{
        "review":{"type":"string","enum":list(reviews)},
        "lead":{"type":"integer","enum":list(range(max(len(h["evidence"]) for h in hypotheses)))}},
        "required":["review","lead"],"additionalProperties":False}


def engineering_prompt_context(context,hypotheses):
    """Compact actual evidence and legal reviews, no radio phrases or owner IDs.
    Slot numbers are local to the selected hypothesis, not global raw IDs.
    """
    reviews=engineering_reviews(hypotheses)
    allowed=("stage","focus","programme","observed_run","previous_practice_notes","evidence_quality","weekend_history",
             "measured_laps","setup","build","formula","circuit","assist","track_temp","air_temp",
             "menu_verified","track_profile","prior_effect","previous_effect","previous_hypotheses","schema",
             "pace","delta_ms","wear","local_counts","changes")
    programme={k:context[k] for k in allowed if k in context}
    compact=[]
    for h in hypotheses:
        entry={k:h[k] for k in ("id","parameter","direction","directional_allowed","region_m",
              "phase","sector","corner","corner_name","location_confidence","measured_region","observation","primary_metric","guard_metric","tradeoff","proof","ab") if k in h}
        entry["evidence"]=[]
        for i,e in enumerate(h["evidence"]):
            row={k:e[k] for k in ("lap","distance_m","speed_kph","metrics","traffic") if k in e}
            if isinstance(row.get("metrics"),(list,tuple)):
                row["metrics"]=dict(row["metrics"])
            row["slot"]=i
            entry["evidence"].append(row)
        entry["alternatives"]=[a["text"] for a in h["alternatives"]]
        # IDs explicitly encode the alternative index; only inspection names
        # need extra interpretation. Grounding is independent of model claims.
        entry["inspection_tests"]=list(_inspection_tests(h))[:3]
        entry["reviews"]=[key for key,row in reviews.items() if row.hypothesis_id==h["id"]]
        compact.append(entry)
    programme["analysis_hypotheses"]=compact
    return programme


def validate_engineering(row,hypotheses):
    if not isinstance(row,EngineeringAssessment):
        raise ValueError("Engineering assessment required")
    h=next((h for h in hypotheses if h["id"]==row.hypothesis_id),None)
    if h is None or row.status not in ("directional_trial","inspect","insufficient"):
        raise ValueError("Unknown engineering hypothesis")
    if (not isinstance(row.evidence_ids,tuple) or not 2<=len(row.evidence_ids)<=6
            or any(type(v) is not str for v in row.evidence_ids)
            or len(set(row.evidence_ids))!=len(row.evidence_ids)):
        raise ValueError("Missing independent evidence")
    valid={e["id"]:e for e in h["evidence"]}
    if any(v not in valid for v in row.evidence_ids):
        raise ValueError("Cross-hypothesis or invented evidence")
    if row.alternative_id not in {a["id"] for a in h["alternatives"]}:
        raise ValueError("Unverified competing explanation")
    if row.status=="directional_trial":
        if (not _qualified_direction(h,tuple(valid[v] for v in row.evidence_ids))
                or row.parameter!=h["parameter"] or row.direction!=h["direction"]
                or row.test_id!=h["test_id"]):
            raise ValueError("Unqualified engineering direction")
    elif (row.direction is not None or row.parameter is not None
          or row.test_id not in _inspection_tests(h)):
        raise ValueError("Non-directional response cannot propose an edit")
    return row


def parse_engineering(content,hypotheses):
    if not isinstance(content,str) or len(content)>512:
        raise ValueError("Invalid engineering response")
    r=_unique_json(content)
    if (not isinstance(r,dict) or set(r)!={"review","lead"}
            or type(r["review"]) is not str or type(r["lead"]) is not int):
        raise ValueError("Invalid engineering review schema")
    row=engineering_reviews(hypotheses).get(r["review"])
    if row is None or not 0<=r["lead"]<len(row.evidence_ids):
        raise ValueError("Unverified review or evidence slot")
    # Highlight the model's selected strongest row, retain the complete proof.
    from dataclasses import replace
    lead=r["lead"]
    row=replace(row,evidence_ids=(row.evidence_ids[lead],)+row.evidence_ids[:lead]+row.evidence_ids[lead+1:])
    return validate_engineering(row,hypotheses)


ENGINEERING_SYSTEM=(
    "F1 practice engineering analysis. Compare the measured hypotheses against the programme, actual "
    "setup, phase, traffic, prior A/B and tradeoff. Pick the hypothesis with the most useful next experiment. "
    "Programme is the session objective (FP1 balance, FP2 resources and race pace, FP3 fast-lap consistency, sprint combined); focus is the observed run adaptation. Prior-session history is descriptive, not A/B authority. "
    "A trial is a reversible hypothesis, not a diagnosis or proof of causation. If a repeated matched "
    "one-control A/B has a clear favourable tested value and no guard conflict, prefer its qualified trial. "
    "A direct qualified repeated signal can also justify a conditional trial; if other explanations dominate, "
    "inspect first. If evidence is inadequate/conflicting, select insufficient. "
    "Each allowed review ID binds the hypothesis Hn, trial/inspect/insufficient, and alternative A index. "
    "inspectN selects inspection_tests[N]; A0 means alternatives[0]. Trial means the listed parameter/direction "
    "only; inspect and insufficient never authorize any edit. Choose the best plausible alternative to rule out, "
    "and lead = slot of strongest measured evidence within that SAME hypothesis (not a lap number). "
    "Use actual comparative metrics; missing data is unknown, relative proxies are not physical units. "
    "No new facts, parameters, settings, numbers or radio text. Return ONLY {review,lead} using allowed IDs."
)


ANALYSIS_SYSTEM=(
    "You are the F1 practice engineer. Evaluate the measured lap evidence and its limitations. "
    "Prioritize the most useful observation for the current programme and select a next driving "
    "check from that observation's allowed review IDs. Missing values mean unknown. Traffic, incomplete "
    "coverage or differing conditions prohibit causal setup claims, not measured timing or resource "
    "observations. Do not invent facts, settings, causes or free text. Return ONLY the JSON review ID."
)



# Practice-analysis v3: pinned LIVE evidence and atomic experiment decisions.
PRACTICE_SYSTEM=(
    "You are the F1 practice engineer. Compare the competing measured questions, "
    "current setup, session objective, lap conditions, local traffic and previous test outcomes. "
    "Programme is the stage goal: balance prioritizes car response, race prioritizes sustainable pace and tyre/fuel rates, "
    "qualifying prioritizes repeatable fast-lap local braking/traction, combined balances all. Focus adapts to measured fuel, not proven driver intent. "
    "Weekend history is historical only: unresolved questions deserve fresh evidence, tested ones are follow-ups, "
    "requested_after is not confirmed_after. Prior session summaries may mix conditions; wheel order is rear left/right, front left/right. Do not transfer a cause, edit permission, or A/B result across sessions. "
    "Choose the most useful next controlled experiment. A qualified directional question permits "
    "only its given direction; an experimental sensitivity question has no proven direction. "
    "Choose one allowed adjacent direction to test the mechanism, not a prediction of improvement. "
    "A regional sensitivity test may have two symptom crossings and three comparable samples; symptom_observed=false is a measured pass without that threshold crossing, not a third symptom. "
    "A planned_balance question is a deliberate one-step sensitivity experiment on a measured, repeatable phase, not a detected fault. "
    "The exact subsegment and adjacent supporting measurements are fixed; do not assert a symptom or an improvement. "
    "A measured_traffic wear question permits an exploratory reversible tyre pressure step only. "
    "Actual wear and stable pace justify a sensitivity test, not a claim of a defect or an improvement. "
    "Prefer a probe if repeated independent evidence and a legal direction exist and the control "
    "metric is useful; do not mistake normal tyre loading, traffic or driver input for a defect. "
    "If another explanation needs a new comparable series, choose baseline; if no useful experiment "
    "or baseline is supported, choose insufficient. For needs_controlled_baseline only baseline or "
    "insufficient is allowed. Never use conditions from one question as proof of another. "
    "Choose a competing explanation ID from the selected question to rule out, and lead as the "
    "zero-based slot of its strongest measured lap. Primary and guard metrics are fixed by evidence; "
    "relative proxies are not physical units. Do not invent numerical targets, facts, edit permission "
    "or speech. Choose a single review code from the selected question; it binds hypothesis, action, direction and alternative. Output ONLY {review,lead}. "
    "Review codes baseline and insufficient never edit the setup."
)


@dataclass(frozen=True)
class PracticeAssessment:
    hypothesis_id: str
    status: str
    parameter: str | None
    direction: str | None
    alternative_id: str
    evidence_ids: tuple
    primary_metric: str
    guard_metric: str


def _validate_questions(questions):
    if not isinstance(questions,(tuple,list)) or not 1<=len(questions)<=4:
        raise ValueError("Bounded practice questions required")
    for i,h in enumerate(questions):
        ident=f"P{i}"
        if (h.get("id")!=ident or h.get("parameter") not in FIELDS
                or h.get("status") not in ("experimental","directional","needs_controlled_baseline")
                or not isinstance(h.get("primary_metric"),str) or not h["primary_metric"]
                or not isinstance(h.get("guard_metric"),str) or not h["guard_metric"]):
            raise ValueError("Invalid measured question")
        evidence=h.get("evidence",())
        alternatives=h.get("alternatives",())
        directions=h.get("directions",())
        actions=h.get("actions",())
        # Only the independently qualified exploratory pressure path may
        # use whole-lap resource measurements in known traffic. Never allow
        # this exception for directional or other physical parameters.
        exploratory=(h.get("scope")=="exploratory_wear_traffic"
            and h["status"]=="experimental" and h["parameter"] in
                ("front_left_pressure","front_right_pressure","rear_left_pressure","rear_right_pressure")
            and h["primary_metric"]=="wear_delta_pp_per_lap" and h["guard_metric"]=="lap_pace_and_other_wheel_wear"
            and h.get("signal")=="repeated_wear_rate_"+h["parameter"].removesuffix("_pressure")
            and all(e.get("traffic")=="measured_traffic" and
                    type(e.get("near_fraction")) in (float,int) and 0<=e["near_fraction"]<=1 for e in evidence)
            and any(e["near_fraction"]>0 for e in evidence))
        if str(h.get("signal","")).startswith("planned_balance_") and h.get("scope")!="planned_balance":
            raise ValueError("Missing planned experiment scope")
        if h.get("scope")=="planned_balance":
            from setup_diagnostics import PLANNED_BALANCE, RULES
            p=h["parameter"]; support=h.get("fine_support",())
            if (p not in PLANNED_BALANCE or h["status"]!="experimental"
                    or h.get("signal")!="planned_balance_"+p
                    or h["primary_metric"]!=RULES[p].metric or h["guard_metric"]!=RULES[p].guard
                    or h.get("qualified_direction") is not None
                    or not isinstance(support,(tuple,list)) or not 2<=len(support)<=12
                    or any(type(i) is not int or not 0<i<3000 for i in support)
                    or any(b!=a+1 for a,b in zip(support,support[1:]))
                    or any(e.get("fine_index")!=support[0] or e.get("traffic")!="clear"
                           or "symptom_observed" in e
                           or not {"speed_before_kph","throttle_before","throttle_after",
                                   "brake_before","brake_after","gear"}.issubset(e.get("metrics",{}))
                           for e in evidence)):
                raise ValueError("Unqualified planned balance opportunity")
        recurrence=tuple(e.get("symptom_observed") for e in evidence)
        measured_recurrence=any(v is not None for v in recurrence)
        if (measured_recurrence and (h["status"]!="experimental" or
                    not all(type(v) is bool for v in recurrence) or sum(recurrence)<2)):
            raise ValueError("Insufficient independent regional recurrence")
        if (len(evidence)!=3 or len({e["lap"] for e in evidence})!=3
                or tuple(e["id"] for e in evidence)!=tuple(f"{ident}E{j}" for j in range(3))
                or not 1<=len(alternatives)<=3
                or tuple(a["id"] for a in alternatives)!=tuple(f"{ident}A{j}" for j in range(len(alternatives)))
                or len(set(directions))!=len(directions) or any(d not in ("increase","decrease") for d in directions)
                or not actions or "insufficient" not in actions
                or len(set(actions))!=len(actions) or not set(actions)<= {"probe","baseline","insufficient"}
                or ("probe" in actions)!=bool(directions)
                or (h["status"]=="needs_controlled_baseline" and directions)
                or (h["status"]=="directional" and any(d!=h.get("qualified_direction") for d in directions))
                or ("probe" in actions and not exploratory and any(e.get("traffic")!="clear" for e in evidence))
                or any(not isinstance(e.get("metrics"),dict) or not e["metrics"] or any(
                    type(v) not in (int,float) or not math.isfinite(v) for v in e["metrics"].values())
                    for e in evidence)):
            raise ValueError("Unqualified practice evidence or action")
    return questions


def practice_reviews(questions):
    """Atomic decisions, as in v2: the grammar cannot combine an allowed
    action from one question with a direction or alternative from another."""
    reviews={}
    for h in _validate_questions(questions):
        for action in h["actions"]:
            directions=h["directions"] if action=="probe" else ("none",)
            for direction in directions:
                for i,a in enumerate(h["alternatives"]):
                    code=f'{h["id"]}_{direction if action=="probe" else action}_A{i}'
                    reviews[code]=_assessment(h,action,direction,a["id"],0)
    return reviews


def practice_schema(questions):
    return {"type":"object","properties":{
        "review":{"type":"string","enum":list(practice_reviews(questions))},
        "lead":{"type":"integer","enum":[0,1,2]}},
        "required":["review","lead"],"additionalProperties":False}


def _assessment(h,action,direction,alternative,lead):
    if (action not in h["actions"] or alternative not in {a["id"] for a in h["alternatives"]}
            or type(lead) is not int or not 0<=lead<3):
        raise ValueError("Cross-hypothesis or unavailable decision")
    if action=="probe":
        if direction not in h["directions"] or h["status"]=="needs_controlled_baseline":
            raise ValueError("Direction has no independently admitted step")
        status="directional_trial" if h["status"]=="directional" else "sensitivity_trial"
        parameter=h["parameter"]
    else:
        if direction!="none":
            raise ValueError("Non-editing review cannot give a direction")
        status="controlled_baseline" if action=="baseline" else "insufficient"
        parameter=direction=None
    ids=tuple(e["id"] for e in h["evidence"])
    ids=(ids[lead],)+ids[:lead]+ids[lead+1:]
    return PracticeAssessment(h["id"],status,parameter,direction,alternative,ids,
                              h["primary_metric"],h["guard_metric"])


def parse_practice(content,questions):
    if not isinstance(content,str) or len(content)>512:
        raise ValueError("Invalid practice response")
    row=_unique_json(content)
    if (not isinstance(row,dict) or set(row)!={"review","lead"}
            or type(row["review"]) is not str or type(row["lead"]) is not int
            or not 0<=row["lead"]<3):
        raise ValueError("Invalid practice response schema")
    selected=practice_reviews(questions).get(row["review"])
    if selected is None:
        raise ValueError("Unknown or unavailable practice review")
    from dataclasses import replace
    ids=selected.evidence_ids
    lead=row["lead"]
    return validate_practice(replace(selected,evidence_ids=(ids[lead],)+ids[:lead]+ids[lead+1:]),questions)


def validate_practice(row,questions):
    if not isinstance(row,PracticeAssessment):
        raise ValueError("Practice assessment required")
    hs=_validate_questions(questions)
    h=next((h for h in hs if h["id"]==row.hypothesis_id),None)
    action={"sensitivity_trial":"probe","directional_trial":"probe",
            "controlled_baseline":"baseline","insufficient":"insufficient"}.get(row.status)
    if (h is None or action is None or not isinstance(row.evidence_ids,tuple)
            or len(row.evidence_ids)!=3):
        raise ValueError("Invalid practice assessment")
    ids=tuple(e["id"] for e in h["evidence"])
    if row.evidence_ids[0] not in ids:
        raise ValueError("Invented evidence")
    expected=_assessment(h,action,row.direction if row.direction is not None else "none",
                         row.alternative_id,ids.index(row.evidence_ids[0]))
    if expected!=row:
        raise ValueError("Practice assessment does not match the admitted evidence")
    return row


def _rounded(x):
    return round(x,4) if type(x) in (float,int) and math.isfinite(x) else None


def practice_question_context(review):
    """Fixed bounded payload built only from the three retained measured laps.
    No packet bytes, filename, owner ID, configuration hash or raw sequences."""
    from setup_corner_phases import locate_laps
    from setup_diagnostics import PRACTICE_WHEELS,exploratory_wear_baseline
    from setup_traffic import NEAR
    first=review.baseline[0]
    hypotheses=[]
    for i,option in enumerate(review.options):
        h=option.hypothesis; ident=f"P{i}"
        evidence=[]
        exploratory=(h.primary_metric=="wear_delta_pp_per_lap" and h.parameter.endswith("_pressure")
            and h.status=="experimental" and exploratory_wear_baseline(review.baseline))
        for j,lap in enumerate(review.baseline):
            row=dict(id=f"{ident}E{j}",lap=lap.lap)
            if h.primary_metric=="wear_delta_pp_per_lap":
                n,a,b=h.baseline[j]
                if n!=lap.lap:
                    raise ValueError("Wear evidence is not pinned to lap")
                row.update(metrics={"affected_wheel_wear_pp":_rounded(a),"other_on_axle_wear_pp":_rounded(b)},
                           traffic="clear" if lap.eligible else "lap_not_clean")
                if exploratory:
                    bins=dict(lap.traffic_bins)
                    row.update(traffic="measured_traffic",near_fraction=round(sum(v==NEAR for v in bins.values())/len(bins),3))
            else:
                o=h.observations[j]
                if o.lap!=lap.lap:
                    raise ValueError("Local evidence is not pinned to lap")
                # Preserve actual primary, guard, speed, and relevant local
                # controls. The source-pinned local admission verified traffic.
                row.update(metrics={h.primary_metric:_rounded(o.primary),
                                    h.guard_metric:_rounded(o.guard)},
                           distance_m=_rounded(o.distance_m),traffic="clear")
                if h.symptom_laps:
                    row["symptom_observed"]=lap.lap in h.symptom_laps
                if h.fine_support:
                    row["fine_index"]=o.fine_index
                    # A sensitivity question contains no symptom claim. Give
                    # Qwen the actual controls defining the measured phase,
                    # not just the response proxy and a location.
                    row["metrics"].update(zip(
                        ("speed_before_kph","throttle_before","throttle_after",
                         "brake_before","brake_after","gear"),
                        map(_rounded,(o.signature[2],*o.signature[6:10],o.signature[-1][1]))))
                measured=dict(o.metrics)
                for k in ("speed_kph","steer_before","steer_after","lateral_g_before","lateral_g_after"):
                    if k in measured and _rounded(measured[k]) is not None:
                        row["metrics"][k]=_rounded(measured[k])
            evidence.append(row)
        e=dict(id=ident,parameter=h.parameter,status=h.status,signal=h.signal,
               primary_metric=h.primary_metric,guard_metric=h.guard_metric,qualified_direction=h.direction,
               observation=h.rationale[:220],tradeoff=h.tradeoff[:160],
               alternatives=tuple(dict(id=f"{ident}A{k}",text=a[:140])
                                  for k,a in enumerate(h.alternatives[:3])),
               directions=tuple(p.candidate.direction for p in option.probes),
               actions=option.actions,evidence=tuple(evidence),region_m=h.region_m,
               phase=h.phase,sector=h.sector)
        if exploratory:
            e["scope"]="exploratory_wear_traffic"
        if h.fine_support:
            e.update(scope="planned_balance",fine_support=h.fine_support)
        if h.region_m:
            loc=locate_laps(review.context,first.conditions.track_length_m,h.region_m,
                            h.phase,h.sector,review.baseline)
            if loc and loc.corner:
                e.update(corner=loc.corner,sector=loc.sector,phase=loc.phase)
        if h.primary_metric=="wear_delta_pp_per_lap":
            e["wheel"]=h.signal.removeprefix("repeated_wear_rate_")
        hypotheses.append(e)
    context=dict(schema="practice-analysis-v3",stage=review.context.get("session_type"),
        focus=review.focus,programme=review.programme.nominal if review.programme else review.focus,
        observed_run=review.programme.observed_run if review.programme else "unconfirmed",
        weekend_history=review.weekend_history or {},
        build=review.context.get("game_build"),circuit=review.context.get("circuit_id"),
        weather=first.weather,assist=first.conditions.environment[2:],
        temperature_c=first.conditions.temperature_range,setup=dict(zip(FIELDS,map(_rounded,first.conditions.setup_values))),
        tyre_order=PRACTICE_WHEELS,menu_verified=False,
        measured_laps=tuple(dict(lap=l.lap,lap_time_ms=l.lap_time_ms,
             compound=l.compound,tyre_age=l.tyre_age_start,fuel_start_kg=_rounded(l.fuel_start_kg),
             fuel_used_kg=_rounded(l.resources.fuel_used_kg),
             wear_delta_pp=tuple(_rounded(v) for v in l.resources.wear_delta_pp),
             exclusions=l.exclusions) for l in review.baseline),
        previous_tests=tuple(dict(parameter=r.parameter,signal=r.signal,before=r.before,
            requested_after=r.after,confirmed_after=r.after if r.confirmed else None,outcome=r.outcome) for r in review.previous_results[-3:]),
        practice_hypotheses=tuple(hypotheses))
    _validate_questions(context["practice_hypotheses"])
    return context


def practice_prompt_context(context):
    """Project only the bounded engineering payload, excluding owner metadata."""
    keys=("schema","stage","focus","programme","observed_run","weekend_history","build","circuit","weather","assist","temperature_c",
          "setup","tyre_order","menu_verified","measured_laps","previous_tests","practice_hypotheses")
    programme={k:context[k] for k in keys if k in context}
    reviews=practice_reviews(context["practice_hypotheses"])
    programme["practice_hypotheses"]=tuple(dict(h,reviews=tuple(
        code for code,row in reviews.items() if row.hypothesis_id==h["id"]))
        for h in context["practice_hypotheses"])
    return programme



class OllamaBackend:
    """Only a selected loopback port; production always uses its owned server."""
    def __init__(self,*,port=PORT,digest=MODEL_DIGEST,warmup_timeout=8.):
        if type(port) is not int or not 1<=port<=65535 or not re.fullmatch(r"[a-f0-9]{64}",digest):
            raise ValueError("Invalid local model descriptor")
        self.port=port
        self.digest=digest
        self.warmup_timeout=warmup_timeout
        self.last_timing=()
        self.last_counts=()

    def _request(self,path,body=None,*,timeout=REQUEST_TIMEOUT):
        payload=None if body is None else json.dumps(body,ensure_ascii=False,allow_nan=False).encode("utf-8")
        if payload is not None and len(payload)>MAX_REQUEST:
            raise ValueError("Decision payload too large")
        conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=timeout)
        try:
            conn.request("GET" if payload is None else "POST",path,body=payload,
                         headers={"Content-Type":"application/json","Accept":"application/json"})
            r=conn.getresponse()
            if r.status!=200:
                raise OSError("Local runtime unavailable")
            data=r.read(MAX_REPLY+1)
            if len(data)>MAX_REPLY:
                raise ValueError("Local response too large")
            value=json.loads(data)
            if not isinstance(value,dict):
                raise ValueError("Invalid local response")
            return value
        finally:
            conn.close()

    def model_status(self):
        try:
            rows=self._request("/api/tags",timeout=1.).get("models",())
            for item in rows:
                if not isinstance(item,dict) or item.get("name")!=MODEL:
                    continue
                digest=str(item.get("digest","")).removeprefix("sha256:")
                size=item.get("size")
                if (re.fullmatch(r"[0-9a-f]{64}",digest) and digest==self.digest and type(size) is int
                        and 2_000_000_000<=size<=3_000_000_000):
                    return "installed"
                return "model_mismatch"
            return "model_missing"
        except (OSError,ValueError,TypeError,http.client.HTTPException):
            return "runtime_missing"

    def warmup(self):
        response=self._request("/api/generate",
            {"model":MODEL,"prompt":"","stream":False,"keep_alive":KEEP_ALIVE,
             "options":{"num_ctx":ANALYSIS_CONTEXT}},timeout=self.warmup_timeout)
        if response.get("done") is not True or response.get("model")!=MODEL:
            raise ValueError("Unexpected warmup model")

    def choose(self,decision,*,timeout=DECISION_TIMEOUT):
        self.last_timing=()
        self.last_counts=()
        practice=decision.context.get("practice_hypotheses",())
        deep=decision.context.get("analysis_hypotheses",())
        structured="measured_laps" in decision.context
        schema=practice_schema(practice) if practice else engineering_schema(deep) if deep else assessment_schema(decision.choices) if structured else decision_schema(len(decision.choices))
        choices=tuple(dict({k:v for k,v in c.items() if k!="radio"},
                           reviews=[f"O{i}_{check}" for check in permitted_checks(c["code"])])
                      for i,c in enumerate(decision.choices)) if structured else decision.choices
        # Only a fixed set of trusted, bounded domain fields is supplied;
        # token/profile/session identifiers are never included.
        # Deep reasoning receives facts/hypotheses, not ready radio phrases.
        payload={"programme":practice_prompt_context(decision.context)} if practice else {"programme":engineering_prompt_context(decision.context,deep)} if deep else {"programme":decision.context,"choices":choices,
                           "response_schema":schema}
        prompt=json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(",",":"))
        body={"model":MODEL,"messages":[{"role":"system","content":PRACTICE_SYSTEM if practice else ENGINEERING_SYSTEM if deep else ANALYSIS_SYSTEM if structured else SYSTEM},
                                      {"role":"user","content":prompt}],
              "stream":False,"think":False,"format":schema,
              "options":{"num_ctx":ANALYSIS_CONTEXT if structured or practice else CONTEXT,"num_predict":128 if practice else 96 if deep else 64 if structured else 24,"temperature":0},
              "keep_alive":KEEP_ALIVE}
        result=self._request("/api/chat",body,timeout=timeout)
        # Optional runtime-reported data, not synthetic timing or GPU proof.
        # Ollama duration fields are nanoseconds. Missing/invalid fields are
        # omitted rather than presented as zero; keep only bounded numbers.
        self.last_timing=tuple((label,round(result[key]/1_000_000)) for key,label in (
            ("load_duration","загрузка"),("prompt_eval_duration","контекст"),
            ("eval_duration","генерация"),("total_duration","всего")) if type(result.get(key)) is int
            and 0<=result[key]<=600_000_000_000)
        self.last_counts=tuple((label,result[key]) for key,label in (("prompt_eval_count","вход"),("eval_count","выход"))
                               if type(result.get(key)) is int and 0<=result[key]<=100000)
        if (result.get("done") is not True or result.get("model")!=MODEL
                or result.get("done_reason") not in (None,"stop")):
            raise ValueError("Incomplete or unexpected model response")
        message=result.get("message")
        if not isinstance(message,dict) or message.get("role")!="assistant" or message.get("tool_calls"):
            raise ValueError("Unexpected model message")
        if practice:
            # Runtime token counts are required for new analytical input: a
            # silently truncated prompt cannot authorize a practice plan.
            counts=dict(self.last_counts)
            if not 0<counts.get("вход",0)<ANALYSIS_CONTEXT-128 or not 0<counts.get("выход",0)<=128:
                raise ValueError("Incomplete practice context or token count")
            return parse_practice(message.get("content"),practice)
        if deep:
            return parse_engineering(message.get("content"),deep)
        return (parse_assessment(message.get("content"),decision.choices) if structured
                else parse_choice(message.get("content"),len(decision.choices)))


@dataclass(frozen=True)
class Selection:
    index: int=0
    assisted: bool=False
    pending: bool=False
    check: str="none"
    analysis: EngineeringAssessment | PracticeAssessment | None=None


class LocalDecisionWorker:
    """At most one pending decision, no inference on UDP/Tk/voice threads.

    A deadline discards enrichment; the baseline is always independent.
    A late answer cannot change a published message. Disconnection invalidates the epoch.
    """
    def __init__(self,*,backend=None,enabled=True,wait=WAIT_SECONDS,
                 cooldown=COOLDOWN_SECONDS,clock=time.monotonic):
        self.backend=backend or OllamaBackend()
        self._enabled=bool(enabled)
        self._clock=clock
        self._wait=wait
        self._cooldown=cooldown
        self._cv=Condition()
        self._stop=False
        self._epoch=0
        self._owner=None
        # Runtime readiness is independent of the LIVE advice generation.
        # Warm the explicitly installed model as soon as the service starts.
        self._probe=self._enabled
        self._probe_epoch=0
        self._work=None
        self._token=None
        self._deadline=0.
        self._phase="idle"
        self._busy=False
        self._selection=Selection()
        self._last_request=-float("inf")
        self._last_probe=-float("inf")
        self._status="checking" if enabled else "disabled"
        self._last_latency_ms=None
        self._last_timing=()
        self._last_counts=()
        self._requests=0
        self._assisted=0
        self._timeouts=0
        self._rejected=0
        self._cancelled=0
        self._runtime_errors=0
        self._expired=0
        self._superseded=0
        self._last_queue_ms=None
        self._last_outcome=None
        self._outcomes={}
        self._accepted_latencies=deque(maxlen=32)
        self._last_topic=None
        self._thread=Thread(target=self._loop,name="ARE-local-AI",daemon=True)
        self._thread.start()

    @property
    def status(self):
        with self._cv:
            status=self._status
            if status=="checking" and self._enabled:
                progress=getattr(self.backend,"progress",None)
                if progress is not None:
                    stage,done,total=progress
                    status=stage
                    if type(total) is int and total>0:
                        status+=f":{max(0,min(100,int(100*done/total)))}"
            return self._enabled,status,self._last_latency_ms

    @property
    def activity(self):
        with self._cv:
            text=f"Локальный ИИ: запросов {self._requests}, принятых ответов {self._assisted}."
            if self._timeouts or self._rejected:
                text+=f" Таймауты: {self._timeouts}, отклонено: {self._rejected}."
            if self._cancelled or self._runtime_errors:
                text+=f" Отозвано: {self._cancelled}, ошибок модели: {self._runtime_errors}."
            if self._expired or self._superseded:
                text+=f" Устарело по бюджету: {self._expired}, заменено в очереди: {self._superseded}."
            if self._selection.pending:
                text+=(" Ожидает свободной модели." if self._phase=="queued" else " Анализ выполняется.")
            if self._last_queue_ms is not None:
                text+=f" Очередь последнего запроса: {self._last_queue_ms} мс."
            if self._last_outcome:
                text+=" Последний итог: "+self._last_outcome+"."
            if self._outcomes:
                names={"directional_trial":"направленные пробы","sensitivity_trial":"эксперименты","controlled_baseline":"контрольные серии",
                       "inspect":"проверки","insufficient":"данных недостаточно","observation":"наблюдения"}
                text+=" Принятые решения: "+", ".join(f"{names[k]} {v}" for k,v in sorted(self._outcomes.items()))+"."
            if len(self._accepted_latencies)>=3:
                v=sorted(self._accepted_latencies)
                text+=f" Принятые запросы ({len(v)}): p50 {round(median(v))} мс, p95 {v[math.ceil(.95*len(v))-1]} мс."
            if self._last_timing:
                text+=" Последний ответ: "+", ".join(f"{k} {v} мс" for k,v in self._last_timing)+"."
            if self._last_counts:
                text+=" Токены: "+", ".join(f"{k} {v}" for k,v in self._last_counts)+"."
            if self._last_topic:
                text+=" Последний запрос: "+self._last_topic+"."
            return text

    def set_enabled(self,enabled):
        with self._cv:
            self._enabled=bool(enabled)
            setter=getattr(self.backend,"set_enabled",None)
            if callable(setter):
                setter(self._enabled)
            self._invalidate_locked()
            self._probe_epoch+=1
            self._probe=self._enabled
            self._status="checking" if self._enabled else "disabled"
            self._last_probe=-float("inf")
            self._last_latency_ms=None
            self._last_timing=()
            self._last_counts=()
            self._cv.notify()

    def _clear_decision_locked(self):
        if self._work is not None:
            self._superseded+=1
        self._work=None
        self._token=None
        self._deadline=0.
        self._phase="idle"
        self._selection=Selection()

    def _invalidate_locked(self):
        self._epoch+=1
        self._clear_decision_locked()

    def prepare(self,owner):
        """Only schedule local probing/preload; never block the packet worker."""
        with self._cv:
            if self._stop:
                return
            changed=owner!=self._owner
            if changed:
                self._invalidate_locked()
                self._owner=owner
            if not self._enabled or owner is None:
                return
            now=self._clock()
            # Native rewinds invalidate decisions, never cancel a model
            # preload. Retry unavailable runtimes while collecting, before
            # the first analytical finding; refresh the five-minute lease.
            if (not self._busy and self._work is None
                    and self._status not in ("loading","checking","integrity_error","unsupported")
                    and now-self._last_probe>=(180. if self._status=="ready" else RETRY_SECONDS)):
                self._probe=True
                self._status="checking"
                self._last_probe=now
                self._cv.notify()

    def cancel_decision(self):
        with self._cv:
            self._clear_decision_locked()

    def offer(self,decision):
        with self._cv:
            if self._stop:
                return False
            if decision.token==self._token:
                return True  # terminal or pending: never resend the same attempt
            # Only the latest useful decision is queued; a superseded request
            # may finish in the background but cannot publish its old result.
            self._clear_decision_locked()
            now=self._clock()
            if (not self._enabled or self._owner is None or self._status!="ready"
                    or (not self._busy and now-self._last_request<self._cooldown)
                    or not (decision.choices or decision.context.get("analysis_hypotheses") or decision.context.get("practice_hypotheses"))):
                return False
            self._token=decision.token
            self._deadline=float("inf")  # queue time is NOT inference time
            self._phase="queued"
            self._selection=Selection(pending=True)
            self._work=(self._epoch,decision,now)
            self._cv.notify()
            return True

    def _expire_locked(self):
        if self._selection.pending and self._phase!="queued" and self._clock()>=self._deadline:
            self._selection=Selection()
            self._phase="expired"
            self._expired+=1
            self._last_outcome="истёк бюджет обработки, факт сохранён"

    def resolve(self,token):
        with self._cv:
            if token!=self._token:
                return Selection()
            self._expire_locked()
            return self._selection

    def decision_phase(self,token):
        with self._cv:
            if token!=self._token:
                return "not_offered"
            self._expire_locked()
            return self._phase

    def _loop(self):
        while True:
            with self._cv:
                while not self._stop and not self._probe and self._work is None:
                    self._cv.wait(timeout=1.)
                    # Initial network failure before the PS5 sends anything
                    # must recover automatically, including in the garage.
                    if (self._enabled and hasattr(self.backend,"progress")
                            and self._status in ("download_error","runtime_error","runtime_missing","busy","disk_space")
                            and self._clock()-self._last_probe>=RETRY_SECONDS):
                        self._probe=True
                        self._status="checking"
                        self._last_probe=self._clock()
                if self._stop:
                    return
                if self._probe:
                    self._probe=False
                    probe_epoch=self._probe_epoch
                    probe=True
                    task=None
                else:
                    task=self._work
                    self._work=None
                    epoch,decision,enqueued_at=task
                    if epoch!=self._epoch or self._token!=decision.token:
                        continue
                    start=self._clock()
                    deadline=start+self._wait
                    self._deadline=deadline
                    self._phase="checking"
                    self._busy=True
                    self._last_queue_ms=max(0,round((start-enqueued_at)*1000))
                    probe=False
            if probe:
                try:
                    status=self.backend.model_status()
                    if status=="installed":
                        with self._cv:
                            if self._stop or probe_epoch!=self._probe_epoch or not self._enabled:
                                continue
                            self._status="loading"
                        self.backend.warmup()
                        status="ready"
                except (OSError,ValueError,TypeError,RuntimeError,http.client.HTTPException):
                    status="runtime_error"
                with self._cv:
                    if probe_epoch==self._probe_epoch and self._enabled and not self._stop:
                        self._status=status
                        self._last_probe=self._clock()
                continue
            failure=None
            sent=False
            ok=False
            index,action,analysis=0,"none",None
            try:
                # Check only the already-owned running model, never download in
                # a decision. A new owner/decision can revoke this concurrently.
                check=getattr(self.backend,"decision_status",self.backend.model_status)
                if check()!="installed":
                    raise OSError("Local model unavailable")
                with self._cv:
                    remaining=deadline-self._clock()
                    if (remaining<=0 or self._stop or epoch!=self._epoch
                            or decision.token!=self._token):
                        failure="expired"
                    else:
                        self._requests+=1
                        self._last_request=self._clock()
                        self._phase="running"
                        sent=True
                        self._last_topic=("выбор эксперимента" if decision.context.get("practice_hypotheses") else
                            "инженерный анализ" if decision.context.get("analysis_hypotheses") else
                            {"pace":"темп", "fuel":"топливо", "wear":"шины"}.get(
                            decision.choices[0]["code"].rsplit(":",1)[-1],"аналитическое наблюдение"))
                if sent:
                    result=self.backend.choose(decision,timeout=min(DECISION_TIMEOUT,remaining))
                    practice=decision.context.get("practice_hypotheses",())
                    deep=decision.context.get("analysis_hypotheses",())
                    if practice:
                        analysis=validate_practice(result,practice)
                    elif deep:
                        analysis=validate_engineering(result,deep)
                    else:
                        index=result.index if isinstance(result,Assessment) else result
                        action=result.check if isinstance(result,Assessment) else "none"
                        if (type(index) is not int or not 0<=index<len(decision.choices)
                                or action not in permitted_checks(decision.choices[index]["code"])):
                            raise ValueError("Choice out of range")
                    ok=True
            except TimeoutError:
                failure="timeout"
            except (ValueError,TypeError,KeyError):
                failure="rejected"
            except (OSError,RuntimeError,http.client.HTTPException):
                failure="runtime"
            now=self._clock()
            with self._cv:
                self._busy=False
                if epoch!=self._epoch or decision.token!=self._token or self._stop:
                    if sent and not self._stop:
                        self._cancelled+=1
                    continue
                self._last_latency_ms=max(0,round((now-start)*1000))
                self._last_timing=tuple(getattr(self.backend,"last_timing",())) if sent else ()
                self._last_counts=tuple(getattr(self.backend,"last_counts",())) if sent else ()
                if self._selection.pending and ok and now<deadline:
                    self._selection=Selection(index,True,False,action,analysis)
                    self._phase="accepted"
                    self._assisted+=1
                    self._accepted_latencies.append(self._last_latency_ms)
                    kind=analysis.status if analysis is not None else "observation"
                    self._outcomes[kind]=self._outcomes.get(kind,0)+1
                    self._last_outcome={"directional_trial":"направленная проба",
                        "sensitivity_trial":"выбран проверочный эксперимент","controlled_baseline":"выбрана контрольная серия",
                        "inspect":"проверка гипотезы","insufficient":"недостаточно данных",
                        "observation":"наблюдение"}[kind]
                else:
                    already_expired=self._phase=="expired"
                    self._selection=Selection()
                    if failure=="timeout":
                        self._timeouts+=1
                        self._phase="timeout"
                        self._last_outcome="тайм-аут транспорта"
                    elif failure=="runtime":
                        self._runtime_errors+=1
                        self._status="runtime_error"
                        self._last_probe=now
                        self._phase="runtime_error"
                        self._last_outcome="ошибка локальной модели"
                    elif failure=="rejected":
                        self._rejected+=1
                        self._phase="rejected"
                        self._last_outcome="ответ не прошёл проверку"
                    else:
                        if not already_expired:
                            self._expired+=1
                        self._phase="expired"
                        self._last_outcome="истёк бюджет обработки, факт сохранён"

    def close(self):
        with self._cv:
            self._stop=True
            self._invalidate_locked()
            self._cv.notify_all()
        # The managed process is ours; terminate its job and cancel downloads.
        closer=getattr(self.backend,"close",None)
        if callable(closer):
            closer()
        self._thread.join(timeout=.15)
