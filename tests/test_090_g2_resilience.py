"""G2 resilience gates over real UDP loopback and original profile-scoped SQLite.

Synthetic packet provenance is explicit. Never touches customer Data/ or PS5.
"""
from pathlib import Path
import socket
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from contextlib import closing
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
sys.path.insert(0,str(ROOT/"ci"))

from profiles import ProfileStore
from production_context_090 import ProductionContext090
from production_live_090 import ProductionLive090
from live_service_090 import LiveTelemetryService090
from replay import load
from simulate_f1_udp_090 import make_packets


def free_port():
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1",0))
        return probe.getsockname()[1]


def eventually(predicate, timeout=4):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        if predicate():
            return True
        time.sleep(.025)
    return bool(predicate())


class G2ResilienceTests(unittest.TestCase):
    def setUp(self):
        self.home=tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.store=ProfileStore(Path(self.home.name)/"Data")
        self.pilot=self.store.create("RESILIENCE PILOT","TEST ENGINEER")
        self.other=self.store.create("SECOND PILOT","SECOND ENGINEER")
        self.store.choose(self.pilot.profile_id)
        self.context=ProductionContext090(
            store=self.store,identity=self.pilot,
            before_replay_change=lambda:None,
            reset_live=lambda:None,
            reset_analysis=lambda:None)
        self.addCleanup(self.context.close)

    def send(self, port, elapsed=2):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sender:
            for frame in make_packets(elapsed):
                sender.sendto(frame,("127.0.0.1",port))

    def test_loss_then_resume_same_socket_and_same_owned_session(self):
        port=free_port()
        live=ProductionLive090(context=self.context,
                               host="127.0.0.1",port=port)
        try:
            live.start()
            self.send(port,2)
            self.assertTrue(eventually(
                lambda:live.latest().status=="LIVE"
                and "speed" in live.latest().data))
            original_uid=live.latest().session_uid
            self.assertTrue(eventually(
                lambda:len(self.store.sessions(self.pilot.profile_id))==1))
            self.assertTrue(eventually(
                lambda:live.latest().status=="СИГНАЛ ПОТЕРЯН",timeout=4))
            missing=live.latest()
            self.assertEqual(missing.data,{})
            self.assertEqual(missing.field,{})
            self.assertEqual(missing.session_uid,original_uid)
            self.send(port,6)
            self.assertTrue(eventually(
                lambda:live.latest().status=="LIVE"
                and live.latest().data.get("speed") is not None))
            self.assertEqual(live.latest().session_uid,original_uid)
            self.assertEqual(len(self.store.sessions(self.pilot.profile_id)),1)
            self.assertIsNone(live.error)
        finally:
            live.stop()
        self.assertIsNone(self.context.archive.db)
        relative=self.store.sessions(self.pilot.profile_id)[0][0]
        self.assertGreaterEqual(
            len(load(self.store.data_root/relative,clean=False)),1)
        self.assertEqual(self.store.sessions(self.other.profile_id),[])

    def test_occupied_udp_port_fails_without_orphan_archive(self):
        port=free_port()
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as occupied:
            occupied.bind(("127.0.0.1",port))
            live=ProductionLive090(context=self.context,
                                   host="127.0.0.1",port=port)
            with self.assertRaises(OSError):
                live.start()
            self.assertIsNone(self.context.archive.db)
            self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
        # Releasing the foreign owner must permit a fresh, real socket.
        another=ProductionLive090(context=self.context,
                                  host="127.0.0.1",port=port)
        try:
            another.start()
            self.send(port,2)
            self.assertTrue(eventually(
                lambda:len(self.store.sessions(self.pilot.profile_id))==1))
        finally:
            another.stop()

    def test_profile_owner_change_midstream_halts_and_never_writes_to_other(self):
        port=free_port()
        live=ProductionLive090(context=self.context,
                               host="127.0.0.1",port=port)
        try:
            live.start()
            self.send(port,2)
            self.assertTrue(eventually(
                lambda:len(self.store.sessions(self.pilot.profile_id))==1))
            self.store.choose(self.other.profile_id)
            self.send(port,6)
            self.assertTrue(eventually(lambda:live.error is not None))
            self.assertIn("Profile switched",live.error)
            # RecordingSink.error is visible before the receiver's
            # accumulator invalidation executes on the same worker.
            self.assertTrue(eventually(
                lambda:live.latest().status!="LIVE",timeout=3))
            self.assertEqual(self.store.sessions(self.other.profile_id),[])
        finally:
            live.stop()
            self.store.choose(self.pilot.profile_id)
        self.assertIsNone(self.context.archive.db)

    def test_ledger_write_failure_stops_source_without_phantom_success(self):
        port=free_port()
        live=ProductionLive090(context=self.context,
                               host="127.0.0.1",port=port)
        with patch.object(self.store,"register_recording",
                          side_effect=sqlite3.OperationalError("disk full")):
            try:
                live.start()
                self.send(port,2)
                self.assertTrue(eventually(lambda:live.error is not None))
                self.assertIn("disk full",live.error)
                self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
                # sink.failure is published by the writer before the UDP
                # receiver finally sets its stop event. Windows may switch
                # between these two operations; wait for final termination.
                self.assertTrue(eventually(
                    lambda:live.receiver._stop.is_set(),timeout=3))
            finally:
                live.stop()
        self.assertIsNone(self.context.archive.db)

    def test_repeated_short_sessions_keep_one_receiver_and_preserve_ledger(self):
        port=free_port()
        for i in range(3):
            live=ProductionLive090(context=self.context,
                                   host="127.0.0.1",port=port)
            try:
                live.start()
                self.send(port,2+i*19)
                self.assertTrue(eventually(
                    lambda:live.latest().status=="LIVE"))
                self.assertIsNone(live.error)
            finally:
                live.stop()
            self.assertIsNone(self.context.archive.db)
        # Reusing a real F1 UID across reconnects should not accidentally
        # attribute a new session to the second pilot.
        self.assertEqual(self.store.sessions(self.other.profile_id),[])
        self.assertGreaterEqual(len(self.store.sessions(self.pilot.profile_id)),1)


if __name__=="__main__":
    unittest.main()
