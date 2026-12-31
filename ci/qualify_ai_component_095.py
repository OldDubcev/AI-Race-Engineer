"""Qualify the actual independently downloaded AI component; no publishing."""
import argparse
from dataclasses import replace
import json
import math
from statistics import median
import time
from pathlib import Path
import subprocess
import sys
from threading import Event

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
from ai_component import ManagedBackend, provision, MODEL_SHA, RUNTIME_SHA
from local_engineer_ai import (Decision, Assessment, EngineeringAssessment,
    validate_engineering, permitted_checks, ANALYSIS_CONTEXT, DECISION_TIMEOUT)


def engineering_cases():
    """Real production-decoded synthetic evidence; no owner recordings.
    Every control receives a clear qualified A/B case; negative cases test
    uncertainty, traffic, insufficient repetitions and competing hypotheses.
    """
    sys.path.insert(0,str(ROOT/"tests"))
    from test_setup_engineering_block_b_095 import collect, REGION
    from test_setup_live_advisor_095 import OWNER
    from live_setup_advisor import decision_for
    from live_setup_evaluation import evaluate_live
    from setup_recommendation_gate import calibration_from_result

    baseline=collect()[0][-3:]
    first=None
    for parameter,i in REGION.items():
        laps,core=collect(parameter)
        window=laps[-3:]
        result=evaluate_live(baseline,window,setup_id=window[0].setup_id,
            change_sequence=baseline[-1].end_sequence+1,region=(i*50,(i+1)*50))
        calibration=calibration_from_result(OWNER,baseline,window,result)
        if calibration is None:
            raise RuntimeError("Unqualified fixture: "+parameter)
        core.calibrations=(calibration,)
        options=core._calibrated_options(window,core.last_at)
        if len(options)!=1:
            raise RuntimeError("Missing production candidate: "+parameter)
        state=replace(core.state(),advice=options[0],trial_options=options,options=(),
                      effect=result,analysis_context=core._analysis_context())
        decision=decision_for(state)
        if decision is None:
            raise RuntimeError("Missing production analysis: "+parameter)
        h=decision.context["analysis_hypotheses"][0]
        if h["parameter"]!=parameter or not h["directional_allowed"] or not h.get("ab"):
            raise RuntimeError("Missing qualified A/B facts: "+parameter)
        if first is None:
            first=decision
        yield parameter,decision,(parameter,h["direction"]),("directional_trial",)

    # Negative cases deliberately REMOVE permission, not falsify positive
    # game claims. Their inputs are synthetic, never recorded player data.
    initial=first.context["analysis_hypotheses"][0]
    for case,reason in (
        ("traffic","Nearby car may explain signal; no clean repeat."),
        ("mixed_guard","Primary metric improved but the guard worsened."),
        ("unknown_sensor","Required motion or tyre measurements missing."),
        ("two_laps","Only two independent laps; no qualified experiment."),
    ):
        h=dict(initial,directional_allowed=False,direction=None,
               observation=reason,proof=("inspection_only",))
        h.pop("ab",None)
        if case=="traffic":
            h["evidence"]=tuple(dict(e,traffic="near") for e in h["evidence"])
        if case=="two_laps":
            h["evidence"]=h["evidence"][:2]
        ctx=dict(first.context,analysis_hypotheses=(h,))
        # Prior A/B in this opposed synthetic scenario must not grant permission.
        ctx.pop("previous_effect",None);ctx["prior_effect"]=None
        yield case,Decision(("negative",case),ctx,()),None,("inspect","insufficient")

    # Multiple real mechanisms: model must compare them, not always pick H0.
    _,core=collect(direct="front_suspension")
    d=decision_for(core.state())
    hs=d.context.get("analysis_hypotheses",()) if d else ()
    if len(hs)<2:
        raise RuntimeError("Missing competing engineering hypotheses")
    yield "competing",d,None,("directional_trial","inspect","insufficient")

    # Make one of two hypotheses explicitly inadequate, keeping real qualified
    # A/B on H1. A clear, comparable experiment must outrank the noisy H0.
    qualified=initial
    weak=dict(initial,directional_allowed=False,direction=None,
              observation="Traffic/confounding: no qualified current setup test.",
              proof=("inspection_only",))
    weak.pop("ab",None)
    weak["evidence"]=tuple(dict(e,traffic="near") for e in weak["evidence"])
    h1=dict(qualified,id="H1",test_id="H1T",
            test_ids=tuple("H1T" if t==qualified["test_id"] else t for t in qualified["test_ids"]),
            evidence=tuple(dict(e,id="H1E"+str(i)) for i,e in enumerate(qualified["evidence"])),
            alternatives=tuple(dict(a,id="H1A"+str(i)) for i,a in enumerate(qualified["alternatives"])))
    yield "qualified_vs_traffic",Decision(("compare",),dict(first.context,
        analysis_hypotheses=(weak,h1)),()),(h1["parameter"],h1["direction"]),("directional_trial",)


