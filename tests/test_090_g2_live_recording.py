"""G2 single-socket LIVE -> original SQLite Replay snapshots end-to-end.

Synthetic local packets are explicitly QA provenance. This does not claim
real PS5 hardware acceptance; real user's Data/ is never opened.
"""
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest
from contextlib import closing

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
sys.path.insert(0,str(ROOT/"ci"))
from profiles import ProfileStore
from production_context_090 import ProductionContext090
from production_live_090 import ProductionLive090
from live_protocol_090 import decode_packet
from replay import load
from simulate_f1_udp_090 import make_packets


class G2LiveRecordingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store=ProfileStore(Path(self.temp.name)/"Data")
        self.pilot=self.store.create("G2 TEST PILOT","G2 ENGINEER")
        self.store.choose(self.pilot.profile_id)
        self.context=ProductionContext090(
            store=self.store,identity=self.pilot,
            before_replay_change=lambda:None,
            reset_live=lambda:None,
            reset_analysis=lambda:None)
        self.addCleanup(self.context.close)

    def test_loopback_udp_to_original_archive_snapshot_and_replay_loader(self):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1",0))
            port=probe.getsockname()[1]
        live=ProductionLive090(context=self.context,
                               host="127.0.0.1",port=port)
        try:
            live.start()
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sender:
                # The original Archive takes ~1 Hz completed snapshots;
                # use real wall-clock separation and one immutable game UID.
                for seconds in (2.0,3.2):
                    packets=make_packets(seconds)
                    expected_speed=decode_packet(packets[3])[3]["speed"]
                    for packet in packets:
                        sender.sendto(packet,("127.0.0.1",port))
                    # The second burst must be fully consumed, not just
                    # the first session ledger row. Otherwise the test
                    # closes the UDP worker after 7/12 sent frames.
                    limit=time.monotonic()+3
                    while time.monotonic()<limit:
                        snap=live.latest()
                        if (snap.status=="LIVE"
                                and snap.data.get("speed")==expected_speed):
                            break
                        time.sleep(.02)
                    self.assertEqual(snap.data.get("speed"),expected_speed)
                    time.sleep(.12)
                    if seconds==2.0:
                        time.sleep(1.15)
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                if len(self.store.sessions(self.pilot.profile_id))==1:
                    break
                time.sleep(.02)
            self.assertEqual(len(self.store.sessions(self.pilot.profile_id)),1)
            self.assertIsNone(live.error)
            self.assertEqual(live.latest().session_uid,
                             make_packets(2)[0][7:15].hex())
        finally:
            live.stop()
        self.assertIsNone(self.context.archive.db)
        relative=self.store.sessions(self.pilot.profile_id)[0][0]
        path=self.store.data_root/relative
        from sqlite3 import connect
        with closing(connect(path)) as db:
            packet_count=db.execute("select count(*) from packets").fetchone()[0]
            snapshots=db.execute("select count(*) from snapshots").fetchone()[0]
        # UDP is lossy by design; the synthetic loopback should receive
        # most frames, while snapshot completeness is the key gate.
        self.assertGreaterEqual(packet_count,10)
        self.assertGreaterEqual(snapshots,2)
        original=load(path,clean=False)
        self.assertGreaterEqual(len(original),2)
        for _timestamp,state in original:
            self.assertEqual(state["idx"],3)
            self.assertGreater(state["data"]["speed"],0)
            self.assertIn("names",state["field"])

    def test_second_receiver_cannot_steal_live_session(self):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1",0))
            port=probe.getsockname()[1]
        first=ProductionLive090(context=self.context,
                                host="127.0.0.1",port=port)
        first.start()
        from live_service_090 import LiveTelemetryService090
        other=LiveTelemetryService090(host="127.0.0.1",port=port)
        try:
            with self.assertRaisesRegex(RuntimeError,"already owned"):
                other.start()
        finally:
            first.stop()


if __name__=="__main__":
    unittest.main()
