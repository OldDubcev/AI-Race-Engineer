"""FEAT-014 regression: comparisons must come from measured completed laps."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
from lap_comparison import LapComparisonError, compare_two_laps


def row(t, lap, last=0):
    return (t, {"data": {"lap": lap, "lastlap": last}})


class LapComparisonTests(unittest.TestCase):
    def setUp(self):
        self.rows = [row(0, 1), row(1, 2, 91234),
                     row(2, 3, 92555), row(3, 4, 90111)]

    def test_second_lap_slower_than_first(self):
        result = compare_two_laps(self.rows, 1, 2)
        self.assertEqual(result["first"], {"lap": 1, "time_ms": 91234})
        self.assertEqual(result["second"], {"lap": 2, "time_ms": 92555})
        self.assertEqual(result["delta_b_minus_a_ms"], 1321)
        self.assertEqual(result["faster"], "first")
        self.assertEqual(result["source"], "measured")

    def test_second_lap_faster_than_first(self):
        result = compare_two_laps(self.rows, 2, 3)
        self.assertEqual(result["delta_b_minus_a_ms"], -2444)
        self.assertEqual(result["faster"], "second")

    def test_equal_laps_report_tie(self):
        rows = [row(0, 1), row(1, 2, 90000), row(2, 3, 90000)]
        self.assertEqual(compare_two_laps(rows, 1, 2)["faster"], "tie")

    def test_no_fake_distance_or_speed_alignment(self):
        result = compare_two_laps(self.rows, 1, 2)
        self.assertEqual(result["alignment"], "lap_time_only")
        self.assertIsNone(result["distance_aligned_channels"])
        self.assertEqual(result["scope"], "same_recording")

    def test_reject_same_lap_bool_zero_and_negative(self):
        for a, b in ((1, 1), (True, 2), (1, False), (0, 2), (-1, 2),
                     (1, 2.0), ("1", 2)):
            with self.subTest(a=a, b=b), self.assertRaises(LapComparisonError):
                compare_two_laps(self.rows, a, b)

    def test_missing_and_skipped_laps_are_not_fabricated(self):
        rows = [row(0, 1), row(1, 4, 89000), row(2, 5, 93000)]
        with self.assertRaises(LapComparisonError):
            compare_two_laps(rows, 1, 4)

    def test_flashback_uses_retained_measurement(self):
        rows = [row(0, 1), row(1, 2, 91000), row(2, 3, 93000),
                row(3, 2), row(4, 3, 90000), row(5, 4, 92000)]
        result = compare_two_laps(rows, 2, 3)
        self.assertEqual(result["first"]["time_ms"], 90000)
        self.assertEqual(result["second"]["time_ms"], 92000)

    def test_comparison_does_not_mutate_snapshots(self):
        before = repr(self.rows)
        compare_two_laps(self.rows, 1, 2)
        self.assertEqual(repr(self.rows), before)


if __name__ == "__main__":
    unittest.main()
