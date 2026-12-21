"""Release gate: deterministic, decoded 2026-shaped UDP frames -> live advice.

Strictly SYNTHETIC packet fixture. It does not open a socket, use profiles,
archive raw telemetry, or represent evidence from a physical PS5.
"""
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "ci")]
from simulate_f1_udp_090 import make_packets, PLAYER
from live_protocol_090 import LiveAccumulator090
from verified_facts import from_live_snapshot
from live_race_context import LiveRaceContext
from live_engineer_feed import LiveEngineerFeed
from engineer_preferences import select_messages


def trend_packets(elapsed):
    """Maintain continuous packets, change values only on lap boundaries."""
    index = min(int(elapsed // 18), 3)
    battery = (75, 58, 42, 29)[index]
    fuel = (15, 13, 11, 8)[index]
    tyre_wear = (25, 29, 34, 40)[index]
    for raw in make_packets(elapsed):
        packet = bytearray(raw)
        if packet[6] == 7:
            offset = 29 + PLAYER * 59
            struct.pack_into("<f", packet, offset + 5, fuel)
            struct.pack_into("<f", packet, offset + 37, battery * 40_000)
        if packet[6] == 10:
            offset = 29 + PLAYER * 46
            struct.pack_into("<4f", packet, offset, *([tyre_wear] * 4))
        yield bytes(packet)


def run_trends(*, gap=False):
    """Bounded 10Hz-like updates over 4 lap boundaries, no wall clock sleeps."""
    receiver = LiveAccumulator090()
    context = LiveRaceContext()
    feed = LiveEngineerFeed()
    emitted = []
    for tick in range(0, 111):  # 0..55s every 500 ms, covers lap 3,4,5,6
        elapsed = tick / 2.0
        # A dropped interval must invalidate the preceding history.
        if gap and 26 <= elapsed <= 32:
            context.update((), now=100 + elapsed)
            feed.update((), now=100 + elapsed)
            continue
        stamp = 100 + elapsed
        for packet in trend_packets(elapsed):
            assert receiver.ingest(packet, now=stamp)
        snapshot = receiver.snapshot(now=stamp + .01)
        facts = from_live_snapshot(
            snapshot, session_key=f"{snapshot.session_uid}:{snapshot.player_car_index}:{snapshot.generation}",
            profile_key="synthetic-pilot",
            observed_at=stamp, now=stamp + .01)
        state = context.update(facts, now=stamp + .01)
        emitted.extend(feed.update(facts, now=stamp + .01, context_state=state))
    return receiver, context, feed, emitted


class CandidateUdpEngineerTests(unittest.TestCase):
    def test_real_decoder_generates_three_distinct_context_advice_codes(self):
        receiver, context, feed, emitted = run_trends()
        expected = {"FUEL_TREND", "ERS_DECLINING", "TYRE_WEAR_RISING"}
        self.assertEqual({m.code for m in emitted}, expected)
        self.assertEqual({m.code for m in select_messages(feed.messages, mode="all", now=155)}, expected)
        self.assertEqual([m.code for m in select_messages(feed.messages, mode="important", now=155)],
                         ["FUEL_TREND"])
        self.assertEqual(select_messages(feed.messages, mode="silent", now=155), ())
        self.assertTrue(all(m.evidence and "не подтверждены" in m.text for m in emitted))
        self.assertEqual(context.snapshot().current_lap, 6)
        self.assertEqual(receiver.snapshot(now=155).status, "LIVE")

    def test_packet_gap_prevents_cross_gap_comparisons(self):
        _, _, _, emitted = run_trends(gap=True)
        self.assertEqual(emitted, [])

    def test_no_fake_predictions_from_trend_fixture(self):
        _, _, _, emitted = run_trends()
        self.assertTrue(all("Пит-окно не рассчитано" in m.text
                            or "до финиша" in m.text
                            or "восстановления ERS" in m.text for m in emitted))


if __name__ == "__main__":
    unittest.main()