def analyze_matrix(backend):
    outcomes=[];failures=[];latencies=[]
    started=time.monotonic()
    for name,decision,expected,statuses in engineering_cases():
        if time.monotonic()-started>24*60:
            failures.append("matrix deadline before "+name)
            break
        begin=time.monotonic()
        result=None;error=None
        try:
            result=backend.choose(decision,timeout=DECISION_TIMEOUT)
            if not isinstance(result,EngineeringAssessment):
                raise ValueError("Missing analytical result")
            validate_engineering(result,decision.context["analysis_hypotheses"])
            if result.status not in statuses:
                raise ValueError("Analytical disposition not adequate")
            if expected is not None and (result.parameter,result.direction)!=expected:
                raise ValueError("Qualified experiment not selected")
            if name=="qualified_vs_traffic" and result.hypothesis_id!="H1":
                raise ValueError("Confounded hypothesis outranked measured experiment")
            counts=dict(backend.last_counts)
            if not 0<counts.get("вход",0)<ANALYSIS_CONTEXT-96:
                raise ValueError("Missing or truncated model input count")
            if not 0<counts.get("выход",0)<=96:
                raise ValueError("Missing or excessive model output count")
        except (OSError,ValueError,TypeError,RuntimeError) as exc:
            error=type(exc).__name__+": "+str(exc)
            failures.append(name+": "+error)
        elapsed=round((time.monotonic()-begin)*1000)
        latencies.append(elapsed)
        row=dict(case=name,ok=error is None,ms=elapsed,error=error,
                 status=getattr(result,"status",None),hypothesis=getattr(result,"hypothesis_id",None),
                 parameter=getattr(result,"parameter",None),direction=getattr(result,"direction",None),
                 tokens=dict(backend.last_counts),runtime_ms=dict(backend.last_timing))
        outcomes.append(row)
        print("ARE_ENGINEERING_CASE "+json.dumps(row,ensure_ascii=True),flush=True)
    values=sorted(latencies)
    summary=dict(cases=len(outcomes),passed=sum(r["ok"] for r in outcomes),
                 failed=len(failures),p50_ms=round(median(values)) if values else None,
                 p95_ms=values[math.ceil(.95*len(values))-1] if values else None,
                 platform="hosted Windows CPU (not target GPU)",errors=failures)
    print("ARE_ENGINEERING_MATRIX "+json.dumps(summary,ensure_ascii=True),flush=True)
    if failures or len(outcomes)!=26:
        raise RuntimeError("Engineering matrix qualification failed")
    print("ARE_ENGINEERING_MATRIX_PASS",flush=True)
    return summary


