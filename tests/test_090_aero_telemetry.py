"""2026 Active Aero: exact player-car layout and observed-only changes."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from aero_telemetry_090 import (
    decode_active_aero_2026, AeroTransitionTracker090,
)


def packet(*, mode=0, available=1, regulations=1, index=4,
           uid=b"RACEUID1", distance=150, version=1):
    raw = bytearray(269)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = version
    raw[6] = 16
    raw[7:15] = uid
    raw[27] = index
    if 0 <= index < 24:
        offset = 29 + index * 10
        raw[offset] = mode
        raw[offset + 1] = available
        struct.pack_into("<H", raw, offset + 2, distance)
        raw[offset + 8] = regulations
    return bytes(raw)


class ActiveAeroTests(unittest.TestCase):
    def test_extracts_only_player_mode_and_activation_distance(self):
        obs = decode_active_aero_2026(
            packet(mode=1, available=0, distance=230), capture_seconds=1.5)
        self.assertEqual(obs.mode, "straight")
        self.assertFalse(obs.available)
        self.assertEqual(obs.activation_distance_m, 230)
        self.assertEqual(obs.player_car_index, 4)
        self.assertEqual(obs.capture_seconds, 1.5)

    def test_2026_udp_format_does_not_imply_2026_regulations(self):
        self.assertIsNone(decode_active_aero_2026(
            packet(regulations=0, mode=1), capture_seconds=1))

    def test_rejects_bad_flags_size_header_uid_index_and_time(self):
        invalids = (
            packet(mode=2), packet(available=4), packet(regulations=2),
            packet()[:-1], packet(version=2), packet(uid=b"\0" * 8),
            packet(index=24), packet()[:6] + b"\x06" + packet()[7:],
        )
        for raw in invalids:
            with self.subTest(length=len(raw), data=raw[:8]):
                self.assertIsNone(decode_active_aero_2026(
                    raw, capture_seconds=1))
        for t in (float("nan"), -1, "1", True):
            with self.subTest(time=t):
                self.assertIsNone(decode_active_aero_2026(
                    packet(), capture_seconds=t))

    def test_transitions_only_on_verified_mode_switch(self):
        tracker = AeroTransitionTracker090()
        values = [decode_active_aero_2026(packet(mode=m),
                                          capture_seconds=i * .1)
                  for i, m in enumerate((0, 0, 1, 1, 0))]
        self.assertIsNone(tracker.observe(values[0]))
        self.assertIsNone(tracker.observe(values[1]))
        switched = tracker.observe(values[2])
        self.assertEqual((switched.previous_mode, switched.current_mode),
                         ("corner", "straight"))
        self.assertIsNone(tracker.observe(values[3]))
        switched_back = tracker.observe(values[4])
        self.assertEqual((switched_back.previous_mode, switched_back.current_mode),
                         ("straight", "corner"))

    def test_gap_identity_change_and_seek_do_not_invent_transitions(self):
        tracker = AeroTransitionTracker090(max_gap_seconds=1)
        def obs(mode, seconds, uid=b"RACEUID1", index=4):
            return decode_active_aero_2026(
                packet(mode=mode, uid=uid, index=index),
                capture_seconds=seconds)
        self.assertIsNone(tracker.observe(obs(0, 0)))
        self.assertIsNone(tracker.observe(obs(1, 4)))
        self.assertIsNone(tracker.observe(obs(0, 4.1, uid=b"RACEUID2")))
        self.assertIsNone(tracker.observe(obs(1, 4.2, index=2)))
        self.assertIsNone(tracker.observe(obs(0, 1)))
        tracker.reset()
        self.assertIsNone(tracker.observe(obs(1, 1.1)))

    def test_2015_drs_packet_is_not_claimed_as_active_aero(self):
        # Even the 2026 legacy CarTelemetry packet ID 6 carries a DRS
        # byte. It must not be interpreted as CarTelemetry2 Active Aero.
        raw = bytearray(packet())
        raw[6] = 6
        self.assertIsNone(decode_active_aero_2026(
            bytes(raw), capture_seconds=0))


if __name__ == "__main__":
    unittest.main()
