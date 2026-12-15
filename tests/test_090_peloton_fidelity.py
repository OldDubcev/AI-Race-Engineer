"""ARE 0.9 regression: selected car identity, dynamic rows and UDP simulation."""
from pathlib import Path
import sys
import tkinter as tk
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "ci"))

from live_presenters_090 import project_live
from live_protocol_090 import LiveAccumulator090
from ui.live_screens_090 import Peloton090
import simulate_f1_udp_090 as sim


def feed(seconds):
    acc = LiveAccumulator090()
    for packet in sim.make_packets(seconds):
        assert acc.ingest(packet, now=100.0)
    return project_live(acc.snapshot(now=100.1))


class PelotonIdentityTests(unittest.TestCase):
    def test_presenter_tracks_canonical_car_index(self):
        before, after = feed(8.0), feed(25.0)
        self.assertEqual(len(before["peloton"]), 20)
        self.assertEqual(len(after["peloton"]), 20)
        self.assertEqual({r["car_index"] for r in before["peloton"]}, set(range(20)))
        self.assertEqual({r["car_index"] for r in after["peloton"]}, set(range(20)))
        self.assertEqual([r["car_index"] for r in before["peloton"][:2]], [0, 1])
        self.assertEqual([r["car_index"] for r in after["peloton"][:2]], [1, 0])
        self.assertEqual([r["pos"] for r in after["peloton"]], list(range(1,21)))

    def test_no_fake_car_ids_without_verified_laps(self):
        acc = LiveAccumulator090()
        for packet in sim.make_packets(8.0):
            acc.ingest(packet, now=100)
        acc.invalidate()
        model = project_live(acc.snapshot(now=100.1))
        self.assertEqual(model["peloton"], ())


class PelotonTkTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(self.root.destroy)

    def test_selection_survives_overtake_without_rebuilding_items(self):
        view = Peloton090(self.root)
        view.pack(fill="both", expand=True)
        a, b = feed(8.0), feed(25.0)
        view.render(a, simulated=True)
        self.assertEqual(len(view.tree.get_children()), 20)
        original = "car-0"
        view.tree.selection_set(original)
        view.render(b, simulated=True)
        self.assertEqual(view.tree.selection(), (original,))
        self.assertEqual(view.tree.get_children()[0], "car-1")
        self.assertEqual(view.tree.item(original, "values")[0], "2")
        self.assertIn("SIM DRIVER 01", view.details_label.cget("text"))
        self.assertIn("СИМУЛЯЦИЯ", view.state.cget("text"))

    def test_signal_loss_clears_selection_and_rows(self):
        view = Peloton090(self.root)
        view.render(feed(8.0), simulated=True)
        view.tree.selection_set("car-3")
        view.render({"source":"unavailable"}, simulated=True)
        self.assertFalse(view.tree.get_children())
        self.assertFalse(view.tree.selection())
        self.assertIn("Выберите пилота", view.details_label.cget("text"))

    def test_new_session_does_not_inherit_previous_selection(self):
        view = Peloton090(self.root)
        a = feed(8.0)
        view.render(a)
        view.tree.selection_set("car-0")
        fresh = dict(a, identity=("another-session", 3, 10))
        view.render(fresh)
        self.assertFalse(view.tree.selection())
        self.assertEqual(len(view.tree.get_children()), 20)


if __name__ == "__main__":
    unittest.main()
