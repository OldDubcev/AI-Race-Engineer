"""Independent wire fixtures for setup decoder and existing LIVE ownership."""
import math
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from setup_telemetry import decode_setup, FIELDS
from live_protocol_090 import LiveAccumulator090, decode_packet


def sample(fmt=2026, player=23, uid=b"12345678"):
    p = bytearray({2025: 1133, 2026: 1233}[fmt])
    struct.pack_into("<H", p, 0, fmt)
    p[5:7] = bytes((1, 5))
    p[7:15] = uid
    struct.pack_into("<fI", p, 15, 12.5, 42)
    p[27] = player
    o = 29 + 50 * player
    p[o:o+4] = bytes((32, 28, 60, 55))
    struct.pack_into("<4f", p, o+4, -3.5, -2.0, .1, .2)
    p[o+20:o+29] = bytes((37, 19, 15, 9, 23, 50, 100, 54, 50))
    struct.pack_into("<4f", p, o+29, 21.5, 22.5, 23.5, 24.5)
    p[o+45] = 1
    struct.pack_into("<f", p, o+46, 40.5)
    return bytes(p)


class SetupTests(unittest.TestCase):
    def test_both_formats_and_last_slot(self):
        for fmt, player in ((2025, 21), (2026, 23)):
            s = decode_setup(sample(fmt, player))
            self.assertEqual(len(FIELDS), 20)
            self.assertEqual(s.player_index, player)
            self.assertEqual(s.frame_id, 42)
            self.assertEqual(s.session_time, 12.5)
            self.assertEqual(s.as_dict()["on_throttle_diff"], 60)
            self.assertEqual(s.as_dict()["front_brake_bias"], 54)
            self.assertEqual(s.as_dict()["rear_left_pressure"], 21.5)
            self.assertEqual(s.as_dict()["front_right_pressure"], 24.5)
            self.assertEqual(s.fuel_load_kg, 40.5)
            self.assertNotIn("engine_braking", s.as_dict())

    def test_bad_packets_and_blank_slot(self):
        p = sample()
        for offset, value in ((5, 2), (6, 6), (27, 24), (27, 0)):
            b = bytearray(p)
            b[offset] = value
            self.assertIsNone(decode_setup(bytes(b)))
        self.assertIsNone(decode_setup(p[:-1]))
        b = bytearray(p)
        struct.pack_into("<f", b, 29+50*23+29, math.nan)
        self.assertIsNone(decode_setup(bytes(b)))

    def test_2025_does_not_expand_live_protocol(self):
        self.assertIsNone(decode_packet(sample(2025, 21)))

    def test_freshness_and_owner_reset(self):
        a = LiveAccumulator090()
        self.assertTrue(a.ingest(sample(), 10))
        self.assertEqual(a.snapshot(10.1).data["setup"]["on_throttle_diff"], 60)
        bad = bytearray(sample())
        struct.pack_into("<f", bad, 29+50*23+29, 0)
        a.ingest(bytes(bad), 10.2)
        self.assertNotIn("setup", a.snapshot(10.3).data)
        a.ingest(sample(), 11)
        a.invalidate()
        self.assertNotIn("setup", a.snapshot(11.1).data)

    def test_setup_expiry_and_flashback(self):
        a = LiveAccumulator090()
        a.ingest(sample(), 10)
        self.assertNotIn("setup", a.snapshot(13.1).data)
        a.ingest(sample(), 14)
        f = bytearray(45)
        f[:2] = b"\xea\x07"
        f[5:7] = bytes((1, 3))
        f[7:15] = b"12345678"
        f[27] = 23
        f[29:33] = b"FLBK"
        a.ingest(bytes(f), 14.1)
        self.assertNotIn("setup", a.snapshot(14.2).data)
