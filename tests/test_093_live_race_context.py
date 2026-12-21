"""ARE 0.9.3 G4-A: context must be bounded and conservative under UDP faults."""
from pathlib import Path
import math
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from verified_facts import from_live_snapshot
from live_race_context import LiveRaceContext


def sample(lap, *, t, fuel=30., ers=.40, profile="pilot", session="uid:1:1",
           include_lap=True, lagged_fuel=False):
    data = {"fuel": fuel, "ers": ers}
    if include_lap:
        data["lap"] = lap
    ages = {key: .1 for key in data}
    if lagged_fuel:
        ages["fuel"] = .9
    return from_live_snapshot(
        SimpleNamespace(status="LIVE", data=data, data_ages=ages,
                        ers_unit="fraction"),
        session_key=session, profile_key=profile,
        observed_at=t - .1, now=t)


class G4LiveContextTests(unittest.TestCase):
    def test_only_one_anchor_per_lap_under_high_frequency_polls(self):
        c = LiveRaceContext(capacity=4)
        for t in (10, 10.1, 10.2, 10.3, 10.4):
            c.update(sample(3, t=t), now=t)
        self.assertEqual(len(c.snapshot().boundaries), 1)
        self.assertEqual(c.snapshot().current_lap, 3)
        self.assertEqual(c.snapshot().evidence_quality, "boundary-observations-only")

    def test_bounded_samples_and_observed_not_green_fuel_deltas(self):
        c = LiveRaceContext(capacity=4, max_gap_s=15)
        for n in range(1, 9):
            c.update(sample(n, t=n * 12.0, fuel=30 - n * 1.5),
                     now=n * 12.0)
        s = c.snapshot()
        self.assertEqual([x.lap for x in s.boundaries], [5, 6, 7, 8])
        self.assertEqual(s.observed_fuel_deltas_kg, (1.5, 1.5, 1.5))
        self.assertFalse(hasattr(s, "forecast_kg"))
        self.assertFalse(hasattr(s, "pit_window"))
        self.assertEqual(s.evidence_quality, "boundary-observations-only")

    def test_session_profile_switch_replaces_history(self):
        c = LiveRaceContext()
        c.update(sample(1, t=10), now=10)
        state = c.update(sample(2, t=20, profile="new"), now=20)
        self.assertEqual(len(state.boundaries), 1)
        self.assertEqual(state.profile_key, "new")
        state = c.update(sample(1, t=21, profile="new", session="different"), now=21)
        self.assertEqual(state.session_key, "different")
        self.assertEqual(len(state.boundaries), 1)

    def test_flashback_and_missing_lap_cannot_bridge_rate(self):
        c = LiveRaceContext(max_gap_s=15)
        for lap,t in ((4,10),(5,20),(6,30)):
            c.update(sample(lap,t=t),now=t)
        self.assertEqual(len(c.snapshot().observed_fuel_deltas_kg), 0)
        c.update(sample(3,t=40),now=40)
        self.assertEqual([a.lap for a in c.snapshot().boundaries], [3])
        self.assertEqual(c.snapshot().observed_fuel_deltas_kg, ())
        c.update(sample(7,t=50),now=50)
        self.assertEqual([a.lap for a in c.snapshot().boundaries], [7])
        self.assertEqual(c.snapshot().observed_fuel_deltas_kg, ())

    def test_out_of_order_lap_timestamp_clears_previous(self):
        c = LiveRaceContext(max_gap_s=15)
        c.update(sample(2,t=20),now=20)
        c.update(sample(3,t=22),now=22)
        state = c.update(sample(4,t=21.5),now=22.3)
        self.assertEqual([a.lap for a in state.boundaries], [4])
        self.assertEqual(state.observed_fuel_deltas_kg, ())

    def test_loss_of_signal_clears_history(self):
        c = LiveRaceContext()
        c.update(sample(1,t=10),now=10)
        self.assertEqual(c.update((),now=11).reset_reason, "signal-unavailable")
        self.assertEqual(c.snapshot().boundaries, ())
        self.assertIsNone(c.snapshot().session_key)

    def test_bad_field_age_is_not_trusted(self):
        c = LiveRaceContext(max_field_age_s=.5)
        s = c.update(sample(1,t=10,lagged_fuel=True),now=10)
        # Fuel was not recorded at the lap boundary; no valid rate claim.
        self.assertIsNone(s.boundaries[0].fuel_kg)
        self.assertIn("lap", s.boundaries[0].evidence)
        self.assertNotIn("fuel", s.boundaries[0].evidence)

    def test_mixed_owner_and_invalid_fields_fail_closed(self):
        c = LiveRaceContext()
        left = sample(1,t=10)
        right = sample(1,t=10,profile="intruder")
        self.assertEqual(c.update(left + right,now=10).reset_reason, "mixed-session")
        self.assertEqual(c.snapshot().boundaries, ())
        self.assertEqual(c.update(left + left,now=10.4).reset_reason, "duplicate-channel")
        self.assertEqual(c.snapshot().boundaries, ())

    def test_missing_lap_must_not_fake_completed_lap(self):
        c = LiveRaceContext()
        s = c.update(sample(1,t=10,include_lap=False),now=10)
        self.assertEqual(s.boundaries, ())
        self.assertEqual(s.reset_reason,"lap-unavailable")

    def test_clock_anomalies_and_capacity_validation(self):
        for args in ({"capacity":2},{"capacity":129},{"max_gap_s":0},
                     {"max_field_age_s":math.inf}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                LiveRaceContext(**args)
        c = LiveRaceContext()
        c.update(sample(1,t=10),now=10)
        self.assertEqual(c.update(sample(2,t=11),now=float("nan")).reset_reason,
                         "clock-invalid")
        self.assertEqual(c.snapshot().boundaries, ())


if __name__ == "__main__":
    unittest.main()
