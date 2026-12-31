"""Private practice replay harness, using only generated wire-format fixtures."""
from contextlib import closing
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
from replay_practice_095 import replay, DecisionProbe, MeasuredDecisionProbe
from practice_behavior_trace_095 import BehaviorTrace
from unittest.mock import patch
from test_setup_live_advisor_095 import stream


class PracticeReplayTests(unittest.TestCase):
    def test_closed_sqlite_emits_first_report_without_model_or_audio(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "practice.sqlite"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE packets(t REAL, b BLOB)")
                for packet, t in stream(laps=2, neutral=True):
                    b = bytearray(packet)
                    if b[6] == 6:
                        struct.pack_into("<Hfff", b, 29, 180, .7, .02, 0.)
                    if b[6] == 7:
                        struct.pack_into("<f", b, 66, 2400000.)
                    db.execute("INSERT INTO packets VALUES (?, ?)", (t*2, zlib.compress(b)))
            original = path.read_bytes()
            for mode in ("off", "timeout", "ready"):
                result = replay(path, ai_mode=mode)
                self.assertGreaterEqual(result["generated_radio_counts"]["SETUP_CHECK"], 1)
                self.assertGreaterEqual(result["analytical_voice_submissions"], 1)
                self.assertGreaterEqual(result["simulated_playback_confirmed"],1)
                self.assertTrue(any("practice_stint" in m["evidence"] for m in result["messages"]))
                self.assertFalse(result["physical_audio_tested"])
                self.assertFalse(result["actual_model_inference"])
                self.assertFalse(result["pinned_local_backend"])
                self.assertTrue(any(e["event"] == "game_lap_boundary" for e in result["behavior_timeline"]))
                self.assertTrue(any(e["event"] == "analytical_lap_completed" and
                                    "local_traffic_bins" in e["evidence"]
                                    for e in result["behavior_timeline"]))
                self.assertTrue(any(e["event"] == "radio" and "fuel_kg" in e["context"]
                                    for e in result["behavior_timeline"]))
                self.assertIn("NOT_EVALUATED",result["behavior"]["acceptance"])
                self.assertTrue(any("Лучший" in m["text"] for m in result["messages"]))
                self.assertEqual(path.read_bytes(), original)

    def test_sequential_replay_preserves_verified_weekend_and_briefing(self):
        from live_setup_advisor import LiveSetupCore
        with tempfile.TemporaryDirectory() as home:
            core=LiveSetupCore()
            def run(stage,uid,link,other_weekend=False,garage=False):
                path=Path(home)/f"practice-{stage}-{link}.sqlite"
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute("CREATE TABLE packets(t REAL, b BLOB)")
                    for packet,t in stream(stage=stage,uid=uid,link=link,laps=3,neutral=True):
                        b=bytearray(packet)
                        if b[6]==1 and other_weekend:
                            struct.pack_into("<I",b,674,99)
                        if garage:
                            if b[6]==1:
                                struct.pack_into("<H",b,38,1080)
                            if b[6]==2:
                                b[62]=1
                                b[73]=0
                                b[63]=1
                                struct.pack_into("<f",b,49,0.)
                            if b[6]==6:
                                struct.pack_into("<Hfff",b,29,0,0.,0.,0.)
                        db.execute("INSERT INTO packets VALUES (?, ?)",(t,zlib.compress(b)))
                return replay(path,ai_mode="off",core=core)
            for stage in (1,2,3):
                result=run(stage,bytes((stage,))*8,10+stage)
                self.assertEqual(set(result["weekend_memory_laps_by_stage"]),set(range(1,stage+1)))
            self.assertIsNotNone(result["weekend_briefing"])
            self.assertIn("practice_stages:3",result["weekend_briefing"]["evidence"])
            self.assertIn("FP1:",result["weekend_briefing"]["text"])
            self.assertIn("FP2:",result["weekend_briefing"]["text"])
            self.assertIn("FP3:",result["weekend_briefing"]["text"])
            q=run(5,b"QUALIFY1",14,garage=True)
            self.assertEqual(q["weekend_memory_laps_by_stage"],result["weekend_memory_laps_by_stage"])
            self.assertEqual(q["weekend_briefing"]["status"],"evidence")
            briefs=[m for m in q["messages"] if "qualifying_briefing" in m["evidence"]]
            self.assertEqual(len(briefs),1,q["messages"])
            self.assertEqual(briefs[0]["simulated_delivery"],"played")
            self.assertFalse(q["physical_audio_tested"])
            self.assertEqual(q["practice_transitions"],[])
            flying=run(5,b"Q1FLYING",15)
            self.assertEqual(flying["weekend_briefing"]["status"],"evidence")
            self.assertFalse(any("qualifying_briefing" in m["evidence"] for m in flying["messages"]))
            wrong=run(5,b"WRONGQ1!",16,other_weekend=True,garage=True)
            self.assertIsNone(wrong["weekend_briefing"])
            self.assertFalse(any("qualifying_briefing" in m["evidence"] for m in wrong["messages"]))
            new=run(3,b"abcdefgh",29,other_weekend=True)
            self.assertEqual(set(new["weekend_memory_laps_by_stage"]),{3})
            self.assertIn("practice_stages:1",new["weekend_briefing"]["evidence"])

    def test_v3_review_is_pinned_and_applied_on_raw_replay(self):
        from test_setup_practice_block_b_095 import packets
        with tempfile.TemporaryDirectory() as home:
            path=Path(home)/"practice.sqlite"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE packets(t REAL, b BLOB)")
                for packet,t in packets(laps=10):
                    b=bytearray(packet)
                    if b[6]==6:
                        struct.pack_into("<Hfff",b,29,180,.7,.02,0.)
                    if b[6]==7:
                        struct.pack_into("<f",b,66,2400000.)
                    db.execute("INSERT INTO packets VALUES (?, ?)",(t,zlib.compress(b)))
            result=replay(path,ai_mode="ready")
            self.assertGreaterEqual(result["practice_reviews_offered"],1)
            self.assertGreaterEqual(result["practice_reviews_committed"],1)
            self.assertEqual(result["practice_reviews_fallback"],0)
            self.assertTrue(any(p["stage"]=="box" and p["model"] for p in result["practice_transitions"]))
            self.assertFalse(any(p["confirmed"] for p in result["practice_transitions"]))
            self.assertTrue(any(p["stage"]=="result" and p["outcome"]=="inconclusive"
                                for p in result["practice_transitions"]))
            self.assertTrue(any("вернись в боксы" in m["text"] and m["simulated_delivery"]=="played"
                                for m in result["messages"]))
            self.assertTrue(any("Сравнение отменено" in m["text"] and m["simulated_delivery"]=="played"
                                for m in result["messages"]))
            self.assertFalse(result["physical_audio_tested"])
            trace = result["behavior_timeline"]
            self.assertTrue(any(e["event"]=="practice_review_offered" and e["options"] for e in trace))
            self.assertTrue(any(e["event"]=="practice_review_resolved" and e["applied"] for e in trace))
            self.assertGreater(result["behavior"]["plan_box_transitions"],0)

    def test_measured_probe_requires_pinned_model_and_validates_actual_selection(self):
        from types import SimpleNamespace
        from dataclasses import replace
        from test_setup_practice_block_c_095 import review_fixture
        from local_engineer_ai import practice_reviews
        _,decision=review_fixture()
        clock=SimpleNamespace(now=100.)
        clock.monotonic=lambda:clock.now
        selected=next(iter(practice_reviews(decision.context["practice_hypotheses"]).values()))
        from unittest.mock import Mock
        backend=Mock()
        backend.model_status.return_value="model_mismatch"
        with self.assertRaises(RuntimeError):
            MeasuredDecisionProbe(clock,backend)
        backend.warmup.assert_not_called()
        backend.model_status.return_value="installed"
        backend.choose.return_value=selected
        backend.last_timing=()
        backend.last_counts=()
        probe=MeasuredDecisionProbe(clock,backend)
        with patch("replay_practice_095.wall_time.perf_counter",side_effect=[50.,54.]):
            probe.offer(decision)
        self.assertTrue(probe.resolve(decision.token).pending)
        clock.now+=4.
        self.assertEqual(probe.resolve(decision.token).analysis,selected)
        self.assertTrue(probe.requests[0]["inference_attempted"])
        self.assertEqual(probe.requests[0]["latency_s"],4.)
        backend.choose.return_value=replace(selected,evidence_ids=("invented",)*3)
        new=replace(decision,token=("next",))
        with patch("replay_practice_095.wall_time.perf_counter",side_effect=[55.,56.]):
            probe.offer(new)
        clock.now+=1.
        self.assertEqual(probe.decision_phase(new.token),"rejected")
        self.assertFalse(probe.resolve(new.token).assisted)

    def test_raw_trace_keeps_attempts_distinct_from_analytical_laps(self):
        trace=BehaviorTrace()
        for i,lap in enumerate((2,3,2,3)):
            trace.observe_lapdata({"lap":lap,"lap_invalid":0,"pit_status":0,
                "lap_distance":500.,"lastlap":90000},float(i),float(i))
        self.assertEqual(len(trace.raw_boundaries),3)
        self.assertEqual(sum(r["consecutive_forward"] for r in trace.raw_boundaries),2)
        with patch("practice_behavior_trace_095.MAX_TRACE_EVENTS",3):
            with self.assertRaises(ValueError):
                trace.emit("radio",5.)

    def test_probe_deduplicates_token_and_uses_offer_clock(self):
        from types import SimpleNamespace
        from test_setup_practice_block_c_095 import review_fixture
        from local_engineer_ai import WAIT_SECONDS
        _,decision=review_fixture()
        clock=SimpleNamespace(now=100.)
        clock.monotonic=lambda:clock.now
        ready=DecisionProbe("ready",clock)
        ready.offer(decision)
        clock.now+=2
        ready.offer(decision)
        self.assertTrue(ready.resolve(decision.token).pending)
        clock.now+=2
        self.assertTrue(ready.resolve(decision.token).assisted)
        self.assertEqual(ready.practice_offered,1)
        delayed=DecisionProbe("ready",clock,60.)
        delayed.offer(decision)
        clock.now+=59.9
        delayed.offer(decision)
        self.assertTrue(delayed.resolve(decision.token).pending)
        clock.now+=.2
        self.assertTrue(delayed.resolve(decision.token).assisted)
        self.assertEqual(delayed.practice_offered,1)
        for bad in (-1.,float("nan"),WAIT_SECONDS):
            with self.assertRaises(ValueError):
                DecisionProbe("ready",clock,bad)
        timeout=DecisionProbe("timeout",clock)
        timeout.offer(decision)
        clock.now+=WAIT_SECONDS
        timeout.offer(decision)
        self.assertFalse(timeout.resolve(decision.token).assisted)
        self.assertEqual(timeout.decision_phase(decision.token),"timeout")
        self.assertEqual(timeout.practice_offered,1)

    def test_worker_projection_matches_full_snapshot_fresh_stale_invalidation(self):
        from replay_practice_095 import worker_snapshot,PROFILE
        from live_protocol_090 import LiveAccumulator090
        from live_setup_advisor import practice_owner
        acc=LiveAccumulator090()
        def check(t):
            full=acc.snapshot(t)
            compact=worker_snapshot(acc,t)
            self.assertEqual(practice_owner(full,PROFILE),practice_owner(compact,PROFILE))
            self.assertEqual((full.generation,full.flashback_count,full.setup_timeline_epoch,full.setup_rewinds),
                (compact.generation,compact.flashback_count,compact.setup_timeline_epoch,compact.setup_rewinds))
        check(0.)
        for p,t in stream(laps=1):
            acc.ingest(p,t)
            check(t)
        check(t+10.)
        acc.invalidate()
        check(t+11.)
