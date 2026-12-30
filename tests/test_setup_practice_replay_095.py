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
from replay_practice_095 import replay, DecisionProbe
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
                    db.execute("INSERT INTO packets VALUES (?, ?)", (t, zlib.compress(b)))
            original = path.read_bytes()
            for mode in ("off", "timeout", "ready"):
                result = replay(path, ai_mode=mode)
                self.assertEqual(result["generated_radio_counts"]["SETUP_CHECK"], 1)
                self.assertEqual(result["analytical_voice_submissions"], 1)
                self.assertEqual(result["simulated_playback_confirmed"],1)
                self.assertFalse(result["physical_audio_tested"])
                self.assertTrue(any("Лучший" in m["text"] for m in result["messages"]))
                self.assertEqual(path.read_bytes(), original)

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
