"""FEAT-011: baseline runs only on disposable SQLite fixtures."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks"))
from benchmark_replay_090 import run_baseline


class ReplayBaselineTests(unittest.TestCase):
    def test_isolated_fixture_counts_and_report(self):
        result = run_baseline(frames=120, recordings=2)
        self.assertEqual(result["source"], "synthetic-only")
        self.assertEqual(result["listed_recordings"], 2)
        self.assertEqual(result["loaded_snapshots"], 120)
        self.assertEqual(result["recording_info_frames"], 120)
        self.assertEqual(result["schema"], "are-replay-baseline-v1")
        self.assertGreater(result["sqlite_bytes_total"], 0)
        self.assertIn("python_peak_kib", result["measurements"]["library"])
        self.assertIn("elapsed_ms", result["measurements"]["load_raw_snapshots"])

    def test_reject_oversized_and_boolean_inputs(self):
        for size, count in [(0, 1), (-1, 1), (100001, 1),
                            (1, 0), (1, 11), (True, 1), (1, False)]:
            with self.subTest(size=size, count=count), self.assertRaises(ValueError):
                run_baseline(frames=size, recordings=count)

    def test_small_minimum_fixture(self):
        result = run_baseline(frames=1, recordings=1)
        self.assertEqual(result["listed_recordings"], 1)
        self.assertEqual(result["loaded_snapshots"], 1)

if __name__ == "__main__":
    unittest.main()
