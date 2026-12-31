"""Post-Candidate 39: Qwen v3 chooses the actual owned practice experiment."""
from dataclasses import replace
import json
from threading import Event
import time
import unittest
from unittest.mock import patch

from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

from live_protocol_090 import LiveAccumulator090
from live_setup_advisor import LiveSetupCore, LiveSetupWorker, decision_for, practice_owner
from live_setup_evaluation import PracticeCycleTracker, practice_review_current
from local_engineer_ai import OllamaBackend, MODEL, LocalDecisionWorker, Assessment
from local_engineer_ai import parse_practice, validate_practice, practice_schema
from production_live_090 import directed_practice
from test_setup_practice_block_b_095 import packets, drive, snapshot, OWNER
from test_setup_local_ai_095 import Backend, until


def answer(h="P0",action="probe",direction="decrease",lead=1,**extra):
    return json.dumps(dict(review=f"{h}_{direction if action=='probe' else action}_A0",lead=lead,**extra))


def review_fixture():
    core=LiveSetupCore()
    core.defer_practice_reviews=True
    drive(core)
    return core,decision_for(core.state())


def model_response(content):
    return dict(model=MODEL,done=True,done_reason="stop",
                message=dict(role="assistant",content=content),
                prompt_eval_count=1800,eval_count=35)


