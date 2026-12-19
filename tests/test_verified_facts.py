"""Safety and freshness contract for the initial G4 read-only fact model."""
import math
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from verified_facts import from_live_snapshot


def facts(data, *, status="LIVE", observed_at=10.0, now=10.2):
    return from_live_snapshot(SimpleNamespace(status=status, data=data),
                              session_key="verified-session",
                              profile_key="verified-profile",
                              observed_at=observed_at, now=now)


class VerifiedFactsTests(unittest.TestCase):
    def test_only_known_finite_fields_are_emitted(self):
        result = facts({"speed": 260, "throttle": .65, "brake": True,
                        "rpm": math.inf, "mystery": 999})
        self.assertEqual([(f.channel, f.value, f.unit) for f in result],
                         [("speed", 260.0, "km/h"),
                          ("throttle", .65, "fraction")])
        self.assertEqual(result[0].source, "LIVE")
        self.assertEqual(result[0].confidence, "measured")
        self.assertEqual(result[0].provenance, "validated-live-snapshot")
        self.assertAlmostEqual(result[0].age_seconds, .2)

    def test_stale_wrong_source_and_clock_anomaly_are_unknown(self):
        for kwargs in ({"status": "СИГНАЛ ПОТЕРЯН"},
                       {"status": "REPLAY"},
                       {"status": "ОЖИДАНИЕ UDP"},
                       {"observed_at": 5.0},
                       {"observed_at": 11.0},
                       {"now": float("nan")}):
            with self.subTest(kwargs=kwargs):
                self.assertEqual(facts({"speed": 200}, **kwargs), ())

    def test_malformed_and_unavailable_data_fail_closed(self):
        self.assertEqual(facts(None), ())
        self.assertEqual(facts({"speed": float("nan"), "throttle": 1.2,
                                "brake": -0.1, "position": -1}), ())
        self.assertEqual(facts({"speed": "200", "gear": True}), ())

    def test_provenance_identity_is_required(self):
        snapshot = SimpleNamespace(status="LIVE", data={"speed": 200})
        for identity in ("", "  ", None):
            with self.subTest(identity=identity):
                with self.assertRaises(ValueError):
                    from_live_snapshot(snapshot, session_key=identity,
                                       profile_key="profile",
                                       observed_at=10, now=10)
        with self.assertRaises(ValueError):
            from_live_snapshot(snapshot, session_key="session",
                               profile_key="", observed_at=10, now=10)

    def test_result_is_immutable_and_does_not_mutate_source(self):
        data = {"speed": 200}
        emitted = facts(data)
        data["speed"] = 70
        self.assertEqual(emitted[0].value, 200)
        with self.assertRaises(AttributeError):
            emitted[0].value = 70

    def test_invalid_freshness_limit_rejected(self):
        snapshot = SimpleNamespace(status="LIVE", data={"speed": 200})
        for threshold in (0, -1, math.inf, float("nan"), True):
            with self.subTest(threshold=threshold):
                with self.assertRaises(ValueError):
                    from_live_snapshot(snapshot, session_key="s",
                                       profile_key="p", observed_at=1, now=1,
                                       max_age_seconds=threshold)


if __name__ == "__main__":
    unittest.main()