def practice_cases():
    """v3 production-generated questions, not prewritten candidate radio."""
    sys.path.insert(0,str(ROOT/"tests"))
    from test_setup_practice_block_b_095 import drive,OWNER
    from test_setup_engineering_block_b_095 import collect
    from live_setup_advisor import LiveSetupCore,decision_for
    from live_setup_evaluation import PracticeCycleTracker
    from setup_diagnostics import practice_hypotheses
    from setup_traffic import TRAFFIC_EXCLUSIONS
    from local_engineer_ai import practice_question_context

    core=LiveSetupCore();core.defer_practice_reviews=True
    drive(core)
    d=decision_for(core.state())
    yield "repeated_wear_two_controls",d,("sensitivity_trial",)
    # Withhold whole-lap comparison when traffic is present. The same
    # measured wear now warrants only a baseline or a refusal.
    near=tuple(replace(l,exclusions=(next(iter(TRAFFIC_EXCLUSIONS)),))
               for l in core.practice_cycle.pending.baseline)
    tracker=PracticeCycleTracker()
    tracker.completed_lap(near,practice_hypotheses(near),OWNER,core.context,core.last_at,defer=True)
    r=tracker.pending
    yield "confounded_wear",Decision(r.token,practice_question_context(r),()),("controlled_baseline","insufficient")

    # Actual decoded local motion in known reference build, independent
    # directional suspension questions and exploratory camber compete.
    core=LiveSetupCore();core.defer_practice_reviews=True
    def feed(raw,t):
        b=bytearray(raw)
        if b[6]==1:b[2]=25
        core.ingest(bytes(b),t,OWNER)
    collect(direct="front_suspension",packet_sink=feed)
    d=decision_for(core.state())
    yield "local_directional_and_sensitivity",d,("directional_trial","sensitivity_trial")

    # Previous FP1 actually tested a different pressure. FP2 must reason
    # on the fresh repeated wear evidence, not inherit an edit or its result.
    from test_setup_practice_block_d_095 import weekend_review
    core,d=weekend_review()
    history=d.context["weekend_history"]
    if (d.context["programme"]!="race" or history["cross_session_comparable"]
            or not any(x["confirmed_after"]==23.6 for x in history["prior_experiments"])):
        raise ValueError("Missing verified FP1 history in FP2 practice question")
    yield "fp2_fresh_evidence_after_fp1_trial",d,("sensitivity_trial","controlled_baseline")

    # A separately labelled synthetic fine-phase fixture; the same
    # production planner independently qualifies the measured question.
    from test_setup_practice_block_a_095 import planned_diff_fixture
    core,baseline,_,h=planned_diff_fixture()
    tracker=PracticeCycleTracker()
    if not tracker._start_review(baseline,(h,),core.owner,core.context,core.last_at,"balance"):
        raise ValueError("Planned balance fixture has no legal review")
    review=tracker.pending
    context=practice_question_context(review)
    if context["practice_hypotheses"][0].get("scope")!="planned_balance":
        raise ValueError("Missing measured planned balance scope")
    yield "planned_diff_fine_phase",Decision(review.token,context,()),("sensitivity_trial",)


def analyze_practice_matrix(backend):
    from local_engineer_ai import validate_practice,PracticeAssessment
    rows=[]
    for name,d,statuses in practice_cases():
        start=time.monotonic()
        result=backend.choose(d,timeout=DECISION_TIMEOUT)
        if not isinstance(result,PracticeAssessment):
            raise ValueError("Missing practice v3 assessment")
        validate_practice(result,d.context["practice_hypotheses"])
        if result.status not in statuses:
            raise ValueError("Inadequate practice decision: "+name)
        counts=dict(backend.last_counts)
        if not 0<counts.get("вход",0)<ANALYSIS_CONTEXT-128 or not 0<counts.get("выход",0)<=128:
            raise ValueError("Incomplete practice context or response")
        row=dict(case=name,status=result.status,parameter=result.parameter,
                 direction=result.direction,hypothesis=result.hypothesis_id,
                 ms=round((time.monotonic()-start)*1000),tokens=counts,
                 runtime_ms=dict(backend.last_timing))
        rows.append(row)
        print("ARE_PRACTICE_V3_CASE "+json.dumps(row,ensure_ascii=True),flush=True)
    if len(rows)!=5:
        raise RuntimeError("Incomplete practice v3 qualification")
    print("ARE_PRACTICE_V3_MATRIX_PASS",flush=True)
    return rows


