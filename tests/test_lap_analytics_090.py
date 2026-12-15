"""FEAT-015: deterministic lap trend foundation, no real player data needed."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'app'))
from lap_analytics import completed_laps, pace_summary, pace_trend


def row(t, lap, last=0):
    return (t, {'data': {'lap': lap, 'lastlap': last}})


class LapAnalyticsTests(unittest.TestCase):
    def test_completed_laps_ignore_repeated_snapshots(self):
        rows = [row(0, 1), row(1, 1), row(2, 2, 92140),
                row(3, 2, 92140), row(4, 3, 90810)]
        self.assertEqual([(v['lap'], v['time_ms']) for v in completed_laps(rows)],
                         [(1, 92140), (2, 90810)])
        self.assertEqual(completed_laps(rows)[0]['source'], 'measured')

    def test_missing_lap_transition_is_not_fabricated(self):
        rows = [row(1, 1), row(2, 4, 80500), row(3, 5, 93000)]
        self.assertEqual([(v['lap'], v['time_ms']) for v in completed_laps(rows)],
                         [(4, 93000)])

    def test_reject_bools_invalid_nonfinite_and_fake_time(self):
        rows = [row(0, 1), row(1, 2, True), row(2, 3, -120),
                row(3, 4, 99999999), row(float('nan'), 5, 91000),
                (5, {'data': {'lap': 5, 'lastlap': 91000.2}})]
        self.assertEqual(completed_laps(rows), [])

    def test_flashback_removes_cancelled_laps(self):
        rows = [row(0, 1), row(1, 2, 92000), row(2, 3, 94000),
                row(3, 4, 98000), row(4, 2),
                row(5, 3, 90000), row(6, 4, 91000)]
        self.assertEqual([(v['lap'], v['time_ms']) for v in completed_laps(rows)],
                         [(1, 92000), (2, 90000), (3, 91000)])

    def test_clock_rollback_discards_prior_segment(self):
        rows = [row(10, 1), row(11, 2, 93000),
                row(2, 1), row(3, 2, 92000)]
        self.assertEqual([(v['lap'], v['time_ms']) for v in completed_laps(rows)],
                         [(1, 92000)])

    def test_original_snapshots_are_not_mutated(self):
        rows = [row(0, 1), row(1, 2, 91234)]
        before = repr(rows)
        completed_laps(rows)
        self.assertEqual(repr(rows), before)

    def test_empty_pace_summary_explicitly_unknown(self):
        summary = pace_summary([])
        self.assertEqual(summary['count'], 0)
        self.assertIsNone(summary['mean_ms'])
        self.assertEqual(summary['source'], 'unavailable')

    def test_pace_summary_measured_stats(self):
        laps = completed_laps([row(0, 1), row(1, 2, 90000),
                               row(2, 3, 92000), row(3, 4, 94000)])
        summary = pace_summary(laps)
        self.assertEqual(summary['count'], 3)
        self.assertEqual(summary['best_lap'], 1)
        self.assertEqual(summary['best_ms'], 90000)
        self.assertEqual(summary['mean_ms'], 92000)
        self.assertEqual(summary['median_ms'], 92000)
        self.assertEqual(summary['spread_ms'], 4000)
        self.assertAlmostEqual(summary['stdev_ms'], 1632.993161855452)
        self.assertIn('не исключены', summary['note'])

    def test_inputs_do_not_mutate_and_skip_malformed_laps(self):
        laps = [{'lap': 1, 'time_ms': 91000}, {'lap': 2, 'time_ms': True},
                {'lap': 3, 'time_ms': None}, {'lap': 4, 'time_ms': 92000}]
        before = repr(laps)
        self.assertEqual(pace_summary(laps)['count'], 2)
        self.assertEqual(repr(laps), before)


    def test_pace_trend_delta_and_trailing_mean(self):
        laps = [{'lap': 1, 'time_ms': 92000},
                {'lap': 2, 'time_ms': 90000},
                {'lap': 3, 'time_ms': 91000},
                {'lap': 4, 'time_ms': 94000}]
        before = repr(laps)
        trend = pace_trend(laps, window=3)
        self.assertEqual([x['delta_best_ms'] for x in trend],
                         [2000, 0, 1000, 4000])
        self.assertEqual([x['moving_mean_ms'] for x in trend],
                         [None, None, 91000, 91666.66666666667])
        self.assertEqual(repr(laps), before)

    def test_pace_trend_gap_breaks_smoothing(self):
        laps = [{'lap': 1, 'time_ms': 91000},
                {'lap': 2, 'time_ms': 90000},
                {'lap': 5, 'time_ms': 94000},
                {'lap': 6, 'time_ms': 93000},
                {'lap': 7, 'time_ms': 92000}]
        trend = pace_trend(laps, 3)
        self.assertEqual([x['moving_mean_ms'] for x in trend],
                         [None, None, None, None, 93000])
        self.assertEqual([x['lap'] for x in trend], [1, 2, 5, 6, 7])

    def test_pace_trend_unknown_and_invalid_inputs(self):
        self.assertEqual(pace_trend([]), [])
        self.assertEqual(pace_trend([{'lap': 1, 'time_ms': 0}]), [])
        self.assertEqual(pace_trend([{'lap': 1, 'time_ms': True}]), [])
        self.assertEqual(pace_trend([{'lap': 1, 'time_ms': 92000},
                                     {'lap': 2, 'time_ms': None}]),
                         [{'lap': 1, 'time_ms': 92000,
                           'delta_best_ms': 0, 'moving_mean_ms': None,
                           'source': 'measured'}])
        with self.assertRaises(ValueError):
            pace_trend([{'lap': 2, 'time_ms': 90000},
                        {'lap': 1, 'time_ms': 91000}])

    def test_pace_trend_window_is_bounded_and_not_boolean(self):
        for window in (0, 31, 2.5, True, None):
            with self.subTest(window=window), self.assertRaises(ValueError):
                pace_trend([], window)
        self.assertEqual(pace_trend([{'lap': 1, 'time_ms': 90000}], 1)[0]
                         ['moving_mean_ms'], 90000.0)


if __name__ == '__main__':
    unittest.main()
