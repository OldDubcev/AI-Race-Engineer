"""G3-C4: deterministic clean-player tests on temporary owned SQLite archives."""
from contextlib import closing
import gc
from pathlib import Path
import hashlib
import sqlite3
import struct
import sys
import tempfile
import time
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from ui.replay_clean_transport_090 import CleanReplayTransport090
from replay_stream_090 import ReplayTimelineError090


def data_packet(game_seconds, *, gear=3, aero=None, uid=b"RACEUID1"):
    if aero is None:
        packet = bytearray(1448)
        packet_id = 6
        offset = 29 + 4 * 59
        packet[offset + 15] = gear
        struct.pack_into("<H", packet, offset, 200 + gear)
    else:
        packet = bytearray(269)
        packet_id = 16
        offset = 29 + 4 * 10
        packet[offset] = aero
        packet[offset + 1] = 1
        packet[offset + 8] = 1
    struct.pack_into("<H", packet, 0, 2026)
    packet[5] = 1
    packet[6] = packet_id
    packet[7:15] = uid
    struct.pack_into("<fII", packet, 15, game_seconds, 4, 4)
    packet[27] = 4
    return bytes(packet)


def flashback(game_seconds, target):
    packet = bytearray(45)
    struct.pack_into("<H", packet, 0, 2026)
    packet[5] = 1
    packet[6] = 3
    packet[7:15] = b"RACEUID1"
    struct.pack_into("<fII", packet, 15, game_seconds, 4, 4)
    packet[27] = 4
    packet[29:33] = b"FLBK"
    struct.pack_into("<If", packet, 33, 0, target)
    return bytes(packet)


class CleanReplayTransportTests(unittest.TestCase):
    def setUp(self):
        # A previous real-Tk integration test can leave image objects
        # pending cyclic collection. Finalize them on the main test thread,
        # not while this suite later decompresses in a worker thread.
        gc.collect()
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.path = Path(self.home.name) / "owned.sqlite"
        self.allowed = True
        self.transport = CleanReplayTransport090(
            self.path, profile_id="pilot",
            authorize=lambda pid, p: (
                self.allowed and pid == "pilot" and p == self.path))
        self.addCleanup(self.transport.close)

    def store(self, records):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
            db.execute("CREATE TABLE packets(t REAL,b BLOB)")
            for i, raw in enumerate(records):
                db.execute("INSERT INTO packets VALUES (?,?)",
                           (i * .1, zlib.compress(raw)))
            db.commit()

    def result(self):
        for _ in range(500):
            answer = self.transport.poll()
            if answer is not None:
                return answer
            time.sleep(.005)
        self.fail("Background clean Replay did not finish")

    def test_removed_branch_never_reenters_clean_playback(self):
        # Original branch gear=7 at game time 3 is discarded.
        # Replacement branch gear=2 at game time 3 must win.
        self.store([
            data_packet(1, gear=3),
            data_packet(2, gear=4),
            data_packet(3, gear=7),
            flashback(3, 2.5),
            data_packet(4.1, gear=7),  # > FLBK target+1, transitional tail
            data_packet(2.5, gear=2),
            data_packet(3, gear=2),
            data_packet(4, gear=5),
        ])
        before = hashlib.sha256(self.path.read_bytes()).digest()
        self.assertTrue(self.transport.start())
        result = self.result()
        self.assertEqual(result["mode"], "clean")
        self.assertEqual(result["count"], 5)
        self.assertEqual(result["flashbacks"], 1)
        self.assertEqual(result["duration"], 3.0)
        timings = result["load_timings_ms"]
        self.assertEqual(set(timings), {
            "index_ms", "cursor_ms", "events_ms", "setup_ms", "total_ms"})
        self.assertTrue(all(0 <= value < float("inf") for value in timings.values()))
        self.assertAlmostEqual(
            timings["total_ms"],
            sum(timings[key] for key in ("index_ms", "cursor_ms",
                                         "events_ms", "setup_ms")), places=4)
        self.assertTrue(self.transport.seek(2.0))  # game clock at 3
        sought = self.result()
        self.assertEqual(sought["car"].get("gear"), 2)
        self.assertEqual(sought["frame"].sequence, 7)
        self.transport.clock.playing = True
        self.transport.tick(1)
        played = self.result()
        self.assertEqual(played["car"].get("gear"), 5)
        self.assertEqual(played["frame"].sequence, 8)
        self.assertTrue(played["end"])
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), before)

    def test_clean_aero_has_no_switch_from_discarded_branch_or_seek(self):
        self.store([
            data_packet(1, aero=0),
            data_packet(2, aero=1),  # old activation discarded
            flashback(2, 1.5),
            data_packet(1.5, aero=0),
            data_packet(2, aero=0),  # replacement stays corner
            data_packet(3, aero=1),  # only this activates
        ])
        self.transport.start()
        self.result()
        self.transport.clock.playing = True
        self.transport.tick(2)
        result = self.result()
        self.assertEqual(result["aero"]["mode"], "straight")
        self.assertEqual(len(result["aero_transitions"]), 1)
        self.assertEqual(result["aero_transitions"][0].capture_seconds, .5)
        self.assertTrue(self.transport.seek(.5))
        self.result()
        self.transport.clock.playing = True
        self.transport.tick(.25)
        after = self.result()
        self.assertEqual(after["aero_transitions"], ())

    def test_dense_replay_seek_uses_bounded_recent_context(self):
        # Real PS5 F1 25 files can exceed 2048 packets in 2 game seconds.
        # Such a seek must remain usable without fabricating old data.
        self.store([data_packet(0, gear=3)] +
                   [data_packet(1.0 + i / 4000, gear=4)
                    for i in range(2300)] +
                   [data_packet(2.5, gear=6)])
        self.transport.start()
        self.result()
        self.assertTrue(self.transport.seek(1.9))
        restored = self.result()
        self.assertTrue(restored["seek_partial"])
        self.assertLessEqual(restored["position"], 1.9)
        self.assertEqual(restored["car"].get("gear"), 4)
        self.assertTrue(self.transport.seek(2.5))
        restored = self.result()
        self.assertEqual(restored["car"].get("gear"), 6)

    def test_removed_branch_seam_does_not_invent_aero_transition(self):
        # Two adjacent retained game-time observations can be separated
        # by discarded RAW frames; crossing that seam is not a switch.
        self.store([
            data_packet(1, aero=0),
            data_packet(2, aero=1),  # discarded after rewind to 1.5
            flashback(2, 1.5),
            data_packet(1.5, aero=1),  # first NEW branch: baseline only
            data_packet(2, aero=1),
            data_packet(3, aero=0),    # measured switch in current branch
        ])
        self.transport.start()
        self.result()
        self.transport.clock.playing = True
        self.transport.tick(2)
        result = self.result()
        self.assertEqual(len(result["aero_transitions"]), 1)
        self.assertEqual(result["aero_transitions"][0].previous_mode, "straight")
        self.assertEqual(result["aero_transitions"][0].current_mode, "corner")

    def test_denies_foreign_or_revoked_archive_access(self):
        self.store([data_packet(1), data_packet(2)])
        self.allowed = False
        self.transport.start()
        with self.assertRaises(ReplayTimelineError090):
            self.result()
        self.assertFalse((self.path.parent / "owned.sqlite-wal").exists())

    def test_empty_or_unresolved_clean_history_refused(self):
        self.store([data_packet(1), flashback(1, .5),
                    data_packet(3)])
        self.transport.start()
        with self.assertRaises(ReplayTimelineError090):
            self.result()


if __name__ == "__main__":
    unittest.main()