def qualify_practice_closed_loop(backend,parameter=None):
    """A real model chooses a trial which a SYNTHETIC driver then performs.

    No owner recording, no game writes, no physical sound. Unlike a schema
    smoke test, the chosen step must reach the actual accumulator, garage
    gate, flying promotion, measured result and weekend memory. We execute
    the returned direction, not a predetermined preferred answer.
    """
    sys.path.insert(0,str(ROOT/"tests"))
    from test_setup_practice_block_b_095 import packets,OWNER
    if parameter is not None:
        from are_practice_wire_fixtures import control_packets
        from functools import partial
        packets=partial(control_packets,parameter)
    from live_protocol_090 import LiveAccumulator090
    from live_setup_advisor import LiveSetupCore,decision_for,practice_owner,safe_radio_window
    from production_live_090 import directed_practice
    from engineer_conversation import EngineerConversation
    from verified_facts import VerifiedFact
    from local_engineer_ai import validate_practice
    acc=LiveAccumulator090();core=LiveSetupCore();radio=EngineerConversation()
    core.defer_practice_reviews=True
    promotions=[]
    def feed(**kwargs):
        for raw,t in packets(**kwargs):
            if acc.ingest(raw,t):
                if acc.last_confirmed_setup_change:
                    if raw[6]!=5:raise ValueError("Non-setup promotion")
                    promotions.append(t)
                core.ingest(raw,t,practice_owner(acc.snapshot(t),OWNER[0]),
                            confirmed_setup_change=acc.last_confirmed_setup_change)
    def advise(garage=False):
        state=core.state();t=core.last_at
        a=directed_practice(state,acc.snapshot(t),None,OWNER[0],t).ai_advice
        if a is None:raise ValueError("No eligible driver advice")
        # Controlled safe-window facts, explicitly not physical delivery.
        v=dict(session_type_id=1,flashback_count=0,safety_car=0,speed=0 if garage else 150,
               driver_status=0 if garage else 1,pit_status=0,steer=.03,brake=0,throttle=.5,lap=state.lap)
        owner=state.owner
        facts=tuple(VerifiedFact(k,float(val),"code","LIVE",f"{owner[1]}:0:{owner[3]}",
                   owner[0],t,0.,"native-event-counter" if k=="flashback_count" else "packet")
                   for k,val in v.items())
        if not safe_radio_window(replace(state,advice=a),facts,t):
            raise ValueError("No controlled radio window")
        if not radio.entries:radio.update(facts,now=t-10.)
        radio.update(facts,now=t)
        if radio.setup_check(a,now=t,validator=lambda:True) is None:
            raise ValueError("Conversation rejected stage")
        return a

    feed()
    review=core.current_practice_review(core.last_at)
    if parameter is not None:
        # Isolate one objectively qualified question on each synthetic
        # fixture. The production priority/competition remains independently
        # tested by the original untargeted case. No fabricated hypotheses.
        from setup_diagnostics import practice_hypotheses
        baseline=tuple(core.collector.laps[-3:])
        h=next((h for h in practice_hypotheses(baseline) if h.parameter==parameter),None)
        if h is None:
            raise ValueError("No independently generated question: "+parameter)
        tracker=core.practice_cycle
        tracker.cancel_review()
        if not tracker._start_review(baseline,(h,),core.owner,core.context,core.last_at,"balance"):
            raise ValueError("No admissible review: "+parameter)
        review=core.current_practice_review(core.last_at)
    d=decision_for(core.state())
    if review is None or d is None or d.token!=review.token:
        raise ValueError("No current production review")
    start=time.monotonic()
    selected=validate_practice(backend.choose(d,timeout=DECISION_TIMEOUT),d.context["practice_hypotheses"])
    latency=round((time.monotonic()-start)*1000)
    allowed=("front_left_pressure","front_camber") if parameter is None else (parameter,)
    if selected.status not in ("sensitivity_trial","directional_trial") or selected.parameter not in allowed:
        raise ValueError("No admissible experiment selected on clean fixture: "+str(parameter))
    if not core.practice_cycle.resolve_review(review,selected,core.last_at):
        raise ValueError("Model result not committed")
    core.sync_practice_memory()
    plan=core.practice_cycle.plan;probe=plan.probe
    if plan.stage!="box" or "вернись в боксы" not in advise().text:
        raise ValueError("No experiment invitation")
    for i in range(10):feed(offset=31.+i*1.5,garage=True)
    parked=advise(True)
    if (f"было {probe.before:g}" not in parked.text or f"попробуй {probe.after:g}" not in parked.text
            or "На первом зачётном круге" not in parked.text):
        raise ValueError("No exact garage instruction with resource preparation")
    edit=({"value":probe.after} if parameter is not None else
          {"pressure":probe.after} if selected.parameter=="front_left_pressure" else {"front_camber":probe.after})
    feed(offset=46.,garage=True,**edit)
    if promotions or not acc.snapshot(core.last_at).setup_pending:
        raise ValueError("Garage-only edit was not provisional")
    feed(offset=47.5,lap_offset=5,laps=4,**({"variant":True} if parameter else {"wear_rate":.065}),**edit)
    plan=core.practice_cycle.plan
    from setup_telemetry import FIELDS
    expected=("keep_for_check" if parameter is None or parameter in FIELDS[16:]
              or parameter.endswith("_camber") or parameter=="front_suspension"
              else "revert_for_check" if parameter=="rear_suspension" else "inconclusive")
    if (len(promotions)!=1 or plan.stage!="result" or not plan.confirmed
            or plan.outcome!=expected or plan.variant_id==plan.baseline[0].setup_id):
        raise ValueError(f"Selected experiment did not reach measured synthetic result: {parameter}, promotions={len(promotions)}, stage={plan.stage}, outcome={plan.outcome}, expected={expected}, detail={plan.result}")
    report=advise()
    from setup_knowledge import CONTROLS
    if report.kind!="result" or CONTROLS[selected.parameter].title.lower() not in report.text.lower():
        raise ValueError("No measured result in conversation: "+str(parameter))
    if len([e for e in radio.entries if e.code=="SETUP_CHECK"])!=3:
        raise ValueError("Unexpected number of closed-loop messages")
    if not any(e.status=="result" and e.parameter==selected.parameter and e.confirmed_after==probe.after
               and e.outcome==plan.outcome for e in core.memory.experiments):
        raise ValueError("Missing confirmed measured result in weekend memory")
    stages=["box","garage","confirmed","result","weekend_memory"]
    if plan.outcome in ("inconclusive","revert_for_check"):
        if plan.rollback_status!="requested":
            raise ValueError("Missing rollback request")
        start=core.last_at+1.5
        for i in range(10):feed(offset=start+i*1.5,garage=True,garage_lap=11,**edit)
        rollback=advise(True)
        if ":rollback_garage:" not in rollback.code or f"{probe.before:g}" not in rollback.text:
            raise ValueError("Missing exact original-value instruction")
        feed(offset=start+15.,garage=True,garage_lap=11,value=probe.before)
        if len(promotions)!=1 or core.practice_cycle.plan.rollback_status!="requested":
            raise ValueError("Garage-only restoration falsely confirmed")
        feed(offset=start+16.5,lap_offset=10,laps=1,value=probe.before)
        if len(promotions)!=2 or core.practice_cycle.plan.rollback_status!="restored":
            raise ValueError("Restoration not confirmed by flying promotion")
        confirmed=advise()
        if ":rollback_restored" not in confirmed.code or not any(e.status=="result" and
                e.parameter==selected.parameter and e.rollback_status=="restored" for e in core.memory.experiments):
            raise ValueError("Restoration missing from radio or memory")
        stages+=["rollback_garage","rollback_confirmed","rollback_memory"]
    row=dict(case="synthetic_driver_executes_model_step",parameter=selected.parameter,
        direction=selected.direction,before=probe.before,after=probe.after,
        result=plan.outcome,latency_ms=latency,actual_model=isinstance(backend,ManagedBackend),
        physical_driver=False,physical_audio=False,stages=stages)
    print("ARE_PRACTICE_CLOSED_LOOP_PASS "+json.dumps(row,ensure_ascii=True),flush=True)
    return row


