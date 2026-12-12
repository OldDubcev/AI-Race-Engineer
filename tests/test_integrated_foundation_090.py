"""Integration regressions for FEAT-011/012/014/015 contracts together."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "benchmarks"))

from ui.overview_model import build_overview
from ui.layout_contract import panels_for
from benchmark_replay_090 import run_baseline


def frame(t, lap, last=0):
    return (t, {"data": {"lap": lap, "lastlap": last}})


class IntegratedFoundationTests(unittest.TestCase):
    def test_pace_and_comparison_panels_use_same_measurements(self):
        rows = [frame(0, 1), frame(1, 2, 92000),
                frame(2, 3, 90000), frame(3, 4, 91000)]
        original = repr(rows)
        model = build_overview(rows, (1, 2), window=2)
        self.assertEqual(model["lap_count"], 3)
        self.assertEqual(model["pace"]["best_lap"], 2)
        self.assertEqual([x["time_ms"] for x in model["trend"]],
                         [92000, 90000, 91000])
        self.assertEqual(model["comparison"]["delta_b_minus_a_ms"], -2000)
        self.assertEqual(model["comparison"]["faster"], "second")
        self.assertEqual(model["panel_keys"],
                         ("pace-trend", "two-lap-compare"))
        self.assertNotIn("tyre-trend", model["panel_keys"])
        self.assertNotIn("current-session", model["panel_keys"])
        self.assertEqual(rows.__repr__(), original)

    def test_one_lap_must_not_show_compare_card(self):
        model = build_overview([frame(0, 1), frame(1, 2, 93000)],
                               selected_laps=(1, 2))
        self.assertEqual(model["panel_keys"], ("pace-trend",))
        self.assertIsNone(model["comparison"])
        self.assertEqual(model["availability"], "ready")
        self.assertIsNotNone(model["comparison_error"])

    def test_no_laps_gives_honest_empty_model(self):
        model = build_overview([frame(0, 1), frame(1, 4, 90000)])
        self.assertEqual(model["panel_keys"], ())
        self.assertEqual(model["trend"], [])
        self.assertIsNone(model["pace"]["mean_ms"])
        self.assertEqual(model["availability"], "unavailable")

    def test_flashback_comparison_uses_retained_laps(self):
        rows = [frame(0, 1), frame(1, 2, 90000), frame(2, 3, 92000),
                frame(3, 2), frame(4, 3, 94000), frame(5, 4, 91000)]
        model = build_overview(rows, (2, 3))
        self.assertEqual(model["comparison"]["delta_b_minus_a_ms"], -3000)

    def test_missing_lap_or_identical_laps_is_not_faked(self):
        rows = [frame(0, 1), frame(1, 2, 90000),
                frame(2, 3, 92000)]
        for selected in ((5, 2), (1, 1)):
            with self.subTest(selected=selected):
                model = build_overview(rows, selected)
                self.assertIsNone(model["comparison"])
                self.assertTrue(model["comparison_error"])

    def test_registry_checks_require_two_completed_laps(self):
        self.assertEqual([p.key for p in panels_for(
            "overview", ("measured-laps",))], ["pace-trend"])
        self.assertEqual([p.key for p in panels_for(
            "overview", ("measured-laps", "two-completed-laps"))],
            ["pace-trend", "two-lap-compare"])

    def test_replay_baseline_is_synthetic_and_independent(self):
        result = run_baseline(frames=8, recordings=1)
        self.assertEqual(result["source"], "synthetic-only")
        self.assertEqual(result["loaded_snapshots"], 8)
        self.assertEqual(result["listed_recordings"], 1)


if __name__ == "__main__":
    unittest.main()
