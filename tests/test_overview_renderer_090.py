"""FEAT-012 integration: safe, bounded chart geometry and opt-in Tk renderer."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from ui.overview_model import build_overview
from ui.overview_presentation_090 import (
    MAX_CHART_LAPS, build_chart_geometry, format_lap_ms, read_overview
)
from ui.overview_screen_090 import ReplayOverview090, register_replay_overview


def row(clock, lap, last=0):
    return (clock, {"data": {"lap": lap, "lastlap": last}})


class MeasuredOverviewRendererTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            row(0, 1), row(1, 2, 92500),
            row(2, 3, 91000), row(3, 4, 92000)
        ]

    def test_correct_time_format_and_unknown_values(self):
        self.assertEqual(format_lap_ms(92500), "1:32.500")
        self.assertEqual(format_lap_ms(60001), "1:00.001")
        for invalid in (None, 0, -1, True, 90.0, "90000", 3600001):
            with self.subTest(value=invalid):
                self.assertEqual(format_lap_ms(invalid), "—")

    def test_real_model_produces_bounded_chart_and_compare_card(self):
        model = build_overview(self.rows, selected_laps=(1, 2))
        result = read_overview(model)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["best"], "1:31.000")
        self.assertEqual(result["count"], 3)
        self.assertEqual(len(result["chart"]["points"]), 3)
        self.assertEqual(len(result["chart"]["segments"]), 1)
        self.assertIn("1.500 с", result["comparison"])
        self.assertIn("второй быстрее", result["comparison"])

    def test_no_data_must_not_draw_zero_pace(self):
        result = read_overview(build_overview([row(0, 1)]))
        self.assertEqual(result["status"], "unavailable")
        self.assertNotIn("best", result)

    def test_gaps_break_chart_lines(self):
        points = [
            {"lap": 1, "time_ms": 91000},
            {"lap": 2, "time_ms": 92000},
            {"lap": 5, "time_ms": 90000},
            {"lap": 6, "time_ms": 93000},
        ]
        g = build_chart_geometry(points, width=500, height=180)
        self.assertEqual(len(g["segments"]), 2)
        self.assertEqual([len(s) for s in g["segments"]], [2, 2])
        self.assertEqual(g["lap_range"], (1, 6))
        self.assertEqual(g["range_ms"], (90000, 93000))

    def test_single_point_never_claims_time_series(self):
        geometry = build_chart_geometry([{"lap": 1, "time_ms": 91000}])
        self.assertEqual(len(geometry["points"]), 1)
        self.assertEqual(geometry["segments"], ())

    def test_invalid_samples_or_unsorted_numbers_are_rejected(self):
        for points in (
            [None],
            [{"lap": 1, "time_ms": True}],
            [{"lap": 1, "time_ms": 0}],
            [{"lap": 3, "time_ms": 92000}, {"lap": 2, "time_ms": 90000}],
            [{"lap": 2, "time_ms": 92000}, {"lap": 2, "time_ms": 90000}],
        ):
            with self.subTest(points=points), self.assertRaises(ValueError):
                build_chart_geometry(points)

    def test_bounded_chart_and_dimensions(self):
        with self.assertRaises(ValueError):
            build_chart_geometry([{"lap": i+1, "time_ms": 91000}
                                  for i in range(MAX_CHART_LAPS + 1)])
        for bad_dimensions in ((0, 200, 22), (100, 22, 22),
                               (True, 100, 22), (100, 100, -1), (100, 100, "22")):
            with self.subTest(dims=bad_dimensions), self.assertRaises(ValueError):
                build_chart_geometry([], width=bad_dimensions[0],
                                     height=bad_dimensions[1],
                                     padding=bad_dimensions[2])

    def test_model_from_other_source_rejected(self):
        self.assertEqual(read_overview(None)["status"], "unavailable")
        self.assertEqual(read_overview({"source": "live",
                                        "availability": "ready"})["status"], "unavailable")
        model = build_overview(self.rows)
        model["trend"][0]["time_ms"] = 0
        self.assertEqual(read_overview(model)["status"], "unavailable")

    def test_comparison_delta_is_cross_checked_before_display(self):
        model = build_overview(self.rows, (1, 2))
        model["comparison"]["delta_b_minus_a_ms"] = 1000000
        self.assertIsNone(read_overview(model)["comparison"])

    def test_mismatched_summary_is_hidden(self):
        model = build_overview(self.rows)
        model["pace"]["best_ms"] = 99999
        self.assertEqual(read_overview(model)["status"], "unavailable")

    def test_gui_module_can_import_without_creating_root(self):
        self.assertTrue(callable(ReplayOverview090))
        self.assertTrue(callable(register_replay_overview))

    def test_registration_refuses_unverified_data(self):
        class FakeShell:
            def __init__(self):
                self.records = []
            def register_screen(self, section, factory):
                self.records.append((section, factory))
        shell = FakeShell()
        with self.assertRaises(ValueError):
            register_replay_overview(shell, None)
        self.assertEqual(shell.records, [])
        model = build_overview(self.rows)
        register_replay_overview(shell, model)
        self.assertEqual(len(shell.records), 1)
        self.assertEqual(shell.records[0][0], "overview")


if __name__ == "__main__":
    unittest.main()
