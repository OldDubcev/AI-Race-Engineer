"""Replay Studio benchmark uses disposable G3 RAW/Flashback fixtures only."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks"))
from benchmark_replay_studio_090 import run_baseline, make_packet, summary
from replay_stream_090 import ReplayTimelineError090, _verified_packet


class ReplayStudioBenchmarkTests(unittest.TestCase):
    def test_valid_f1_2026_synthetic_packets(self):
        self.assertEqual(len(_verified_packet(make_packet(1.5))), 1448)
        self.assertEqual(len(_verified_packet(
            make_packet(2.0, flashback_target=1.0))), 45)

    def test_clean_index_cache_hit_and_seek_do_not_mutate_source(self):
        result = run_baseline(packets=200, repeats=2, flashback=True)
        self.assertEqual(result["schema"], "are-replay-studio-baseline-v1")
        self.assertEqual(result["source"], "temporary-synthetic-only")
        self.assertEqual(result["flashback_count"], 1)
        self.assertTrue(result["source_sha256_unchanged"])
        self.assertLess(result["clean_references"], result["packets"])
        self.assertEqual(result["measurements"]["clean_index_cache_hit"]["samples"], 2)
        self.assertEqual(result["measurements"]["capture_seek"]["samples"], 6)
        self.assertEqual(result["measurements"]["read_128_raw_packets"]["samples"], 6)
        self.assertIn("cold_miss_python_peak_kib", result["measurements"])

    def test_without_flashback(self):
        result = run_baseline(packets=200, repeats=1, flashback=False)
        self.assertEqual(result["flashback_count"], 0)
        self.assertEqual(result["clean_references"], 200)

    def test_reject_unbounded_values_and_boolean_ints(self):
        for packets, repeats, flashback in (
            (199, 1, True), (30001, 1, True), (True, 1, True),
            (200, 0, True), (200, 16, True), (200, True, True),
            (200, 1, 1),
        ):
            with self.subTest(packets=packets, repeats=repeats, flashback=flashback):
                with self.assertRaises(ValueError):
                    run_baseline(packets, repeats, flashback=flashback)

    def test_percentile_is_nearest_rank(self):
        self.assertEqual(summary([1, 2, 3, 4, 5])["p95_ms"], 5)
        self.assertEqual(summary([1, 2, 3, 4, 5])["median_ms"], 3)
        with self.assertRaises(ValueError):
            summary([])


if __name__ == "__main__":
    unittest.main()
