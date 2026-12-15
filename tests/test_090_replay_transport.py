"""G3-B transport tests on temporary synthetic RAW; never use PS5 data."""
from contextlib import closing
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import time
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "ci"))
from simulate_f1_udp_090 import make_packets
from ui.replay_transport_090 import ReplayTransport090

def aero_fixture(mode, available=1):
    raw = bytearray(269)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = 16
    raw[7:15] = b"RACEUID1"
    raw[27] = 4
    start = 29 + 4 * 10
    raw[start] = mode
    raw[start + 1] = available
    raw[start + 8] = 1
    return bytes(raw)



class ReplayTransportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "f1.sqlite"
        self.allowed = True
        self.frames = list(make_packets(3))
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("create table packets(t real,b blob)")
            db.execute("create table snapshots(t real,state text)")
            for i, packet in enumerate(self.frames):
                db.execute("insert into packets values (?,?)",
                           (float(i // 2), zlib.compress(packet)))
            db.commit()
        self.transport = ReplayTransport090(
            self.path, profile_id="owned",
            authorize=lambda profile, path: (self.allowed and
                                             profile == "owned" and
                                             path == self.path))
        self.addCleanup(self.transport.close)

    def complete(self):
        for _ in range(300):
            event = self.transport.poll()
            if event is not None:
                return event
            time.sleep(.005)
        self.fail("Replay background worker stalled")

    def test_async_open_stream_no_duplicates_across_time_boundaries(self):
        self.assertTrue(self.transport.start())
        opened = self.complete()
        self.assertEqual(opened["count"], len(self.frames))
        self.assertEqual(opened["duration"], 2.0)
        self.transport.clock.playing = True
        self.assertTrue(self.transport.tick(0.5))
        first = self.complete()
        self.assertEqual(first["consumed"], 2)
        self.assertEqual(first["frame"].sequence, 2)
        self.assertTrue(self.transport.tick(.5))
        next_result = self.complete()
        self.assertEqual(next_result["consumed"], 2)
        self.assertEqual(next_result["frame"].sequence, 4)
        self.assertTrue(self.transport.tick(1.0))
        last = self.complete()
        self.assertEqual(last["consumed"], 2)
        self.assertEqual(last["frame"].sequence, 6)

    def test_verified_car_fields_and_seek_clears_previous_context(self):
        self.transport.start()
        self.complete()
        self.transport.clock.playing = True
        self.transport.tick(.5)
        result = self.complete()
        # Raw CarTelemetry fields may or may not arrive in each two-packet
        # slice; never replace unavailable sensor values with invented zero.
        self.assertIsInstance(result["car"], dict)
        self.assertTrue(set(result["car"]).issubset({
            "speed", "rpm", "gear", "position", "lap", "age",
            "fuel", "reserve", "ers", "throttle", "brake",
            "lastlap", "current", "compound", "wear",
            "surface", "inner",
        }))
        self.assertTrue(self.transport.seek(1.0))
        after_seek = self.complete()
        self.assertEqual(after_seek["car"], {})
        self.assertIsNone(after_seek["frame"])

    def test_aero_state_transitions_and_seek_reset(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("delete from packets")
            for t, mode, available in ((0.0, 0, 1),
                                       (0.5, 1, 0),
                                       (1.0, 1, 1),
                                       (1.5, 0, 0)):
                db.execute("insert into packets values (?,?)",
                           (t, zlib.compress(aero_fixture(mode, available))))
            db.commit()
        self.transport.start()
        self.complete()
        self.transport.clock.playing = True
        self.transport.tick(.6)
        first = self.complete()
        self.assertEqual(first["aero"]["mode"], "straight")
        self.assertFalse(first["aero"]["available"])
        self.assertEqual(len(first["aero_transitions"]), 1)
        self.assertEqual(first["aero_transitions"][0].previous_mode, "corner")
        self.transport.tick(.5)
        second = self.complete()
        self.assertEqual(second["aero_transitions"], ())
        self.transport.tick(.5)
        third = self.complete()
        self.assertEqual(third["aero"]["mode"], "corner")
        self.assertEqual(len(third["aero_transitions"]), 1)
        self.assertTrue(self.transport.seek(.5))
        cleared = self.complete()
        self.assertIsNone(cleared["aero"])
        self.assertEqual(cleared["aero_transitions"], ())
        self.transport.clock.playing = True
        self.transport.tick(.1)
        replayed = self.complete()
        self.assertEqual(replayed["aero"]["mode"], "straight")
        self.assertEqual(replayed["aero_transitions"], ())

    def test_seek_pause_speed_and_revoke(self):
        self.transport.start()
        self.complete()
        self.assertTrue(self.transport.seek(1))
        self.complete()
        self.assertEqual(self.transport.clock.seconds, 1)
        self.transport.clock.set_speed(2)
        self.transport.clock.playing = True
        self.assertTrue(self.transport.tick(.25))
        self.assertEqual(self.complete()["frame"].capture_seconds, 1.0)
        self.allowed = False
        self.assertTrue(self.transport.tick(.25))
        with self.assertRaises(Exception):
            self.complete()
        self.assertFalse(self.transport.clock.seconds < 1)

    def test_duplicate_timestamps_dont_repeat(self):
        self.transport.start()
        self.complete()
        self.transport.clock.playing = True
        self.transport.tick(.1)
        self.assertEqual(self.complete()["consumed"], 2)
        self.transport.tick(.1)
        self.assertEqual(self.complete()["consumed"], 0)
        self.transport.tick(.8)
        self.assertEqual(self.complete()["consumed"], 2)


if __name__ == "__main__":
    unittest.main()
