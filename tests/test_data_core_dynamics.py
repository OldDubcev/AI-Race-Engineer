"""Synthetic offset, freshness and shared LIVE/Replay decoding checks."""
import math
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from dynamics_telemetry import decode_dynamics
from live_protocol_090 import LiveAccumulator090, decode_packet
from verified_facts import from_live_snapshot


def packet(p, player=23):
    b = bytearray({0:1325, 2:1399, 6:1448, 13:273}[p])
    b[:2] = bytes((234,7))
    b[5:7] = bytes((1,p))
    b[7:15] = b"ARESIM94"
    b[27] = player
    return b


class DataCoreTests(unittest.TestCase):
    def test_motion_last_player_quantized_g(self):
        b = packet(0)
        o = 29+23*54
        struct.pack_into("<3f", b, o, 10,20,30)
        struct.pack_into("<3h", b, o+36, -1500, 2500, 1000)
        struct.pack_into("<f", b, o+42, .5)
        d = decode_dynamics(bytes(b))
        self.assertEqual(d["world_x"], 10)
        self.assertEqual(d["g_lateral"], -1.5)
        self.assertEqual(d["g_longitudinal"], 2.5)
        self.assertEqual(d["yaw"], .5)

    def test_motion_ex_order_and_offsets(self):
        b = packet(13)
        struct.pack_into("<4f", b, 29+64, 1,2,3,4)
        struct.pack_into("<f", b, 29+168, .25)
        struct.pack_into("<f", b, 29+204, .5)
        d = decode_dynamics(bytes(b))
        self.assertEqual(d["wheel_slip_ratio_rl"], 1)
        self.assertEqual(d["wheel_slip_ratio_fr"], 4)
        self.assertEqual(d["front_wheels_angle"], .25)
        self.assertEqual(d["chassis_yaw"], .5)

    def test_lap_distance_and_telemetry(self):
        b = packet(2)
        o = 29+23*57
        struct.pack_into("<f", b, o+20, -15)
        b[o+36:o+38] = bytes((2,1))
        d = decode_dynamics(bytes(b))
        self.assertEqual(d["lap_distance"], -15)
        self.assertEqual(d["sector"], 2)
        self.assertEqual(d["lap_invalid"], 1)
        t = packet(6)
        o = 29+23*59
        struct.pack_into("<f", t, o+6, -.5)
        struct.pack_into("<4H", t, o+22, 100,200,300,400)
        struct.pack_into("<4f", t, o+39, 21,22,23,24)
        d = decode_dynamics(bytes(t))
        self.assertEqual(d["steer"], -.5)
        self.assertEqual(d["brake_temperature_fr"], 400)
        self.assertEqual(d["tyre_pressure_fl"], 23)

    def test_bad_value_clears_and_facts_have_real_age(self):
        b = packet(13)
        struct.pack_into("<f", b, 29+168, .25)
        a = LiveAccumulator090()
        a.ingest(bytes(b), 10)
        s = a.snapshot(10.2)
        self.assertEqual(s.data["front_wheels_angle"], .25)
        f = from_live_snapshot(s, session_key="s", profile_key="p",
                               observed_at=10, now=10.2)
        self.assertTrue(any(x.channel=="front_wheels_angle" and x.unit=="rad" for x in f))
        struct.pack_into("<f", b, 29+168, math.nan)
        a.ingest(bytes(b), 10.3)
        self.assertNotIn("front_wheels_angle", a.snapshot(10.4).data)
        self.assertEqual(decode_dynamics(bytes(b)[:-1]), {})
        a.invalidate()
        self.assertEqual(a.snapshot(10.5).data, {})

    def test_shared_decoder_matches_raw_packet(self):
        b = bytes(packet(13))
        self.assertEqual(decode_packet(b)[3], decode_dynamics(b))
