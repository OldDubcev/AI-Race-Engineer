"""Deterministic local-AI contract, deadlines, isolation and real UDP projection."""
from dataclasses import replace
import json
from pathlib import Path
from threading import Event
import sys
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from local_engineer_ai import (MODEL, MODEL_DIGEST_PREFIX, MODEL_DIGEST, OllamaBackend,
                               Decision, LocalDecisionWorker, Selection, parse_choice, Assessment,
                               parse_assessment, DECISION_TIMEOUT, WAIT_SECONDS)
from live_setup_advisor import LiveSetupCore, LiveSetupWorker, decision_for
from test_setup_live_advisor_095 import stream, OWNER
from test_setup_recommendation_gate_095 import evidence
from test_weekend_engineering import session
from weekend_engineering import decode_weekend


def until(fn,timeout=2):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        value=fn()
        if value:
            return value
        time.sleep(.005)
    return fn()


def request(token=("private-profile","private-session",1)):
    return Decision(token,{"stage":2,"focus":"race"},(
        {"index":0,"code":"rear_wear","radio":"Проверим шины."},
        {"index":1,"code":"steering_response","radio":"Проверим управляемость."}))


class Backend:
    def __init__(self,*,choice=1,available="installed",gate=None):
        self.choice=choice
        self.available=available
        self.gate=gate
        self.started=Event()
        self.finished=Event()
        self.requests=[]
        self.warmed=0

    def model_status(self):
        return self.available

    def warmup(self):
        self.warmed+=1

    def choose(self,decision,*,timeout=DECISION_TIMEOUT):
        self.requests.append(decision)
        self.started.set()
        if self.gate is not None:
            self.gate.wait(2)
        self.finished.set()
        return self.choice


