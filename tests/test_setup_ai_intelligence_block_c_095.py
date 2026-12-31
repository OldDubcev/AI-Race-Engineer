"""C: actual engineering input projection, atomic response, async ownership."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"app"),str(ROOT/"ci")]
from local_engineer_ai import (MODEL,MAX_REQUEST,EngineeringAssessment,LocalDecisionWorker,
    OllamaBackend,Selection,engineering_reviews,engineering_schema,parse_engineering,
    validate_engineering,DECISION_TIMEOUT)
from live_setup_advisor import decision_for,_deep_advice,LiveSetupWorker
from production_live_090 import qualified_live_advice
from setup_recommendation_gate import menu_anchor,qualify_menu
from setup_telemetry import FIELDS
from test_setup_engineering_block_b_095 import collect
from test_setup_live_advisor_095 import OWNER
from test_setup_local_ai_095 import Backend,request,until
from test_setup_recommendation_gate_095 import live
from qualify_ai_component_095 import engineering_cases


class AIIntelligenceC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.laps,core=collect(direct="front_suspension")
        cls.state=core.state()
        cls.decision=decision_for(cls.state)
        cls.hs=cls.decision.context["analysis_hypotheses"]

    def test_atomic_review_binds_hypothesis_alternative_and_experiment(self):
        hs=self.hs
        self.assertGreaterEqual(len(hs),2)
        reviews=engineering_reviews(hs)
        key,row=next((k,v) for k,v in reviews.items() if v.status=="directional_trial")
        result=parse_engineering(json.dumps(dict(review=key,lead=2)),hs)
        self.assertEqual(result.evidence_ids[0],row.evidence_ids[2])
        self.assertEqual(set(result.evidence_ids),set(row.evidence_ids))
        self.assertEqual(result.parameter,row.parameter)
        self.assertEqual(result.direction,row.direction)
        for status in ("inspect","insufficient"):
            k=next(k for k,v in reviews.items() if v.status==status)
            r=parse_engineering(json.dumps(dict(review=k,lead=0)),hs)
            self.assertIsNone(r.parameter)
            self.assertIsNone(r.direction)
            self.assertNotEqual(r.test_id,hs[0]["test_id"])
        for malformed in (dict(review="invented",lead=0),dict(review=key,lead=99),
                dict(review=key,lead=True),dict(review=key,lead=0,direction="increase"),
                dict(hypothesis_id=row.hypothesis_id,status="inspect",direction=row.direction),
                dict(review=key,lead=-1),dict(review=key,lead=[])):
            with self.subTest(malformed=malformed),self.assertRaises(ValueError):
                parse_engineering(json.dumps(malformed),hs)
        with self.assertRaises(ValueError):
            parse_engineering('{"review":"'+key+'","lead":0,"lead":1}',hs)
        with self.assertRaises(ValueError):
            validate_engineering(replace(row,status="inspect",direction=None),hs)
        other=next(h for h in hs if h["id"]!=row.hypothesis_id)
        with self.assertRaises(ValueError):
            validate_engineering(replace(row,evidence_ids=(row.evidence_ids[0],other["evidence"][0]["id"])),hs)
        original=next(h for h in hs if h["id"]==row.hypothesis_id)
        contaminated=dict(original,evidence=tuple(dict(e,traffic="near") for e in original["evidence"]))
        self.assertFalse(any(v.status=="directional_trial" for v in engineering_reviews((contaminated,)).values()))
        with self.assertRaises(ValueError):
            validate_engineering(row,(contaminated,))

    def test_all_twenty_production_decoded_contexts_and_negative_cases(self):
        backend=OllamaBackend()
        cases=list(engineering_cases())
        self.assertEqual(len(cases),26)
        self.assertEqual({name for name,_,_,_ in cases[:20]},set(FIELDS))
        for name,d,expected,statuses in cases:
            with self.subTest(name=name):
                hs=d.context["analysis_hypotheses"]
                reviews=engineering_reviews(hs)
                key=next(k for k,v in reviews.items() if v.status in statuses
                    and (expected is None or (v.parameter,v.direction)==expected)
                    and (name!="qualified_vs_traffic" or v.hypothesis_id=="H1"))
                response={"model":MODEL,"done":True,"done_reason":"stop",
                          "message":{"role":"assistant","content":json.dumps({"review":key,"lead":0})}}
                with patch.object(backend,"_request",return_value=response) as req:
                    r=backend.choose(d)
                    self.assertIsInstance(r,EngineeringAssessment)
                    body=req.call_args.args[1]
                    prompt=json.loads(body["messages"][1]["content"])["programme"]
                    self.assertNotIn("setup_identity",prompt)
                    self.assertNotIn("radio",json.dumps(prompt))
                    self.assertNotIn("recording_id",json.dumps(prompt))
                    self.assertEqual(body["format"]["required"],["review","lead"])
                    self.assertLess(len(json.dumps(body,ensure_ascii=False).encode()),MAX_REQUEST)
                    if expected:
                        self.assertEqual((r.parameter,r.direction),expected)
                        found=next(h for h in prompt["analysis_hypotheses"] if h["id"]==r.hypothesis_id)
                        self.assertTrue(found["ab"]["recurrence_confirmed"])
                        self.assertEqual(found["ab"]["paired_laps"],3)
                    elif name in ("traffic","mixed_guard","unknown_sensor","two_laps"):
                        self.assertFalse(any(v.status=="directional_trial" for v in reviews.values()))

    def test_inspection_abstention_and_approved_alternative_control_numeric_gate(self):
        state=self.state;d=self.decision
        rows=engineering_reviews(self.hs)
        # Prefer a real candidate different from the first deterministic trial.
        alternatives=[v for v in rows.values() if v.status=="directional_trial" and v.hypothesis_id=="H1"]
        self.assertTrue(alternatives)
        selected=alternatives[0]
        reviewed=_deep_advice(state,Selection(assisted=True,analysis=selected),d)
        self.assertEqual(reviewed.analysis_disposition,"directional_trial")
        c=reviewed.selected_trial.candidate
        self.assertEqual(c.parameter,selected.parameter)
        self.assertNotEqual(c.parameter,state.trial_options[0].parameter)
        snap=live(c,setup=dict(zip(FIELDS,self.laps[-1].conditions.setup_values)),
                  track=c.temperatures[0],air=c.temperatures[2])
        snap.session_uid=OWNER[1];snap.generation=OWNER[3]
        snap.data["weekend"].update(session_uid=OWNER[1],session_link=c.session_link,
                                    session_type=self.laps[-1].context[9])
        snap.data["setup_metadata"].update(session_uid=OWNER[1],
            engine_braking_percent=c.auxiliary_setup[0],ballast=c.auxiliary_setup[1])
        now=state.updated_at
        kw=dict(profile_id=OWNER[0],received_at=now,now=now,simulation=False)
        anchor=menu_anchor(snap,**kw)
        scope=qualify_menu(snap,anchor=anchor,revision="synthetic",confirmed=True,
            rows={x.parameter:("0","100","1") for x in state.trial_options if x.candidate},**kw)
        self.assertIsNotNone(scope)
        actual=qualified_live_advice(reviewed,snap,scope,OWNER[0],now)
        self.assertIn(":garage:"+c.parameter+":",actual.ai_advice.code)
        self.assertIn("local_ai_analysis",actual.ai_advice.evidence)
        self.assertEqual(actual.advice,state.advice)
        for status in ("inspect","insufficient"):
            row=next(v for v in rows.values() if v.status==status)
            r=_deep_advice(state,Selection(assisted=True,analysis=row),d)
            self.assertEqual(r.analysis_disposition,status)
            self.assertIsNone(r.selected_trial)
            self.assertEqual(qualified_live_advice(r,snap,scope,OWNER[0],now),r)
            self.assertEqual(r.advice,state.advice)
        pending=replace(state,analysis_disposition="pending")
        self.assertEqual(qualified_live_advice(pending,snap,scope,OWNER[0],now),pending)
        # An H1 answer cannot be applied to a new H0-only evidence set.
        changed=replace(state,trial_options=state.trial_options[:1])
        stale=_deep_advice(changed,Selection(assisted=True,analysis=selected),d)
        self.assertIsNone(stale.selected_trial)

    def test_latest_queue_wait_does_not_consume_inference_budget(self):
        clock=[100.]
        first_gate=Event();second_gate=Event()
        class QueueBackend(Backend):
            def choose(self,decision,*,timeout=DECISION_TIMEOUT):
                self.requests.append((decision.token,timeout))
                self.started.set()
                if len(self.requests)==1:
                    first_gate.wait(2)
                else:
                    second_gate.wait(2)
                return 1
        backend=QueueBackend()
        ai=LocalDecisionWorker(backend=backend,cooldown=0,wait=10.,clock=lambda:clock[0])
        self.addCleanup(ai.close);self.addCleanup(first_gate.set);self.addCleanup(second_gate.set)
        ai.prepare(OWNER)
        self.assertTrue(until(lambda:ai.status[1]=="ready"))
        a,b,c=(request((k,)) for k in ("old","superseded","current"))
        ai.offer(a)
        self.assertTrue(backend.started.wait(1))
        clock[0]=101.;ai.offer(b)
        clock[0]=102.;ai.offer(c)
        clock[0]=140.
        self.assertTrue(ai.resolve(c.token).pending)
        self.assertEqual(ai.decision_phase(c.token),"queued")
        first_gate.set()
        self.assertTrue(until(lambda:len(backend.requests)==2))
        self.assertEqual(backend.requests[1],(c.token,10.))
        self.assertEqual(ai.decision_phase(c.token),"running")
        clock[0]=143.
        second_gate.set()
        self.assertTrue(until(lambda:ai.resolve(c.token).assisted))
        self.assertFalse(ai.resolve(a.token).assisted)
        self.assertFalse(ai.resolve(b.token).assisted)
        self.assertIn("заменено в очереди: 1",ai.activity)
        self.assertIn("Отозвано: 1",ai.activity)
        self.assertIn("38000 мс",ai.activity)

    def test_deep_only_worker_acceptance_and_rejection(self):
        d=self.decision
        self.assertEqual(d.choices,()) # no prepared phrases in real deep request
        r=next(v for v in engineering_reviews(self.hs).values() if v.status=="directional_trial")
        backend=Backend(choice=r)
        worker=LocalDecisionWorker(backend=backend,cooldown=0)
        self.addCleanup(worker.close);worker.prepare(OWNER)
        self.assertTrue(until(lambda:worker.status[1]=="ready"))
        self.assertTrue(worker.offer(d))
        self.assertTrue(until(lambda:worker.resolve(d.token).assisted))
        self.assertIn("пробы 1",worker.activity)
        backend.choice=replace(r,direction="invented")
        bad=replace(d,token=("bad",))
        worker.offer(bad)
        self.assertTrue(until(lambda:worker.decision_phase(bad.token)=="rejected"))
        self.assertFalse(worker.resolve(bad.token).assisted)
        self.assertIn("отклонено: 1",worker.activity)


if __name__=="__main__":
    unittest.main()
