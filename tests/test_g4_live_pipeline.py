"""G4 integration and failure tests: no PS5 or user storage."""
import socket
import struct
import sys
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))

from analytics_rules import driving_observations
from benchmark_g4_udp import run_benchmark
from live_service_090 import LiveTelemetryService090
from production_live_090 import ProductionLive090
from verified_facts import from_live_snapshot


class FakeStore:
    def __init__(self, profile="pilot-a"):
        self.profile = profile

    def active(self):
        return SimpleNamespace(profile_id=self.profile)


class FakeReceiver:
    def __init__(self, snapshot):
        self.snapshot = snapshot

    def latest(self):
        return self.snapshot


class G4LivePipelineTests(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore()
        self.context = SimpleNamespace(
            store=self.store, identity=SimpleNamespace(profile_id="pilot-a"),
            is_recording=lambda: False, _failed=False, _closed=False)
        self.live = ProductionLive090(context=self.context)
        self.live.receiver = FakeReceiver(SimpleNamespace(
            status="LIVE", session_uid="aabbccdd", player_car_index=1,
            generation=3, age_seconds=.05,
            data={"speed": 262, "rpm": 12000, "throttle": .8, "brake": 0.0},
            data_ages={"speed": .05, "rpm": .05, "throttle": .05, "brake": .05}))

    def test_verified_owner_and_same_snapshot_produce_observations(self):
        facts = self.live.latest_facts()
        self.assertEqual({f.channel for f in facts},
                         {"speed", "rpm", "throttle", "brake"})
        self.assertEqual({f.profile_key for f in facts}, {"pilot-a"})
        self.assertEqual({f.session_key for f in facts}, {"aabbccdd:1:3"})
        observations = driving_observations(facts)
        self.assertEqual([o.code for o in observations], ["THROTTLE"])
        self.assertEqual(observations[0].evidence_channels, ("throttle", "brake"))

    def test_switched_profile_closed_context_and_stale_source_fail_closed(self):
        self.store.profile = "pilot-b"
        self.assertEqual(self.live.latest_facts(), ())
        self.store.profile = "pilot-a"
        self.context._failed = True
        self.assertEqual(self.live.latest_facts(), ())
        self.context._failed = False
        self.live.receiver.snapshot.status = "СИГНАЛ ПОТЕРЯН"
        self.assertEqual(self.live.latest_facts(), ())
        self.live.receiver.snapshot.status = "LIVE"
        self.live.receiver.snapshot.age_seconds = 4.0
        self.assertEqual(self.live.latest_facts(), ())
        self.live.receiver.snapshot.age_seconds = .05
        self.context._closed = True
        self.assertEqual(self.live.latest_facts(), ())

    def test_old_pedals_not_refreshed_by_new_speed_packet(self):
        self.live.receiver.snapshot.data_ages["throttle"] = 2.0
        self.live.receiver.snapshot.data_ages["brake"] = 2.0
        result = self.live.latest_facts()
        self.assertEqual({f.channel for f in result}, {"speed", "rpm"})
        self.assertEqual(driving_observations(result), ())
        self.live.receiver.snapshot.data_ages["throttle"] = .5
        self.live.receiver.snapshot.data_ages["brake"] = .8
        result = self.live.latest_facts()
        self.assertEqual(
            {f.channel: round(f.age_seconds, 2) for f in result
             if f.channel in ("throttle", "brake")},
            {"throttle": .5, "brake": .8})

    def test_no_per_channel_timestamp_fails_closed(self):
        del self.live.receiver.snapshot.data_ages
        self.assertEqual(self.live.latest_facts(), ())

    def test_observations_reject_cross_session_and_missing_pedals(self):
        factset = self.live.latest_facts()
        self.assertEqual(driving_observations(tuple(
            f for f in factset if f.channel != "brake")), ())
        different = from_live_snapshot(
            SimpleNamespace(status="LIVE", data={"brake": .8}),
            session_key="different", profile_key="pilot-b",
            observed_at=10, now=10.1)
        self.assertEqual(driving_observations(factset + different), ())

    def test_rules_select_braking_and_neutral_only_from_pedals(self):
        for throttle, brake, expected in (
            (.8, .5, "BRAKING"), (.1, .1, "NEUTRAL_PEDALS"),
            (.6, .0, "THROTTLE")):
            with self.subTest(throttle=throttle, brake=brake):
                facts = from_live_snapshot(
                    SimpleNamespace(status="LIVE", data={
                        "throttle": throttle, "brake": brake}),
                    session_key="s", profile_key="p",
                    observed_at=10, now=10.1)
                self.assertEqual(driving_observations(facts)[0].code, expected)


class G4SyntheticBenchmarkTests(unittest.TestCase):
    def test_no_delay_and_slow_sink_both_keep_accounting_bounded(self):
        for delay in (0, 2):
            with self.subTest(delay=delay):
                result = run_benchmark(frames=40, sink_delay_ms=delay,
                                       capacity=64, timeout_seconds=5)
                self.assertEqual(result["frames_offered"], 40)
                self.assertEqual(result["callbacks_completed"], 40)
                self.assertTrue(result["single_receiver_thread"])
                self.assertTrue(result["shutdown_callback_called"])
                self.assertEqual(result["frames_dropped_by_synthetic_bounded_queue"], 0)
                self.assertIsNotNone(result["callback_ms_p95"])

    def test_queue_overflow_is_counted_not_silently_lost(self):
        result = run_benchmark(frames=200, sink_delay_ms=5,
                               capacity=2, timeout_seconds=5)
        self.assertEqual(result["callbacks_completed"],
                         result["frames_enqueued"])
        self.assertEqual(result["frames_dropped_by_synthetic_bounded_queue"],
                         200 - result["frames_enqueued"])
        self.assertGreater(result["frames_dropped_by_synthetic_bounded_queue"], 0)

    def test_invalid_benchmark_arguments_fail_fast(self):
        for kwargs in ({"frames": 0}, {"frames": 3001},
                       {"sink_delay_ms": -1}, {"sink_delay_ms": 21},
                       {"capacity": 0}, {"capacity": 5000}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    run_benchmark(**kwargs)


class G4ReceiverFailureTests(unittest.TestCase):
    def test_sink_error_stops_receiver_and_finalizer_owns_thread(self):
        import queue
        from benchmark_g4_udp import BoundedSocket, synthetic_packet
        fake = BoundedSocket(8)
        finished = threading.Event()
        names = []
        def failing_sink(packet, timestamp):
            names.append(threading.current_thread().name)
            raise OSError("simulated disk failure")
        def finalize():
            names.append(threading.current_thread().name)
            finished.set()
        live = LiveTelemetryService090(
            socket_factory=lambda: fake,
            on_valid_packet=failing_sink, on_receiver_stopped=finalize)
        try:
            live.start()
            fake.q.put(synthetic_packet())
            self.assertTrue(finished.wait(3))
            self.assertIn("simulated disk failure", live.error)
            self.assertEqual(len(names), 2)
            self.assertEqual(names[0], names[1])
            self.assertEqual(live.latest().data, {})
        finally:
            live.close()

    def test_join_timeout_keeps_socket_owner_until_worker_exits(self):
        from benchmark_g4_udp import BoundedSocket, synthetic_packet
        fake = BoundedSocket(8)
        entered = threading.Event()
        release = threading.Event()
        def blocking_sink(packet, timestamp):
            entered.set()
            release.wait(5)
        service = LiveTelemetryService090(
            socket_factory=lambda: fake, on_valid_packet=blocking_sink)
        competing = LiveTelemetryService090(
            socket_factory=lambda: BoundedSocket(8))
        try:
            service.start()
            fake.q.put(synthetic_packet())
            self.assertTrue(entered.wait(2))
            with self.assertRaisesRegex(RuntimeError, "did not stop safely"):
                service.close()
            with self.assertRaisesRegex(RuntimeError, "already owned"):
                competing.start()
        finally:
            release.set()
            service.close()
            competing.close()


if __name__ == "__main__":
    unittest.main()
