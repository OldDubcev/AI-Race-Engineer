"""ARE 0.9 measurement-only selectable lap pair acceptance tests.

No personal profile registry or Replay SQLite is accessed here; these are
synthetic model fixtures explicitly labeled in test source.
"""
import gc
from pathlib import Path
import sys
import tkinter as tk
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from ui.lap_pair_selection_090 import options, compare
from ui.overview_model import build_overview
from ui.overview_presentation_090 import read_overview
from ui.dashboard_090 import RaceDashboard090


def prepared():
    rows = [
        (0, {"data": {"lap": 1, "lastlap": 0}}),
        (1, {"data": {"lap": 2, "lastlap": 92000}}),
        (2, {"data": {"lap": 3, "lastlap": 91000}}),
        (3, {"data": {"lap": 4, "lastlap": 93000}}),
    ]
    return read_overview(build_overview(rows))


class LapSelectionUnitTests(unittest.TestCase):
    def test_only_measured_laps_appear_as_options(self):
        self.assertEqual(options(prepared()),
                         ((1, 92000), (2, 91000), (3, 93000)))

    def test_compare_delta_direction_and_exact_measurements(self):
        choice = compare(prepared(), 1, 2)
        self.assertEqual(choice["delta_b_minus_a_ms"], -1000)
        self.assertEqual(choice["first_ms"], 92000)
        self.assertEqual(choice["second_ms"], 91000)
        self.assertIn("круг B быстрее", choice["text"])
        self.assertEqual(compare(prepared(), 2, 1)["delta_b_minus_a_ms"], 1000)

    def test_same_lap_and_missing_lap_are_rejected(self):
        for a, b in ((1, 1), (1, 98), (0, 2), (True, 2), ("1", 2)):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                compare(prepared(), a, b)

    def test_unknown_or_forged_options_fail_closed(self):
        self.assertEqual(options(None), ())
        self.assertEqual(options({"status": "unavailable"}), ())
        malicious = prepared()
        malicious["chart"]["points"][0]["time_ms"] = -1
        self.assertEqual(options(malicious), ())

    def test_comparison_does_not_change_loaded_model(self):
        state = prepared()
        original = [(p["lap"], p["time_ms"])
                    for p in state["chart"]["points"]]
        for _ in range(12):
            compare(state, 1, 3)
        self.assertEqual([(p["lap"], p["time_ms"])
                          for p in state["chart"]["points"]], original)


class LapSelectionTkTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(self.root.destroy)

    def test_real_dashboard_selection_updates_measured_delta(self):
        rows = [(0, {"data": {"lap": 1, "lastlap": 0}}),
                (1, {"data": {"lap": 2, "lastlap": 92000}}),
                (2, {"data": {"lap": 3, "lastlap": 91000}}),
                (3, {"data": {"lap": 4, "lastlap": 93000}})]
        board = RaceDashboard090(self.root, build_overview(rows))
        board.pack(fill="both", expand=True)
        a, b = board.lap_selectors
        gc.collect()
        self.assertEqual(len(a["values"]), 3)
        a.current(0)
        a.event_generate("<<ComboboxSelected>>")
        b.current(1)
        b.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertIn("1.000 с", board.lap_comparison_result.cget("text"))
        self.assertIn("круг B быстрее", board.lap_comparison_result.cget("text"))

    def test_same_lap_in_widgets_shows_neutral_state(self):
        rows = [(0, {"data": {"lap": 1, "lastlap": 0}}),
                (1, {"data": {"lap": 2, "lastlap": 92000}}),
                (2, {"data": {"lap": 3, "lastlap": 91000}})]
        board = RaceDashboard090(self.root, build_overview(rows))
        board.pack()
        a, b = board.lap_selectors
        a.current(0)
        b.current(0)
        b.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertIn("два разных", board.lap_comparison_result.cget("text"))

    def test_unavailable_state_does_not_offer_fake_choices(self):
        board = RaceDashboard090(self.root)
        self.assertFalse(hasattr(board, "lap_selectors"))


if __name__ == "__main__":
    unittest.main()
