"""Production-only LIVE orchestration with original store and Archive."""
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
sys.path.insert(0,str(ROOT/"ci"))
from profiles import ProfileStore
from production_context_090 import ProductionContext090
from production_live_090 import ProductionLive090
from simulate_f1_udp_090 import make_packets


class FakeService:
    def __init__(self, *, host, port, on_valid_packet,
                 on_receiver_stopped=None):
        self.on_receiver_stopped=on_receiver_stopped
        self.host=host
        self.port=port
        self.record=on_valid_packet
        self.started=False
        self.closed=False
        self.error=None
    def start(self):
        self.started=True
    def close(self):
        if not self.closed and self.on_receiver_stopped is not None:
            self.on_receiver_stopped()
        self.closed=True
    def latest(self):
        # No model in this test fake: the real LIVE receiver is covered
        # separately in the loopback integration test.
        return None


class LiveCompositionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=ProfileStore(Path(self.tmp.name)/"Data")
        self.pilot=self.store.create("Test pilot","Engineer")
        self.context=ProductionContext090(
            store=self.store,identity=self.pilot,
            before_replay_change=lambda:None,
            reset_live=lambda:None,
            reset_analysis=lambda:None)
        self.addCleanup(self.context.close)

    def test_one_receiver_owns_memory_and_persistent_archive(self):
        live=ProductionLive090(context=self.context,
                               receiver_factory=FakeService,
                               host="127.0.0.1")
        live.start()
        self.assertTrue(live.receiver.started)
        self.assertEqual(live.receiver.host,"127.0.0.1")
        self.assertIsNone(live.latest())
        self.assertTrue(live.receiver.record(make_packets(2)[0],
                                             time.monotonic()))
        self.assertTrue(self.context.is_recording())
        live.stop()
        self.assertTrue(live.receiver.closed)
        self.assertFalse(self.context.is_recording())
        self.assertEqual(len(self.store.sessions(self.pilot.profile_id)),1)
        with self.assertRaises(RuntimeError):
            live.start()

    def test_failure_during_receiver_start_closes_both_resources(self):
        class Failing(FakeService):
            def start(self):
                raise OSError("port busy")
        live=ProductionLive090(context=self.context,receiver_factory=Failing)
        with self.assertRaisesRegex(OSError,"port busy"):
            live.start()
        self.assertTrue(live.receiver.closed)
        self.assertTrue(live._closed)
        self.assertIsNone(self.context.archive.db)

    def test_failed_receiver_join_never_closes_active_writer(self):
        class Stubborn(FakeService):
            def close(self):
                raise RuntimeError("worker still alive")
        live=ProductionLive090(context=self.context,
                               receiver_factory=Stubborn)
        live.start()
        self.assertTrue(live.receiver.record(make_packets(1)[0],
                                             time.monotonic()))
        with self.assertRaisesRegex(RuntimeError,"worker still alive"):
            live.stop()
        self.assertTrue(self.context.is_recording())
        self.assertFalse(live._closed)
        # Cleanup simulates the worker finally terminating.
        live.receiver.close=lambda:None
        live.stop()
        self.assertFalse(self.context.is_recording())

    def test_real_loopback_worker_records_and_closes_sqlite_same_thread(self):
        import socket
        import sqlite3
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1",0))
            port=probe.getsockname()[1]
        live=ProductionLive090(context=self.context,
                               host="127.0.0.1",port=port)
        try:
            live.start()
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sender:
                for packet in make_packets(3):
                    sender.sendto(packet,("127.0.0.1",port))
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                if self.store.sessions(self.pilot.profile_id):
                    break
                time.sleep(0.02)
            self.assertEqual(len(self.store.sessions(self.pilot.profile_id)),1)
            self.assertIsNone(live.error)
        finally:
            live.stop()
        self.assertFalse(self.context.is_recording())
        owned=self.store.sessions(self.pilot.profile_id)
        path=self.store.data_root/owned[0][0]
        # sqlite3's connection context manager commits but does NOT close:
        # Windows locks the file until explicitly closed.
        from contextlib import closing
        with closing(sqlite3.connect(path)) as db:
            self.assertGreater(db.execute(
                "SELECT count(*) FROM packets").fetchone()[0],0)

    def test_bad_owner_cannot_start(self):
        other=self.store.create("Other","Other engineer")
        self.store.choose(other.profile_id)
        live=ProductionLive090(context=self.context,receiver_factory=FakeService)
        with self.assertRaisesRegex(RuntimeError,"owner|Owner"):
            live.start()
        self.assertFalse(self.context.is_recording())

    def test_live_requires_real_host(self):
        with self.assertRaises(TypeError):
            ProductionLive090(context=object())


if __name__=="__main__":
    unittest.main()
