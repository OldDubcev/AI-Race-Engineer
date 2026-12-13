"""G3-A deterministic cursor tests: no sockets, user records, or production writes."""
from contextlib import closing
from pathlib import Path
import hashlib
import sqlite3
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))

from simulate_f1_udp_090 import make_packets
from replay_stream_090 import (
    ReplayPacketCursor090, ReplayPlaybackClock090, ReplayTimelineError090,
)


class ReplayStreamTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.path = Path(self.home.name) / "record.sqlite"
        self.accept = True
        self.guard = lambda profile, path: self.accept and profile == "owner" and path == self.path
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE packets(t REAL,b BLOB)")
            db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
            for t, packet in enumerate(make_packets(3)):
                db.execute("INSERT INTO packets VALUES (?,?)",
                           (float(t) / 10, zlib.compress(packet)))
            db.commit()

    def test_seek_and_bounded_stream_without_file_mutation(self):
        before = hashlib.sha256(self.path.read_bytes()).digest()
        with ReplayPacketCursor090(self.path, profile_id="owner",
                                   authorize=self.guard) as reader:
            self.assertEqual(reader.packet_count, 6)
            self.assertAlmostEqual(reader.duration_seconds, 0.5)
            self.assertEqual([x.capture_seconds for x in reader.next_batch(2)],
                             [0.0, 0.1])
            self.assertEqual([x.capture_seconds for x in reader.next_batch(2)],
                             [0.2, 0.3])
            reader.seek(0.2)
            records = reader.next_batch(512)
            self.assertEqual([round(x.capture_seconds, 1) for x in records],
                             [0.2, 0.3, 0.4, 0.5])
            self.assertTrue(all(x.packet[:2] == b"\\xea\\x07" for x in records))
            self.assertEqual(reader.next_batch(), ())
        self.assertEqual(before, hashlib.sha256(self.path.read_bytes()).digest())
        self.assertFalse((self.path.parent / "record.sqlite-wal").exists())

    def test_access_revocation_blocks_next_batch_and_seek(self):
        with ReplayPacketCursor090(self.path, profile_id="owner",
                                   authorize=self.guard) as reader:
            self.assertEqual(len(reader.next_batch(1)), 1)
            self.accept = False
            with self.assertRaises(ReplayTimelineError090):
                reader.next_batch(1)
            with self.assertRaises(ReplayTimelineError090):
                reader.seek(0)

    def test_not_owned_refused_and_missing_file_not_created(self):
        self.accept = False
        with self.assertRaises(ReplayTimelineError090):
            ReplayPacketCursor090(self.path, profile_id="owner",
                                  authorize=self.guard).open()
        missing = self.path.parent / "missing.sqlite"
        with self.assertRaises(ReplayTimelineError090):
            ReplayPacketCursor090(missing, profile_id="owner",
                                 authorize=lambda *_: True).open()
        self.assertFalse(missing.exists())

    def test_corrupted_raw_fails_closed(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE packets SET b=? WHERE rowid=3", (zlib.compress(b"not F1"),))
            db.commit()
        with ReplayPacketCursor090(self.path, profile_id="owner",
                                   authorize=self.guard) as reader:
            with self.assertRaises(ReplayTimelineError090):
                reader.next_batch(6)

    def test_seek_after_end_and_batch_validation(self):
        with ReplayPacketCursor090(self.path, profile_id="owner",
                                   authorize=self.guard) as reader:
            reader.seek(100)
            self.assertEqual(reader.next_batch(), ())
            for bad in (0, 513, True, 1.5):
                with self.assertRaises(ValueError):
                    reader.next_batch(bad)
            for bad in (-1, float("nan"), "1", True):
                with self.assertRaises(ValueError):
                    reader.seek(bad)

    def test_clock_is_deterministic_and_does_not_run_while_paused(self):
        clock = ReplayPlaybackClock090()
        self.assertEqual(clock.advance(2), 0)
        clock.playing = True
        self.assertEqual(clock.advance(2), 2)
        clock.set_speed(4)
        self.assertEqual(clock.advance(1.5), 8)
        clock.playing = False
        self.assertEqual(clock.advance(2), 8)
        clock.seek(0.5)
        self.assertEqual(clock.seconds, .5)
        with self.assertRaises(ValueError):
            clock.set_speed(8)
        with self.assertRaises(ValueError):
            clock.advance(-1)


if __name__ == "__main__":
    unittest.main()
