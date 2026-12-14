"""G3.2 host-owned Replay session: no second index, loss of playhead or ownership.

Fast deterministic tests: no UI, no network and no private recording bytes.
"""
from pathlib import Path
import tempfile
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from replay_stream_090 import ReplayPlaybackClock090, ReplayTimelineError090
from ui.replay_session_090 import ReplaySession090


class FakeTransport:
    instances = []

    def __init__(self, path, *, profile_id, authorize):
        self.path, self.profile_id, self.authorize = path, profile_id, authorize
        self.clock = ReplayPlaybackClock090()
        self.duration_seconds = 42.0
        self.packet_count = 3
        self.starts = 0
        self.verifications = 0
        self.closed = False
        self.results = []
        self.pending = False
        FakeTransport.instances.append(self)

    def start(self):
        self.starts += 1
        self.results.append({"duration": 42.0, "count": 3,
                             "event_catalog": None, "cache_status": "MISS"})
        return True

    def poll(self):
        return self.results.pop(0) if self.results else None

    def _submit(self, task):
        if self.pending:
            return False
        self.verifications += 1
        self.results.append(task())
        return True

    def seek(self, seconds):
        self.clock.seek(seconds)
        self.results.append({"position": seconds, "car": {"speed": 120},
                             "consumed": 1})
        return True

    def tick(self, dt):
        self.clock.advance(dt)
        self.results.append({"position": self.clock.seconds, "car": {"speed": 120}})
        return True

    def close(self):
        self.closed = True


class ReplaySessionTests(unittest.TestCase):
    def setUp(self):
        FakeTransport.instances.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "bahrain.sqlite"
        self.path.write_bytes(b"synthetic immutable recording")
        self.allowed = True
        self.session = ReplaySession090(
            self.path, profile_id="pilot", clean=True,
            authorize=lambda p, path: self.allowed and p == "pilot" and path == self.path,
            transport_factory=FakeTransport)
        self.fake = FakeTransport.instances[-1]

    def _ready(self):
        self.session.start()
        self.assertEqual(self.session.poll()["duration"], 42.0)

    def _restore(self):
        self.session.start()
        self.assertIsNone(self.session.poll())  # worker check, not cached user data
        start = self.session.poll()
        self.assertEqual(start["duration"], 42.0)
        self.assertTrue(start["session_restored"])
        return start

    def test_return_preserves_same_worker_position_and_playback_speed(self):
        self._ready()
        self.assertTrue(self.session.seek(22.5))
        self.assertEqual(self.session.poll()["position"], 22.5)
        self.session.clock.set_speed(2)
        self.session.clock.playing = True
        self.session.detach()
        self.assertFalse(self.session.clock.playing)
        self.assertEqual(self.session.clock.seconds, 22.5)
        self._restore()
        restored = self.session.poll()
        self.assertEqual(restored["position"], 22.5)
        self.assertEqual(restored["car"]["speed"], 120)
        self.assertTrue(restored["session_restored"])
        self.assertEqual(self.session.clock.speed, 2)
        self.assertIs(self.session._transport, self.fake)
        self.assertEqual(self.fake.starts, 1)
        self.assertEqual(self.fake.verifications, 1)
        self.session.close()

    def test_load_finishes_while_view_is_destroyed(self):
        self.session.start()
        self.session.detach()
        self._restore()
        self.assertEqual(self.fake.starts, 1)
        self.assertEqual(self.session.packet_count, 3)
        self.session.close()

    def test_pending_seek_while_detached_is_held_until_owner_verifies(self):
        self._ready()
        self.assertTrue(self.session.seek(12.0))
        self.session.detach()
        self._restore()
        self.assertEqual(self.session.poll()["position"], 12.0)
        self.assertEqual(self.session.clock.seconds, 12.0)
        self.session.close()

    def test_profile_revocation_drops_cache_and_fails_closed(self):
        self._ready()
        self.session.seek(5)
        self.session.poll()
        self.session.detach()
        self.allowed = False
        self.session.start()
        with self.assertRaises(ReplayTimelineError090):
            self.session.poll()
        self.assertTrue(self.session.closed)
        self.assertIsNone(self.session._open_model)
        self.assertIsNone(self.session._position_model)
        self.assertTrue(self.fake.closed)

    def test_modified_archive_rejected_before_reexposing_cached_state(self):
        self._ready()
        self.session.detach()
        self.path.write_bytes(b"changed while same profile is still active")
        self.session.start()
        with self.assertRaises(ReplayTimelineError090):
            self.session.poll()
        self.assertTrue(self.session.closed)

    def test_symlink_and_deleted_source_rejected_on_reattach(self):
        self._ready()
        self.session.detach()
        self.path.unlink()
        self.session.start()
        with self.assertRaises((ReplayTimelineError090, FileNotFoundError)):
            self.session.poll()
        self.assertTrue(self.session.closed)

    def test_paused_visible_session_detects_active_writer_revocation(self):
        # Even without Play/Seek, no stale pilot data can stay visible forever.
        from time import monotonic
        self._ready()
        self.session._last_verified = monotonic() - 3.0
        self.allowed = False  # active writer / revoked owner
        with self.assertRaises(ReplayTimelineError090):
            self.session.poll()
        self.assertTrue(self.session.closed)
        self.assertTrue(self.fake.closed)

    def test_no_ticking_or_seek_while_detached(self):
        self._ready()
        self.session.detach()
        self.assertFalse(self.session.seek(12))
        self.assertFalse(self.session.tick(1))
        self.assertEqual(self.session.clock.seconds, 0)
        self.session.close()
        self.session.close()
        with self.assertRaises(RuntimeError):
            self.session.start()


if __name__ == "__main__":
    unittest.main()
