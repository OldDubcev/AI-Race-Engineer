"""Use the actual packet decoder, host projection and measured feed."""
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "ci")]
from analytics_demo import demo_packets, start_demo, DURATION
from live_engineer_feed import LiveEngineerFeed
from live_protocol_090 import LiveAccumulator090
from production_live_090 import ProductionLive090
from simulate_f1_udp_090 import PLAYER


class AnalyticsDemoTests(unittest.TestCase):
    def setUp(self):
        pilot = SimpleNamespace(profile_id="qa")
        context = SimpleNamespace(identity=pilot, is_recording=lambda: False,
                                  store=SimpleNamespace(active=lambda: pilot))
        self.live = ProductionLive090(context=context)
        self.acc = LiveAccumulator090()
        self.live.receiver = SimpleNamespace(latest=lambda: self.acc.snapshot(self.now))

    def submit(self, now, packets):
        self.now = now
        for packet in packets:
            self.assertTrue(self.acc.ingest(packet, now=now))
        return self.live.latest_facts()

    def test_decoded_percent_is_normalized_once_and_never_guessed(self):
        pkt = bytearray(next(p for p in demo_packets(0) if p[6] == 7))
        for pct in (100, 45, 15.01, 15, 12, 1, .12, 0, -1, 101, float("nan")):
            with self.subTest(percent=pct):
                struct.pack_into("<f", pkt, 29 + PLAYER * 59 + 37, pct * 40_000)
                facts = self.submit(1, [bytes(pkt)])
                ers = [f for f in facts if f.channel == "ers"]
                if 0 <= pct <= 100:
                    self.assertAlmostEqual(self.live.latest().data["ers"], pct)
                    self.assertEqual(ers[0].unit, "fraction")
                    self.assertAlmostEqual(ers[0].value, pct / 100)
                    self.assertAlmostEqual(self.live.latest_race_status().ers_percent, pct)
                else:
                    self.assertEqual(ers, [])
                emitted = LiveEngineerFeed().update(facts, now=1)
                self.assertEqual(bool(emitted), 0 <= pct <= 15)

    def test_demo_thresholds_recovery_no_spam_and_signal_loss(self):
        feed = LiveEngineerFeed()
        events = []
        for tick in range(DURATION * 10):
            t = tick / 10
            facts = self.submit(t, demo_packets(t))
            events.extend((t, m.code) for m in feed.update(facts, now=t))
        self.assertEqual(events, [(5, "LOW_ERS"), (10, "LOW_FUEL")])
        self.assertEqual(demo_packets(DURATION), ())
        self.assertEqual(self.submit(DURATION + 3, ()), ())

    def test_stale_status_is_not_refreshed_by_another_packet(self):
        self.submit(10, demo_packets(10))
        facts = self.submit(11.5, [p for p in demo_packets(11.5) if p[6] == 6])
        self.assertFalse({"ers", "fuel"} & {f.channel for f in facts})

    def test_qa_demo_explicit_loopback_only(self):
        import g2_qa_app_090 as qa
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, patch.object(
                qa, "qa_root", return_value=Path(tmp)), patch("entrypoint_090.run") as run:
            qa.main([])
            self.assertIsNone(run.call_args.kwargs["qa_on_live_ready"])
            self.assertIn("0.0.0.0", run.call_args.args[0])
            qa.main(["--analytics-demo"])
            self.assertIs(run.call_args.kwargs["qa_on_live_ready"], start_demo)
            self.assertIn("127.0.0.1", run.call_args.args[0])
        with self.assertRaises(ValueError):
            start_demo(SimpleNamespace(live=SimpleNamespace(host="0.0.0.0", port=20777)))

    def test_tk_engineer_cards_show_both_alerts_then_clear(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(root.destroy)
        root.withdraw()
        from ui.live_engineer_screen import LiveEngineerScreen
        screen = LiveEngineerScreen(root)
        # Default is 'important'; the legacy demo explicitly verifies all alerts.
        screen.set_mode('all')
        feed = LiveEngineerFeed()
        for t, expected in ((0, 0), (5, 1), (10, 2), (19, 2), (27, 0)):
            facts = self.submit(t, demo_packets(t))
            feed.update(facts, now=t)
            screen.render_engineer(tuple(feed.messages), live=bool(facts), simulation=True)
            cards = [c for c in screen.frame.winfo_children() if isinstance(c, tk.Frame)]
            self.assertEqual(len(cards), expected)
            if facts:
                self.assertIn("СИМУЛЯЦИЯ", screen.status.cget("text"))
            else:
                self.assertIn("Нет проверенных", screen.status.cget("text"))