class LocalAI095Tests(unittest.TestCase):
    def ready(self,backend,**kw):
        worker=LocalDecisionWorker(backend=backend,cooldown=0,**kw)
        self.addCleanup(worker.close)
        worker.prepare(OWNER)
        self.assertTrue(until(lambda:worker.status[1]=="ready"))
        return worker

    def test_preload_before_telemetry_and_survives_rewind(self):
        class SlowWarmup(Backend):
            def warmup(self):
                self.warmed+=1
                self.started.set()
                self.gate.wait(1)
        gate=Event()
        backend=SlowWarmup(gate=gate)
        worker=LocalDecisionWorker(backend=backend)
        self.addCleanup(worker.close)
        self.addCleanup(gate.set)
        self.assertTrue(backend.started.wait(1))  # no owner, lap or decision yet
        self.assertEqual(worker.status[1],"loading")
        worker.prepare(OWNER)
        worker.prepare(None)
        worker.prepare(OWNER[:3]+(2,))
        gate.set()
        self.assertTrue(until(lambda:worker.status[1]=="ready"))
        self.assertEqual(backend.warmed,1)
        self.assertEqual(backend.requests,[])
        worker.offer(request())
        self.assertTrue(until(lambda:worker.resolve(request().token).assisted))

    def test_schema_cannot_add_unverified_radio_or_settings(self):
        self.assertEqual(parse_choice('{"choice":1}',2),1)
        for invalid in ('{"choice":true}','{"choice":2}','{"choice":-1}',
                        '{"choice":1,"text":"change wing"}','{"choice":"1"}','[]','not json'):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                parse_choice(invalid,2)

    def test_exact_model_and_local_http_contract(self):
        backend=OllamaBackend()
        tag={"name":MODEL,"digest":MODEL_DIGEST,"size":2500000000}
        with patch.object(backend,"_request",return_value={"models":[tag]}) as req:
            self.assertEqual(backend.model_status(),"installed")
            req.assert_called_once_with("/api/tags",timeout=1.)
        for bad in (dict(tag,digest="a"*64),dict(tag,digest=MODEL_DIGEST_PREFIX+"0"*52),dict(tag,size=100),dict(tag,name="qwen3:cloud")):
            with patch.object(backend,"_request",return_value={"models":[bad]}):
                self.assertIn(backend.model_status(),("model_mismatch","model_missing"))

        response={"model":MODEL,"done":True,"done_reason":"stop",
                  "load_duration":123000000,"prompt_eval_duration":18340000000,"eval_duration":2190000000,
                  "message":{"role":"assistant","content":'{"choice":1}'}}
        http=Mock()
        http.getresponse.return_value.status=200
        http.getresponse.return_value.read.return_value=json.dumps(response).encode()
        with patch("local_engineer_ai.http.client.HTTPConnection",return_value=http) as connection:
            self.assertEqual(backend.choose(request()),1)
            self.assertEqual(dict(backend.last_timing),{"загрузка":123,"контекст":18340,"генерация":2190})
            connection.assert_called_once_with("127.0.0.1",11434,timeout=DECISION_TIMEOUT)
            args,kwargs=http.request.call_args
            self.assertEqual(args,("POST","/api/chat"))
            payload=json.loads(kwargs["body"])
            self.assertFalse(payload["stream"])
            self.assertFalse(payload["think"])
            self.assertEqual(payload["options"]["num_ctx"],2048)
            self.assertEqual(payload["format"]["properties"]["choice"]["enum"],[0,1])
            self.assertNotIn("private-profile",kwargs["body"].decode())
            self.assertNotIn("private-session",kwargs["body"].decode())
            http.close.assert_called_once()
        with patch.object(backend,"_request",return_value=dict(response,model="other")):
            with self.assertRaises(ValueError):
                backend.choose(request())

    def test_candidate_latency_and_timeout_do_not_disable_engine(self):
        clock=[100.]
        class MeasuredBackend(Backend):
            def choose(self,decision,*,timeout=DECISION_TIMEOUT):
                clock[0]+=2.062
                if self.choice is None:
                    raise TimeoutError()
                return self.choice
        backend=MeasuredBackend()
        worker=self.ready(backend,clock=lambda:clock[0])
        first=request()
        worker.offer(first)
        self.assertTrue(until(lambda:worker.resolve(first.token).assisted))
        self.assertEqual(worker.status, (True,"ready",2062))
        backend.choice=None
        second=request(("timeout",))
        worker.offer(second)
        self.assertTrue(until(lambda:"Таймауты: 1" in worker.activity))
        self.assertEqual(worker.status[1],"ready")
        self.assertEqual(worker.resolve(second.token),Selection())
        backend.choice=1
        third=request(("recovery",))
        worker.offer(third)
        self.assertTrue(until(lambda:worker.resolve(third.token).assisted))

    def test_offer_during_warmup_can_retry_same_unsubmitted_token(self):
        class SlowWarmup(Backend):
            def warmup(self):
                self.started.set()
                self.gate.wait(2.)
        gate=Event()
        backend=SlowWarmup(gate=gate)
        worker=LocalDecisionWorker(backend=backend,cooldown=0)
        self.addCleanup(worker.close)
        self.addCleanup(gate.set)
        worker.prepare(OWNER)
        self.assertTrue(backend.started.wait(1))
        d=request()
        self.assertFalse(worker.offer(d))
        self.assertEqual(worker.resolve(d.token),Selection())
        self.assertEqual(backend.requests,[])
        gate.set()
        self.assertTrue(until(lambda:worker.status[1]=="ready"))
        self.assertTrue(worker.offer(d))
        self.assertTrue(until(lambda:worker.resolve(d.token).assisted))
        self.assertTrue(worker.offer(d))
        self.assertEqual(len(backend.requests),1)

    def test_deadline_freezes_fallback_and_late_answer_never_replaces(self):
        gate=Event()
        backend=Backend(gate=gate)
        worker=self.ready(backend,wait=.04)
        self.addCleanup(gate.set)
        d=request()
        worker.offer(d)
        self.assertTrue(backend.started.wait(1))
        self.assertTrue(worker.resolve(d.token).pending)
        self.assertTrue(until(lambda:not worker.resolve(d.token).pending))
        self.assertEqual(worker.resolve(d.token),Selection())
        gate.set()
        self.assertTrue(backend.finished.wait(1))
        time.sleep(.02)
        self.assertEqual(worker.resolve(d.token),Selection())
        worker.offer(d)
        self.assertEqual(len(backend.requests),1)

    def test_choice_owner_and_toggle_invalidation(self):
        gate=Event()
        backend=Backend(gate=gate)
        worker=self.ready(backend,wait=.5)
        self.addCleanup(gate.set)
        d=request()
        worker.offer(d)
        self.assertTrue(backend.started.wait(1))
        worker.prepare(OWNER[:3]+(2,))
        gate.set()
        self.assertTrue(backend.finished.wait(1))
        self.assertEqual(worker.resolve(d.token),Selection())
        worker.set_enabled(False)
        self.assertEqual(worker.status[1],"disabled")
        worker.offer(request(("new",)))
        self.assertEqual(worker.resolve(("new",)),Selection())

    def test_missing_or_wrong_model_uses_rules_without_wait(self):
        for available in ("runtime_missing","model_missing","model_mismatch"):
            backend=Backend(available=available)
            worker=LocalDecisionWorker(backend=backend)
            self.addCleanup(worker.close)
            worker.prepare(OWNER)
            self.assertTrue(until(lambda:worker.status[1]==available))
            d=request()
            worker.offer(d)
            self.assertEqual(worker.resolve(d.token),Selection())
            self.assertEqual(backend.requests,[])
            self.assertEqual(backend.warmed,0)

    def test_live_worker_keeps_base_and_adds_only_verified_model_check(self):
        from threading import Lock
        from types import SimpleNamespace
        core=LiveSetupCore()
        for packet,t in stream():
            core.ingest(packet,t,OWNER)
        state=core.state()
        decision=decision_for(state)
        self.assertIsNotNone(decision)
        self.assertEqual(decision.context["stage"],1)
        self.assertEqual(decision.context["focus"],"race")
        self.assertTrue(decision.context["measured_laps"])
        self.assertTrue(decision.choices[0]["measured_events"])
        gate=Event()
        backend=Backend(choice=Assessment(0,"smooth_steering"),gate=gate)
        ai=self.ready(backend,wait=WAIT_SECONDS)
        worker=SimpleNamespace(_lock=Lock(),_owner=OWNER,_latest=state,ai=ai)
        ai.offer(decision)
        self.assertTrue(backend.started.wait(1))
        pending=LiveSetupWorker.latest(worker,state.updated_at,OWNER)
        self.assertEqual(pending.advice,state.advice)
        self.assertIsNone(pending.ai_advice)
        gate.set()
        self.assertTrue(until(lambda:ai.resolve(decision.token).assisted))
        enriched=LiveSetupWorker.latest(worker,state.updated_at,OWNER)
        self.assertEqual(enriched.advice,state.advice)
        self.assertIn("local_ai_selection",enriched.ai_advice.evidence)
        self.assertIn("плавность руления",enriched.ai_advice.text)
        self.assertNotEqual(enriched.ai_advice.key,state.advice.key)
        # An accepted Qwen repeat of the primary action is not a second
        # radio call; a genuinely different check above still gets through.
        with patch.object(ai,"resolve",return_value=Selection(index=0,assisted=True,check="repeat_line")):
            repeated=LiveSetupWorker.latest(worker,state.updated_at,OWNER)
            self.assertEqual(repeated.advice,state.advice)
            self.assertIsNone(repeated.ai_advice)
        self.assertIsNone(LiveSetupWorker.latest(worker,state.updated_at,OWNER[:3]+(2,)))

    def test_measured_schema_single_observation_and_cross_topic_rejected(self):
        backend=OllamaBackend()
        choices=({"index":0,"code":"progress:1:pace","radio":"Измеренный темп."},)
        d=Decision(("local-only",),{"measured_laps":[{"lap":2,"lap_time_ms":81990,
                    "coverage":.8,"exclusions":["traffic_near"]}]},choices)
        response={"model":MODEL,"done":True,"done_reason":"stop",
                  "message":{"role":"assistant","content":'{"review":"O0_compare_pace"}'}}
        with patch.object(backend,"_request",return_value=response) as req:
            self.assertEqual(backend.choose(d),Assessment(0,"compare_pace"))
            payload=req.call_args.args[1]
            self.assertEqual(payload["format"]["required"],["review"])
            content=json.loads(payload["messages"][1]["content"])
            self.assertEqual(content["programme"]["measured_laps"][0]["lap_time_ms"],81990)
            self.assertNotIn("local-only",payload["messages"][1]["content"])
            self.assertEqual(req.call_args.kwargs["timeout"],DECISION_TIMEOUT)
        for bad in ('{"review":"O0_observe_fuel"}','{"review":"O0_compare_pace","setup":55}',
                    '{"review":[]}','{"review":"O1_compare_pace"}',
                    '{"review":"O0_compare_pace","review":"O0_none"}',
                    '{"choice":0,"check":"compare_pace"}'):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                parse_assessment(bad,choices)

    def test_response_after_previous_fifteen_second_limit_is_accepted(self):
        clock=[100.]
        class MeasuredBackend(Backend):
            def choose(self,decision,*,timeout=DECISION_TIMEOUT):
                clock[0]+=31.078
                return Assessment(0,"observe_wear")
        d=Decision(("late-but-valid",),{"measured_laps":[{"lap":2}]},
                   ({"index":0,"code":"rear_wear"},))
        ai=self.ready(MeasuredBackend(),clock=lambda:clock[0])
        ai.offer(d)
        self.assertTrue(until(lambda:ai.resolve(d.token).assisted))
        self.assertEqual(ai.status,(True,"ready",31078))
        self.assertEqual(ai.resolve(d.token).check,"observe_wear")

    def test_garage_trial_and_weak_diagnostics_do_not_delegate_permission(self):
        core=LiveSetupCore()
        core.reset(OWNER)
        core.context=decode_weekend(session(1))
        laps=tuple(replace(l,source="LIVE_RAW",session_uid=OWNER[1],
            recording_id=core.recording_id) for l in evidence().laps)
        core.collector.laps=list(laps)
        core.setup_id=laps[-1].setup_id
        core.last_at=90.
        core._completed_lap(90.)
        self.assertEqual(core.advice.kind,"observation")
        self.assertNotIn("боксы",core.advice.text)
        d=decision_for(core.state())
        # A legacy observation/check cannot grant edit permission. Any
        # directional experiment requires the separate independently
        # validated candidate and real menu gate.
        self.assertTrue(d is None or not d.context.get("analysis_hypotheses"))
        self.assertTrue(d is None or all("боксы" not in c["radio"] for c in d.choices))

    def test_worker_shutdown_does_not_wait_for_local_model(self):
        gate=Event()
        backend=Backend(gate=gate)
        worker=self.ready(backend,wait=.5)
        self.addCleanup(gate.set)
        worker.offer(request())
        self.assertTrue(backend.started.wait(1))
        start=time.monotonic()
        worker.close()
        self.assertLess(time.monotonic()-start,.5)
        self.assertEqual(worker.resolve(request().token),Selection())


if __name__=="__main__":
    unittest.main()

