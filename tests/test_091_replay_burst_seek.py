"""BUGARE-0118: rapid seek must not discard an unconsumed worker result.

Uses isolated synthetic read-only SQLite, not any user profile or PS5 recording.
"""
from concurrent.futures import Future
from contextlib import closing
from pathlib import Path
import hashlib
import sqlite3
import struct
import sys
import tempfile
import time
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from ui.replay_clean_transport_090 import CleanReplayTransport090
from ui.replay_transport_090 import ReplayTransport090
from ui.replay_session_090 import ReplaySession090
from replay_stream_090 import ReplayTimelineError090


def packet(seconds, frame):
    raw = bytearray(1448)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = 6  # verified F1 2026 car telemetry
    raw[7:15] = b"RACEUID1"
    struct.pack_into("<fII", raw, 15, seconds, frame, frame)
    raw[27] = 4
    i = 29 + 4 * 59
    struct.pack_into("<H", raw, i, 225)
    raw[i + 15] = 4
    return bytes(raw)


def complete(callback, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        model = callback()
        if model is not None:
            return model
        time.sleep(.005)
    raise AssertionError("Replay worker did not return a result")


class ReplayBurstSeekRegression091(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.path = Path(self.home.name) / "verified.sqlite"
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
            db.execute("CREATE TABLE packets(t REAL,b BLOB)")
            for i in range(1, 21):
                db.execute("INSERT INTO packets VALUES (?,?)",
                           (i * .1, zlib.compress(packet(float(i), i))))
            db.commit()
        self.original_sha = hashlib.sha256(self.path.read_bytes()).digest()
        self.allowed = True
        self.authorize = lambda profile, path: (
            self.allowed and profile == "pilot" and Path(path) == self.path)

    def test_completed_but_unpolled_result_not_overwritten(self):
        # Before this regression, .done()==True allowed a new seek to
        # overwrite the heartbeat Future; ReplaySession then interpreted
        # the seek model as failed authorization and closed the recording.
        for klass, slot in ((CleanReplayTransport090, "future"),
                            (ReplayTransport090, "_future")):
            with self.subTest(transport=klass.__name__):
                transport = klass(self.path, profile_id="pilot",
                                  authorize=self.authorize)
                self.addCleanup(transport.wait_closed, timeout=5)
                self.addCleanup(transport.close)
                transport.duration_seconds = 19.0
                transport.clock.seek(4.0)
                expected = {"session_verified": True}
                task = Future()
                task.set_result(expected)
                setattr(transport, slot, task)
                self.assertFalse(transport.seek(5.0))
                self.assertIs(getattr(transport, slot), task)
                self.assertEqual(transport.clock.seconds, 4.0)
                transport.clock.playing = True
                self.assertFalse(transport.tick(.1))
                self.assertIs(getattr(transport, slot), task)
                self.assertEqual(transport.poll(), expected)
                self.assertIsNone(getattr(transport, slot))

    def test_heartbeat_completed_before_rapid_seek_preserves_session(self):
        session = ReplaySession090(
            self.path, profile_id="pilot", authorize=self.authorize, clean=True)
        self.addCleanup(session.wait_closed, timeout=5)
        self.addCleanup(session.close)
        self.assertTrue(session.start())
        opened = complete(session.poll)
        self.assertEqual(opened["duration"], 19.0)
        self.assertFalse(session.closed)
        session._last_verified = time.monotonic() - 3.0
        self.assertIsNone(session.poll())  # queues owner/source heartbeat
        assert session._heartbeat_pending
        future = session._transport.future
        self.assertEqual(future.result(timeout=5), {"session_verified": True})
        # The heartbeat is done, but the UI thread has not polled it.
        for target in (4., 7., 14.):
            self.assertFalse(session.seek(target))
        self.assertIs(session._transport.future, future)
        self.assertIsNone(session.poll())  # consumes verification, not a seek
        self.assertFalse(session.closed)
        self.assertTrue(session.seek(5.0))
        result = complete(session.poll)
        self.assertEqual(result["position"], 5.0)
        self.assertFalse(session.closed)
        for t in (12., 1., 18., 3., 9., 7.):
            self.assertTrue(session.seek(t))
            self.assertEqual(complete(session.poll)["position"], t)
            self.assertFalse(session.closed)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(),
                         self.original_sha)

    def test_real_revocation_still_fails_closed(self):
        session = ReplaySession090(
            self.path, profile_id="pilot", authorize=self.authorize, clean=True)
        self.addCleanup(session.wait_closed, timeout=5)
        self.addCleanup(session.close)
        session.start()
        self.assertIsNotNone(complete(session.poll).get("duration"))
        self.allowed = False
        session._last_verified = time.monotonic() - 3.0
        self.assertIsNone(session.poll())
        with self.assertRaises(ReplayTimelineError090):
            complete(session.poll)
        self.assertTrue(session.closed)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(),
                         self.original_sha)


if __name__ == "__main__":
    unittest.main()