class PracticeBlockC(unittest.TestCase):
    def test_all_twenty_wire_cycles_with_validated_test_double(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from ci.qualify_ai_component_095 import qualify_practice_closed_loop
        from setup_telemetry import FIELDS
        class Selected:
            def choose(self,d,**kwargs):
                q=d.context["practice_hypotheses"]
                return parse_practice(answer(q[0]["id"],direction=q[0]["directions"][0]),q)
        results=[]
        for parameter in FIELDS:
            with self.subTest(parameter=parameter),redirect_stdout(StringIO()):
                r=qualify_practice_closed_loop(Selected(),parameter)
                self.assertFalse(r["actual_model"])
                self.assertFalse(r["physical_driver"])
                self.assertFalse(r["physical_audio"])
                self.assertEqual(r["parameter"],parameter)
                self.assertIn("weekend_memory",r["stages"])
                if r["result"] in ("inconclusive","revert_for_check"):
                    self.assertIn("rollback_memory",r["stages"])
                results.append(r)
        self.assertEqual({r["parameter"] for r in results},set(FIELDS))

    def test_ai_qualification_harness_executes_actual_selected_step_with_test_double(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from ci.qualify_ai_component_095 import qualify_practice_closed_loop,practice_cases
        class Selected:
            def __init__(self,parameter,direction):
                self.parameter,self.direction=parameter,direction
            def choose(self,d,**kwargs):
                q=d.context["practice_hypotheses"]
                h=next(x for x in q if x["parameter"]==self.parameter)
                return parse_practice(answer(h["id"],direction=self.direction),q)
        for parameter,direction in (("front_left_pressure","increase"),
                                    ("front_left_pressure","decrease"),("front_camber","increase")):
            with self.subTest(parameter=parameter,direction=direction),redirect_stdout(StringIO()):
                r=qualify_practice_closed_loop(Selected(parameter,direction))
                self.assertFalse(r["actual_model"])
                self.assertFalse(r["physical_driver"])
                self.assertEqual(r["parameter"],parameter)
                self.assertEqual(r["direction"],direction)
                self.assertEqual(r["result"],"keep_for_check")
        case=next(d for name,d,_ in practice_cases() if name=="planned_diff_fine_phase")
        q=case.context["practice_hypotheses"]
        self.assertEqual(q[0]["scope"],"planned_balance")
        self.assertEqual(q[0]["fine_support"],(26,27))
        self.assertTrue(all(e["metrics"]["gear"]==4 and e["metrics"]["throttle_after"]==.8 for e in q[0]["evidence"]))
        self.assertEqual(parse_practice(answer(direction="decrease"),q).status,"sensitivity_trial")

    def test_wire_selects_competing_control_and_strictly_binds_evidence(self):
        core,d=review_fixture()
        q=d.context["practice_hypotheses"]
        self.assertEqual([x["parameter"] for x in q],
                         ["front_left_pressure","front_camber"])
        self.assertEqual(len(d.context["setup"]),20)
        self.assertEqual(len(d.context["measured_laps"]),3)
        self.assertEqual(len(q[0]["evidence"]),3)
        backend=OllamaBackend()
        with patch.object(backend,"_request",return_value=model_response(answer("P1",direction="increase"))) as request:
            row=backend.choose(replace(d,token=("PRIVATE_TOKEN",),context=dict(d.context,owner="PRIVATE_OWNER")))
        payload=request.call_args.args[1]
        self.assertNotIn("PRIVATE_OWNER",str(payload))
        self.assertNotIn("PRIVATE_TOKEN",str(payload))
        self.assertEqual(payload["format"],practice_schema(q))
        self.assertEqual(row.parameter,"front_camber")
        self.assertEqual(row.evidence_ids,("P1E1","P1E0","P1E2"))
        self.assertTrue(core.practice_cycle.resolve_review(core.practice_cycle.pending,row,core.last_at))
        p=core.practice_cycle.plan
        self.assertEqual(p.hypothesis.parameter,"front_camber")
        self.assertIn("practice_model_v3",p.review_evidence)
        self.assertIn("lead:P1E1",p.review_evidence)
        self.assertNotEqual(p.probe.before,p.probe.after)

    def test_exploratory_pressure_traffic_is_bounded_by_model_contract(self):
        from setup_diagnostics import practice_hypotheses
        from setup_traffic import NEAR
        from local_engineer_ai import practice_question_context
        core,_=review_fixture()
        review=core.practice_cycle.pending
        near=tuple(replace(l,exclusions=("traffic_near","controls_unknown"),
            traffic_bins=tuple((i,NEAR) for i,_ in l.traffic_bins),
            game_completed=True,game_valid=True) for l in review.baseline)
        tracker=PracticeCycleTracker()
        self.assertTrue(tracker._start_review(near,practice_hypotheses(near),review.owner,review.context,core.last_at,"balance"))
        q=practice_question_context(tracker.pending)["practice_hypotheses"]
        self.assertEqual(q[0]["scope"],"exploratory_wear_traffic")
        row=parse_practice(answer(),q)
        self.assertEqual(row.parameter,"front_left_pressure")
        self.assertEqual(row.status,"sensitivity_trial")
        self.assertTrue(tracker.resolve_review(tracker.pending,row,core.last_at))
        self.assertEqual(tracker.plan.stage,"box")
        for corrupt in (dict(q[0],scope=None),dict(q[0],parameter="rear_wing"),
                        dict(q[0],status="directional",qualified_direction="decrease")):
            with self.assertRaises(ValueError):
                practice_schema((corrupt,*q[1:]))

    def test_rejects_cross_hypothesis_unavailable_direction_invented_target_and_evidence(self):
        _,d=review_fixture()
        q=d.context["practice_hypotheses"]
        for invalid in (
            answer("P1",direction="decrease"),answer("P9"),
            answer().replace("decrease","baseline_none"),answer(lead=True),
            answer(lead=3),answer(target=23.1),
            answer().replace("P0_decrease_A0","P0_decrease_A9"),
            answer().replace('"lead": 1','"lead": 1, "lead": 2'),
        ):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                parse_practice(invalid,q)
        row=parse_practice(answer(),q)
        with self.assertRaises(ValueError):
            validate_practice(replace(row,evidence_ids=("P0E0","P1E1","P0E2")),q)
        with self.assertRaises(ValueError):
            validate_practice(replace(row,parameter="rear_wing"),q)
        for changes in ({"done":False},{"done_reason":"length"},{"prompt_eval_count":4095},{"eval_count":0}):
            backend=OllamaBackend()
            with patch.object(backend,"_request",return_value=dict(model_response(answer()),**changes)):
                with self.assertRaises(ValueError):
                    backend.choose(d)

    def test_model_controls_baseline_refusal_and_distinct_fallback(self):
        for action,direction,result in (("baseline","none","baseline"),
                                         ("insufficient","none","result"),
                                         ("fallback","none","box")):
            core,d=review_fixture()
            pending=core.practice_cycle.pending
            if action=="fallback":
                self.assertTrue(core.practice_cycle.resolve_review(pending,None,core.last_at,fallback=True))
            else:
                row=parse_practice(answer(action=action,direction=direction),d.context["practice_hypotheses"])
                self.assertTrue(core.practice_cycle.resolve_review(pending,row,core.last_at))
            p=core.practice_cycle.plan
            self.assertEqual(p.stage,result)
            self.assertIsNone(core.practice_cycle.pending)
            self.assertFalse(core.practice_cycle.resolve_review(pending,None,core.last_at,fallback=True))
            if action=="fallback":
                self.assertIn("practice_rule_fallback",p.review_evidence)
                self.assertEqual(p.probe.after,23.6)
            else:
                self.assertIsNone(p.probe)
                self.assertIn("practice_model_v3",p.review_evidence)
                if action=="insufficient":
                    self.assertEqual(p.outcome,"not_tested")
                    self.assertEqual(core.practice_cycle.results[-1].review_evidence,p.review_evidence)

    def test_actual_accumulator_model_direction_garage_and_measured_result(self):
        core=LiveSetupCore(); core.defer_practice_reviews=True
        accum=LiveAccumulator090()
        promotions=[]
        def feed(**kwargs):
            for raw,t in packets(**kwargs):
                accepted=accum.ingest(raw,t)
                if accum.last_confirmed_setup_change:
                    promotions.append(t)
                if accepted:
                    core.ingest(raw,t,practice_owner(accum.snapshot(t),OWNER[0]),
                                confirmed_setup_change=accum.last_confirmed_setup_change)
        feed()
        review=core.current_practice_review(core.last_at)
        self.assertIsNotNone(review)
        d=decision_for(core.state())
        backend=OllamaBackend()
        with patch.object(backend,"_request",return_value=model_response(answer())):
            assessment=backend.choose(d)
        self.assertIsNone(core.practice_cycle.plan)
        self.assertTrue(core.practice_cycle.resolve_review(review,assessment,core.last_at))
        p=core.practice_cycle.plan
        self.assertEqual((p.probe.before,p.probe.after),(23.5,23.4))
        advice=directed_practice(core.state(),accum.snapshot(core.last_at),None,OWNER[0],core.last_at).ai_advice
        self.assertIn("вернись в боксы",advice.text)
        self.assertNotIn("23.4",advice.text)
        self.assertIn("practice_model_v3",advice.evidence)
        for i in range(10):
            feed(offset=31.+i*1.5,garage=True)
        advice=directed_practice(core.state(),accum.snapshot(core.last_at),None,OWNER[0],core.last_at).ai_advice
        self.assertIn("попробуй 23.4",advice.text)
        feed(offset=46.,garage=True,pressure=23.4)
        self.assertFalse(promotions)
        feed(offset=47.5,lap_offset=5,pressure=23.4,wear_rate=.065,laps=4)
        self.assertEqual(len(promotions),1)
        p=core.practice_cycle.plan
        self.assertEqual(p.outcome,"keep_for_check",p.result)
        self.assertEqual(len(p.source_ranges),6)
        self.assertIn("practice_model_v3",core.practice_cycle.results[-1].review_evidence)

    def test_stale_review_cannot_commit(self):
        core,d=review_fixture()
        review=core.current_practice_review(core.last_at)
        row=parse_practice(answer(),d.context["practice_hypotheses"])
        l=review.baseline[0]
        args=(review,core.owner,core.setup_id,core.setup_aux,core.context,
              core.collector.environment,core.collector.team_id,core.lap,core.last_at)
        self.assertTrue(practice_review_current(*args))
        for pos,val in ((1,("different",*core.owner[1:])),(2,"other"),(3,(99,99)),
                        (4,dict(core.context,weather=99)),(5,(99,99,*l.conditions.environment[2:])),
                        (6,99),(7,core.lap+6),(8,core.last_at+361)):
            x=list(args);x[pos]=val
            self.assertFalse(practice_review_current(*x),pos)
        core.rewind((*OWNER[:3],OWNER[3]+1),core.last_game-1)
        self.assertFalse(core.practice_cycle.resolve_review(review,row,core.last_at))
        self.assertIsNone(core.practice_cycle.plan)

    def test_threaded_worker_waits_for_model_then_commits_on_packet_thread(self):
        class ControlledBackend(Backend):
            def choose(self,d,**kw):
                if not d.context.get("practice_hypotheses"):
                    return Assessment(0,"none")
                self.requests.append(d)
                self.started.set()
                if not self.gate.wait(5):
                    raise ValueError("fixture timeout")
                return parse_practice(answer(),d.context["practice_hypotheses"])
        gate=Event()
        backend=ControlledBackend(gate=gate)
        ai=LocalDecisionWorker(backend=backend,cooldown=0)
        worker=LiveSetupWorker(ai=ai,capacity=6000)
        self.addCleanup(worker.close)
        self.addCleanup(gate.set)
        self.assertTrue(until(lambda:ai.status[1]=="ready",5))
        base=time.monotonic()
        last=base
        for raw,t in packets():
            last=base+t
            worker.offer(raw,last,OWNER)
        self.assertTrue(backend.started.wait(10),worker.error)
        pending=until(lambda:worker.latest(last,OWNER) if worker.latest(last,OWNER)
                      and worker.latest(last,OWNER).practice_review else None,5)
        self.assertIsNotNone(pending)
        self.assertIsNone(pending.practice_plan)
        self.assertIsNone(pending.ai_advice)
        self.assertEqual(pending.analysis_disposition,"pending")
        token=backend.requests[-1].token
        gate.set()
        self.assertTrue(until(lambda:ai.resolve(token).assisted,5))
        # UI reads do not commit a model answer.
        self.assertIsNone(worker.latest(last,OWNER).practice_plan)
        for raw,t in packets(offset=31.,garage=True):
            last=base+t
            worker.offer(raw,last,OWNER)
        plan=until(lambda:worker.latest(last,OWNER).practice_plan if worker.latest(last,OWNER) else None,5)
        self.assertIsNotNone(plan,worker.error)
        self.assertEqual(plan.probe.after,23.4)
        self.assertIn("practice_model_v3",plan.review_evidence)
        self.assertEqual(len(backend.requests),1)

    def test_threaded_rejection_fallback_and_owner_change(self):
        for change_owner in (False,True):
            with self.subTest(change_owner=change_owner):
                gate=Event()
                class RejectingBackend(Backend):
                    def choose(self,d,**kw):
                        if not d.context.get("practice_hypotheses"):
                            return Assessment(0,"none")
                        self.requests.append(d)
                        self.started.set()
                        self.gate.wait(5)
                        if change_owner:
                            return parse_practice(answer(),d.context["practice_hypotheses"])
                        raise ValueError("invalid review")
                backend=RejectingBackend(gate=gate)
                ai=LocalDecisionWorker(backend=backend,cooldown=0)
                worker=LiveSetupWorker(ai=ai,capacity=6000)
                try:
                    self.assertTrue(until(lambda:ai.status[1]=="ready",5))
                    base=time.monotonic()
                    for raw,t in packets():
                        worker.offer(raw,base+t,OWNER)
                    self.assertTrue(backend.started.wait(10))
                    token=backend.requests[-1].token
                    owner=("new-profile",*OWNER[1:]) if change_owner else OWNER
                    if change_owner:
                        first,t=next(packets(offset=31.,garage=True))
                        worker.offer(first,base+t,owner)
                    gate.set()
                    if not change_owner:
                        self.assertTrue(until(lambda:ai.decision_phase(token)=="rejected",5))
                    for raw,t in packets(offset=31.5,garage=True):
                        last=base+t
                        worker.offer(raw,last,owner)
                    def current():
                        state=worker.latest(last,owner)
                        return state if state and state.updated_at==last else None
                    state=until(current,5)
                    self.assertIsNotNone(state,worker.error)
                    if change_owner:
                        self.assertIsNone(state.practice_plan)
                        self.assertFalse(ai.resolve(token).assisted)
                    else:
                        self.assertIsNotNone(state.practice_plan)
                        self.assertEqual(state.practice_plan.probe.after,23.6)
                        self.assertIn("practice_rule_fallback",state.practice_plan.review_evidence)
                finally:
                    gate.set()
                    worker.close()
