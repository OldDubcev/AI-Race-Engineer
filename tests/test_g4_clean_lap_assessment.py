"""G4 source and model QA: replay-only, no user SQLite or live UDP."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from clean_lap_assessment import MAX_ASSESSMENT_ROWS, assess_clean_laps
from lap_analytics import completed_laps, pace_summary
from strategy import assess as strategy_assess


def race_rows(count=8):
    return [(float(i * 90), {"data": {
        "lap": i, "lastlap": 90_000 + i * 100, "current": 1000,
        "fuel": 45.0 - i * 1.5, "wear": [i * 2.0] * 4,
        "age": i - 1, "compound": 16, "total": 20, "safety": 0
    }}) for i in range(1, count + 1)]


def analyze(rows, **overrides):
    args = dict(profile_id="pilot-uuid", recording_id="authorized-archive",
                owner_verified=True, clean_index_verified=True)
    args.update(overrides)
    return assess_clean_laps(rows, **args)


class CleanLapAssessmentTests(unittest.TestCase):
    def test_reuses_existing_pace_and_strategy_without_different_answers(self):
        rows = race_rows()
        result = analyze(rows)
        self.assertIsNotNone(result)
        existing = strategy_assess(rows)
        pace = pace_summary(completed_laps(rows))
        self.assertEqual(result.completed_laps, pace["count"])
        self.assertEqual(result.best_lap_ms, pace["best_ms"])
        self.assertAlmostEqual(result.fuel_kg_per_lap,
                               existing["fuel"]["kg_per_lap"])
        self.assertEqual(result.wear_pp_per_lap,
                         tuple(existing["tyres"]["pp_per_lap"]))
        self.assertEqual(result.fuel_samples, existing["fuel"]["sample_laps"])
        self.assertEqual(result.source, "authorized-flashback-clean-replay")
        self.assertEqual(result.evidence, "caller-attested-clean-snapshot-timeline")

    def test_owner_and_clean_index_are_both_mandatory(self):
        rows = race_rows()
        for arguments in ({"owner_verified": False},
                          {"clean_index_verified": False},
                          {"profile_id": ""},
                          {"recording_id": ""}):
            with self.subTest(arguments=arguments):
                self.assertIsNone(analyze(rows, **arguments))

    def test_raw_flashback_lap_rollback_and_clock_rollback_fail_closed(self):
        rows = race_rows()
        rewind_lap = rows + [(700.0, {"data": dict(rows[2][1]["data"])})]
        self.assertIsNone(analyze(rewind_lap))
        rewind_clock = rows + [(20.0, rows[-1][1])]
        self.assertIsNone(analyze(rewind_clock))

    def test_unknown_safety_never_treated_as_green(self):
        rows = race_rows()
        for _, frame in rows:
            frame["data"].pop("safety")
        result = analyze(rows)
        self.assertIsNotNone(result)
        self.assertGreater(result.completed_laps, 0)
        self.assertIsNone(result.fuel_kg_per_lap)
        self.assertIsNone(result.wear_pp_per_lap)
        self.assertTrue(any("нейтрализации" in x for x in result.limitations))

    def test_same_compound_tyre_reset_keeps_rates_in_current_stint(self):
        rows = race_rows(10)
        for idx in range(5, 10):
            state = rows[idx][1]["data"]
            state["age"] = idx - 5
            state["wear"] = [2.0 * (idx - 5)] * 4
        result = analyze(rows)
        self.assertEqual(result.detected_tyreset_transitions, 1)
        self.assertEqual(result.tyre_samples, strategy_assess(rows)["tyres"]["sample_laps"])

    def test_sc_laps_excluded_in_existing_strategy(self):
        rows = race_rows(10)
        rows[4][1]["data"]["safety"] = 1
        result = analyze(rows)
        self.assertGreater(result.excluded_caution_laps, 0)
        self.assertLess(result.fuel_samples, 8)

    def test_missing_lap_breaks_pace_moving_average(self):
        rows = race_rows()
        rows = [item for item in rows if item[1]["data"]["lap"] != 5]
        result = analyze(rows)
        # No interpolation over missing lap; existing pace engine preserves gaps.
        self.assertTrue(any(x[2] is None for x in result.pace_trend))
        self.assertIsNotNone(result.fuel_kg_per_lap)

    def test_minimum_samples_and_invalid_source_fail_closed(self):
        self.assertIsNone(analyze([]))
        self.assertIsNone(analyze(race_rows(1)))
        bad = race_rows()
        bad[-1] = ("wrong", bad[-1][1])
        self.assertIsNone(analyze(bad))
        self.assertIsNone(analyze(tuple([race_rows()[0]] * (MAX_ASSESSMENT_ROWS + 1))))

    def test_does_not_mutate_inputs(self):
        rows = race_rows()
        original = [(clock, {k: (dict(v) if isinstance(v, dict) else v)
                             for k, v in state.items()}) for clock, state in rows]
        _ = analyze(rows)
        self.assertEqual(rows, original)
        with self.assertRaises(AttributeError):
            analyze(rows).fuel_kg_per_lap = 99


if __name__ == "__main__":
    unittest.main()
