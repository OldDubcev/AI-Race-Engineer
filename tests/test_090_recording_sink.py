"""Real v0.8.4 ProfileStore + Archive integration; no customer Data/ touched."""
from pathlib import Path
import tempfile
import sys
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
sys.path.insert(0,str(ROOT/"ci"))
from profiles import ProfileStore
from replay import Archive, load
from recording_sink_090 import RecordingSink090, RecordingFailure090
from simulate_f1_udp_090 import make_packets


class RecordingSinkTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store=ProfileStore(Path(self.temp.name)/"Data")
        self.a=self.store.create("Test pilot A","Engineer A")
        self.b=self.store.create("Test pilot B","Engineer B")
        self.store.choose(self.a.profile_id)
        self.archive=Archive(self.store.recording_dir(self.a.profile_id,create=True))
        self.sink=RecordingSink090(
            store=self.store,identity=self.a,archive=self.archive)
        self.addCleanup(self.sink.close)

    def test_synthetic_six_packets_create_one_owned_sqlite_session(self):
        packets=make_packets(2.0)
        for packet in packets:
            self.assertTrue(self.sink.accept(packet,time.monotonic()))
        self.sink.close()
        owned=self.store.sessions(self.a.profile_id)
        self.assertEqual(len(owned),1)
        self.assertEqual(self.store.sessions(self.b.profile_id),[])
        path=self.store.data_root/owned[0][0]
        self.assertTrue(path.is_file())
        self.assertEqual(path.parent,self.archive.root)
        # Original Replay reader must be able to open the result.
        self.assertEqual(load(path,clean=False),[])

    def test_duplicate_packets_do_not_duplicate_profile_session(self):
        packet=make_packets(3)[0]
        for i in range(10):
            self.sink.accept(packet,time.monotonic()+i*.01)
        self.assertEqual(len(self.store.sessions(self.a.profile_id)),1)

    def test_malformed_packet_never_creates_archive_or_ledger(self):
        self.assertFalse(self.sink.accept(b"bad",time.monotonic()))
        self.assertFalse(self.sink.accept(bytes(926),time.monotonic()))
        self.assertIsNone(self.archive.db)
        self.assertEqual(self.store.sessions(self.a.profile_id),[])

    def test_registration_failure_halts_writer_without_false_success(self):
        packet=make_packets(1)[0]
        with patch.object(self.store,"register_recording",
                          side_effect=OSError("database locked")):
            with self.assertRaises(RecordingFailure090):
                self.sink.accept(packet,time.monotonic())
        self.assertIsNone(self.archive.db)
        self.assertEqual(self.store.sessions(self.a.profile_id),[])
        self.assertIsNotNone(self.sink.failure)
        with self.assertRaises(RecordingFailure090):
            self.sink.accept(packet,time.monotonic()+1)

    def test_recording_owner_change_is_rejected(self):
        self.store.choose(self.b.profile_id)
        with self.assertRaises(RecordingFailure090):
            self.sink.accept(make_packets(1)[0],time.monotonic())
        self.assertEqual(self.store.sessions(self.b.profile_id),[])
        self.assertIsNone(self.archive.db)

    def test_switch_after_ledger_registration_fails_closed_before_next_frame(self):
        first=make_packets(1)[0]
        self.assertTrue(self.sink.accept(first,time.monotonic()))
        self.assertEqual(len(self.store.sessions(self.a.profile_id)),1)
        self.store.choose(self.b.profile_id)
        with self.assertRaises(RecordingFailure090):
            self.sink.accept(first,time.monotonic()+1)
        self.assertIsNotNone(self.sink.failure)
        self.assertIsNone(self.archive.db)
        self.assertEqual(self.store.sessions(self.b.profile_id),[])

    def test_sink_never_reuses_foreign_archive_path(self):
        foreign=Archive(self.store.recording_dir(self.b.profile_id,create=True))
        with self.assertRaises(RecordingFailure090):
            RecordingSink090(store=self.store,identity=self.a,archive=foreign)

    def test_sink_refuses_cross_thread_writes(self):
        import threading
        self.sink.accept(make_packets(1)[0],time.monotonic())
        errors=[]
        def worker():
            try:self.sink.accept(make_packets(1)[0],time.monotonic())
            except Exception as e:errors.append(e)
        worker_thread=threading.Thread(target=worker)
        worker_thread.start()
        worker_thread.join(timeout=3)
        self.assertEqual(len(errors),1)
        self.assertIsInstance(errors[0],RecordingFailure090)
        self.assertEqual(len(self.store.sessions(self.a.profile_id)),1)


if __name__=="__main__":
    unittest.main()