def main():
    # Preserve the original qualification exception on legacy Windows consoles.
    sys.stdout.reconfigure(errors="backslashreplace")
    parser=argparse.ArgumentParser()
    parser.add_argument("--cache",required=True,type=Path)
    args=parser.parse_args()
    if sys.platform!="win32":
        raise RuntimeError("Windows source qualification required")
    cache=args.cache.resolve()
    cancel=Event()
    last=None
    def notify(stage,done,total):
        nonlocal last
        current=(stage, int(done*10/total) if total else None)
        if current!=last:
            print("AI component",stage,done,total,flush=True)
            last=current
    exe,models=provision(cache,cancel,notify)
    print("Verified pinned Ollama",RUNTIME_SHA,"and Qwen3",MODEL_SHA,flush=True)
    # Scan the downloaded archive, all extracted executable/DLL files and the
    # model data before running any upstream executable. No AV exclusions.
    subprocess.run(["pwsh","-NoProfile","-File",str(ROOT/"ci/scan_defender.ps1"),
                    "-ScanPath",str(cache)],check=True)
    log=cache/"qualification-server.log"
    with log.open("wb") as output:
        def spawn(command,**kwargs):
            kwargs.update(stdout=output,stderr=subprocess.STDOUT)
            return subprocess.Popen(command,**kwargs)
        backend=ManagedBackend(cache,spawn=spawn)
        try:
            # Provision verifies the exact same sources again after antivirus.
            status=backend.model_status()
            if status!="installed":
                raise RuntimeError("Managed runtime did not recognize pinned model: "+status)
            warmup_begin=time.monotonic()
            backend.warmup()
            print("ARE_MODEL_WARMUP_MS",round((time.monotonic()-warmup_begin)*1000),flush=True)
            # Hosted CPU smoke verifies the actual new structured API;
            # smoke is not a benchmark of the provisional production budget.
            decision=Decision(("qualification",),{"stage":1,"focus":"balance","measured_laps":[
                {"lap":2,"lap_time_ms":81990,"coverage":.8,"exclusions":["traffic_near"],"fuel_used_kg":1.1},
                {"lap":3,"lap_time_ms":83000,"coverage":.9,"exclusions":[],"fuel_used_kg":1.05}]},(
                {"index":0,"code":"progress:2:pace","radio":"Разброс измеренного темпа — 1.01 сек."},
                {"index":1,"code":"progress:2:fuel","radio":"Измеренный расход — 1.08 кг на круг."}))
            selected=backend.choose(decision,timeout=DECISION_TIMEOUT)
            if (not isinstance(selected,Assessment) or selected.index not in (0,1)
                    or selected.check not in permitted_checks(decision.choices[selected.index]["code"])):
                raise RuntimeError("Unexpected structured model response")
            print("ARE_STRUCTURED_PRACTICE_ASSESSMENT_PASS",flush=True)
            analyze_matrix(backend)
            print("ARE_ENGINEERING_ASSESSMENT_PASS",flush=True)
            analyze_practice_matrix(backend)
            qualify_practice_closed_loop(backend)
            from setup_telemetry import FIELDS
            matrix=[qualify_practice_closed_loop(backend,parameter) for parameter in FIELDS]
            if {row["parameter"] for row in matrix}!=set(FIELDS):
                raise RuntimeError("Incomplete 20-control closed-loop qualification")
            print("ARE_PRACTICE_CLOSED_LOOP_MATRIX_PASS "+json.dumps(dict(cases=len(matrix),
                actual_model=all(row["actual_model"] for row in matrix),physical_driver=False,
                physical_audio=False),ensure_ascii=True),flush=True)
            print("ARE_MANAGED_AI_COMPONENT_PASS",flush=True)
        except BaseException:
            output.flush()
            try:
                with log.open("rb") as read:
                    read.seek(max(0,log.stat().st_size-12000))
                    print(read.read().decode("utf-8","replace"),flush=True)
            except OSError:
                pass
            raise
        finally:
            backend.close()
    # No runtime, model or logs are uploaded/distributed by this workflow.


if __name__=="__main__":
    main()
