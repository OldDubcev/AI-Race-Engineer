"""G4 measured fields: source freshness, owner consistency and unknowns."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from measured_race_status import measured_race_status
from verified_facts import from_live_snapshot


def make(data, ages=None, session="session", profile="profile"):
    snapshot = SimpleNamespace(
        status="LIVE", data=data,
        data_ages=ages if ages is not None else {k: .1 for k in data})
    return from_live_snapshot(
        snapshot, session_key=session, profile_key=profile,
        observed_at=9.9, now=10.0)


class MeasuredRaceStatusTests(unittest.TestCase):
    def test_observed_fuel_ers_lap_and_tyre_age(self):
        facts = make({"fuel": 23.5, "ers": .425, "age": 7,
                      "lastlap": 94421, "lap": 11})
        s = measured_race_status(facts)
        self.assertEqual(s.fuel_kg, 23.5)
        self.assertAlmostEqual(s.ers_percent, 42.5)
        self.assertEqual(s.tyre_age_laps, 7)
        self.assertEqual(s.last_lap_ms, 94421)
        self.assertEqual(s.lap, 11)
        self.assertEqual(s.confidence, "measured")
        self.assertEqual(s.evidence_channels,
                         ("fuel", "ers", "age", "lastlap", "lap"))

    def test_missing_and_stale_channels_are_unknown(self):
        facts = make({"fuel": 12.5, "ers": .8, "lastlap": 0},
                     {"fuel": 2.0, "ers": .1, "lastlap": .1})
        s = measured_race_status(facts)
        self.assertIsNone(s.fuel_kg)
        self.assertIsNone(s.last_lap_ms)
        self.assertAlmostEqual(s.ers_percent, 80)
        self.assertEqual(s.evidence_channels, ("ers",))

    def test_bad_bounds_do_not_become_fake_measured_state(self):
        facts = make({"ers": 1.5, "fuel": -5, "lastlap": 0,
                      "lap": 0, "age": -1})
        self.assertIsNone(measured_race_status(facts))

    def test_different_session_or_profile_is_rejected(self):
        left = make({"fuel": 20})
        right = make({"ers": .7}, session="other")
        self.assertIsNone(measured_race_status(left + right))
        right = make({"ers": .7}, profile="other")
        self.assertIsNone(measured_race_status(left + right))

    def test_duplicate_channel_not_silently_overwritten(self):
        facts = make({"fuel": 15})
        self.assertIsNone(measured_race_status(facts + facts))

    def test_no_unverified_strategy_fields_present(self):
        s = measured_race_status(make({"fuel": 18, "ers": .2}))
        for unsupported in ("pit_window", "fuel_forecast", "tyre_life",
                            "strategy_recommendation", "valid_lap"):
            self.assertFalse(hasattr(s, unsupported))

    def test_real_accumulator_per_channel_staleness(self):
        from live_protocol_090 import LiveAccumulator090, EXPECTED
        import struct
        def packet(kind):
            raw = bytearray(EXPECTED[kind])
            raw[:2] = b"\xea\x07"
            raw[5] = 1
            raw[6] = kind
            struct.pack_into("<Q", raw, 7, 123)
            raw[27] = 0
            return raw
        acc = LiveAccumulator090()
        car_status = packet(7)
        struct.pack_into("<f", car_status, 29 + 5, 17.2)
        struct.pack_into("<f", car_status, 29 + 37, 20_000)
        self.assertTrue(acc.ingest(bytes(car_status), now=1))
        telemetry = packet(6)
        self.assertTrue(acc.ingest(bytes(telemetry), now=2.5))
        snap = acc.snapshot(now=2.6)
        facts = from_live_snapshot(
            snap, session_key="123:0:1", profile_key="owner",
            observed_at=2.6 - snap.age_seconds, now=2.6)
        s = measured_race_status(facts)
        # The packet-7 tyre age is stale too; the latest packet was a
        # different family and must not refresh any of these channels.
        self.assertIsNone(s)
        self.assertNotIn("fuel", [f.channel for f in facts])
        self.assertNotIn("ers", [f.channel for f in facts])


if __name__ == "__main__":
    unittest.main()
