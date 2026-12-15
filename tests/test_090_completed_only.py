"""G2 automatic completion contract: staging, success, and discard.

No real pilot records; only original Replay Archive/ProfileStore on temp data.
"""
import contextlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
sys.path.insert(0,str(ROOT/"ci"))
from profiles import ProfileStore
from replay import Archive, load
from recording_sink_090 import RecordingSink090
from recording_filename_090 import filename as recording_filename
from live_protocol_090 import LiveAccumulator090
from simulate_f1_udp_090 import make_packets
from simulate_g2_finish_090 import make_event, make_final_classification


class CompletedOnlyTests(unittest.TestCase):
    def setUp(self):
        self.home=tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.store=ProfileStore(Path(self.home.name)/"Data")
        self.pilot=self.store.create("QA Pilot","QA Engineer")
        self.store.choose(self.pilot.profile_id)
        self.root=self.store.recording_dir(self.pilot.profile_id,create=True)
        self.pending=self.root/".pending"
        self.archive=Archive(self.pending)
        self.sink=RecordingSink090(
            store=self.store,identity=self.pilot,archive=self.archive,
            completed_only=True)
        self.addCleanup(self.sink.close)
        self.acc=LiveAccumulator090()
        self.clock=time.monotonic()

    def feed(self, seconds=2.0):
        for packet in make_packets(seconds):
            self.clock+=.23
            self.acc.ingest(packet,self.clock)
            snapshot=self.acc.snapshot(self.clock)
            self.sink.accept(packet,self.clock,snapshot=snapshot)

    def send(self, code, classification=False):
        if classification:
            packet=make_final_classification()
        else:
            packet=make_event(code)
        self.clock+=.16
        self.sink.accept(packet,self.clock,snapshot=self.acc.snapshot(self.clock))

    def test_filename_uses_game_driver_not_human_profile(self):
        import datetime
        wall = datetime.datetime(2026, 12, 13, 16, 0).timestamp()
        self.assertEqual(
            recording_filename(15, 27, "Max Verstappen", wall),
            "Race_Imola_Verstappen_13.12.2026.sqlite")
        self.assertEqual(
            recording_filename(6, 27, "Charles Leclerc", wall),
            "Qualifying2_Imola_Leclerc_13.12.2026.sqlite")
        self.assertEqual(
            recording_filename(1, 200, "../../CON", wall),
            "Practice1_UnknownTrack_CON_13.12.2026.sqlite")
        self.assertEqual(
            recording_filename(15, None, None, wall),
            "Race_UnknownTrack_UnknownDriver_13.12.2026.sqlite")

    def test_completed_filename_and_duplicate_collision_are_safe(self):
        # Game name from verified Participant snapshot, not self.pilot.
        self.feed(3.2)
        self.sink._track_id = 27  # verified Session packet would set it
        self.sink._driver_name = "Max Verstappen"  # Participant packet
        self.send(b"CHQF")
        self.send(None, classification=True)
        self.send(b"SEND")
        saved=list(self.root.glob("*.sqlite"))
        self.assertEqual(len(saved), 1)
        self.assertTrue(saved[0].name.startswith("Race_Imola_Verstappen_"))
        self.assertEqual(len(self.store.sessions(self.pilot.profile_id)), 1)
        self.assertEqual(self.store.sessions(self.pilot.profile_id)[0][0],
                         saved[0].relative_to(self.store.data_root).as_posix())

    def test_incomplete_close_never_publishes_or_leaves_pending_sqlite(self):
        self.feed()
        self.assertTrue(self.sink.is_recording)
        self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
        self.assertEqual(len(list(self.pending.glob("*.sqlite"))),1)
        self.sink.close()
        self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
        self.assertEqual(list(self.pending.glob("*.sqlite")),[])
        self.assertEqual(list(self.root.glob("*.sqlite")),[])

    def test_send_alone_or_checkered_without_classification_is_not_success(self):
        self.feed()
        self.send(b"SEND")
        self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
        # No premature deletion at SEND: final classification/CHQF may
        # arrive later. The pending file disappears only at safe shutdown.
        self.assertEqual(len(list(self.pending.glob("*.sqlite"))),1)
        self.sink.close()
        self.assertEqual(list(self.pending.glob("*.sqlite")),[])
        self.assertEqual(self.sink.discarded_count,1)
        diagnostic=(self.root/"qa_recording_diagnostics.jsonl").read_text(
            encoding="utf-8")
        self.assertIn('"send_seen": true',diagnostic)
        self.assertIn('shutdown_without_confirmed_completion',diagnostic)

    def test_race_requires_checkered_classification_and_send(self):
        self.feed(2)
        self.feed(3.2)
        self.send(b"CHQF")
        self.send(None,classification=True)
        self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
        self.send(b"SEND")
        self.assertEqual(self.sink.completed_count,1)
        self.assertEqual(len(self.store.sessions(self.pilot.profile_id)),1)
        self.assertEqual(list(self.pending.glob("*.sqlite")),[])
        files=list(self.root.glob("*.sqlite"))
        self.assertEqual(len(files),1)
        with contextlib.closing(sqlite3.connect(files[0])) as db:
            self.assertEqual(db.execute("pragma integrity_check").fetchone()[0],"ok")
            self.assertGreater(db.execute("select count(*) from packets").fetchone()[0],10)
            self.assertGreater(db.execute("select count(*) from snapshots").fetchone()[0],0)
        self.assertGreaterEqual(len(load(files[0],clean=False)),1)
        self.send(b"SEND")
        self.assertEqual(len(self.store.sessions(self.pilot.profile_id)),1)

    def test_pending_diagnostics_exist_during_active_capture(self):
        self.feed(3.0)
        log=self.root/"qa_recording_diagnostics.jsonl"
        self.assertTrue(log.is_file(), "No live diagnostics while QA is running")
        import json
        rows=[json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any(row["result"]=="pending" for row in rows))
        self.assertTrue(all("profile_id" not in row and "session_uid" not in row
                            for row in rows))
        self.assertEqual(self.store.sessions(self.pilot.profile_id), [])
        self.send(b"SEND")
        rows=[json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any(row["result"]=="pending" and row["send_seen"]
                            for row in rows))
        self.assertTrue(self.sink.is_recording)
        self.sink.close()
        self.assertTrue(any("shutdown_without_confirmed_completion" in line
                            for line in log.read_text(encoding="utf-8").splitlines()))

    def feed_timed_session(self, session_type, *, seconds_left=120,
                           duration=120):
        """Fully synthetic Session + HUD with a controlled timer."""
        for packet in make_packets(3.2):
            if packet[6] == 1:
                raw = bytearray(packet)
                raw[35] = session_type
                import struct
                struct.pack_into("<HH", raw, 38, seconds_left, duration)
                packet = bytes(raw)
            self.clock += .23
            self.acc.ingest(packet, self.clock)
            self.sink.accept(packet, self.clock,
                             snapshot=self.acc.snapshot(self.clock))

    def test_practice_and_qualifying_expiry_plus_send_is_completion(self):
        for session_type in (1, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14):
            with self.subTest(session_type=session_type):
                # Each typed segment gets a fresh single-session fixture.
                with tempfile.TemporaryDirectory() as home:
                    store = ProfileStore(Path(home) / "Data")
                    pilot = store.create("Synthetic", "Engineer")
                    store.choose(pilot.profile_id)
                    root = store.recording_dir(pilot.profile_id, create=True)
                    sink = RecordingSink090(
                        store=store, identity=pilot,
                        archive=Archive(root / ".pending"),
                        completed_only=True)
                    acc = LiveAccumulator090()
                    now = time.monotonic()
                    def push(left):
                        nonlocal now
                        for original in make_packets(3.2):
                            frame = bytearray(original)
                            if frame[6] == 1:
                                frame[35] = session_type
                                import struct
                                struct.pack_into("<HH", frame, 38, left, 120)
                            now += .25
                            acc.ingest(bytes(frame), now)
                            sink.accept(bytes(frame), now,
                                        snapshot=acc.snapshot(now))
                    push(120)
                    push(0)
                    now += .25
                    sink.accept(make_event(b"SEND"), now,
                                snapshot=acc.snapshot(now))
                    self.assertEqual(len(store.sessions(pilot.profile_id)), 1)
                    self.assertEqual(list((root / ".pending").glob("*.sqlite")), [])
                    sink.close()

    def test_practice_and_qualifying_send_without_finish_does_not_publish(self):
        for session_type in (1, 5, 9, 10, 14):
            with self.subTest(session_type=session_type):
                with tempfile.TemporaryDirectory() as home:
                    store = ProfileStore(Path(home) / "Data")
                    pilot = store.create("Synthetic", "Engineer")
                    store.choose(pilot.profile_id)
                    root = store.recording_dir(pilot.profile_id, create=True)
                    sink = RecordingSink090(
                        store=store, identity=pilot,
                        archive=Archive(root / ".pending"),
                        completed_only=True)
                    acc = LiveAccumulator090()
                    now = time.monotonic()
                    for packet in make_packets(3.2):
                        raw = bytearray(packet)
                        if raw[6] == 1:
                            raw[35] = session_type
                            import struct
                            struct.pack_into("<HH", raw, 38, 90, 120)
                        now += .23
                        acc.ingest(bytes(raw), now)
                        sink.accept(bytes(raw), now,
                                    snapshot=acc.snapshot(now))
                    now += .1
                    sink.accept(make_event(b"SEND"), now,
                                snapshot=acc.snapshot(now))
                    self.assertEqual(store.sessions(pilot.profile_id), [])
                    sink.close()
                    self.assertEqual(list(root.glob("*.sqlite")), [])

    def test_practice_no_save_from_zero_timer_without_prior_running(self):
        self.feed_timed_session(1, seconds_left=0, duration=120)
        self.send(b"SEND")
        self.assertEqual(self.store.sessions(self.pilot.profile_id), [])

    def test_practice_end_with_checkered_and_send(self):
        self.feed_timed_session(1, seconds_left=45, duration=120)
        self.send(b"CHQF")
        self.send(b"SEND")
        self.assertEqual(len(self.store.sessions(self.pilot.profile_id)), 1)

    def test_practice_expired_timer_without_send_stays_pending(self):
        self.feed_timed_session(1, seconds_left=45, duration=120)
        self.feed_timed_session(1, seconds_left=0, duration=120)
        self.assertEqual(self.store.sessions(self.pilot.profile_id), [])
        self.sink.close()
        self.assertEqual(list(self.root.glob("*.sqlite")), [])

    def test_race_winner_and_final_classification_complete_real_style_race(self):
        self.feed(3.2)
        self.send(b"RCWN")
        self.assertEqual(self.sink.completed_count,0)
        self.send(None,classification=True)
        self.assertEqual(self.sink.completed_count,1)
        self.assertEqual(len(self.store.sessions(self.pilot.profile_id)),1)
        self.assertEqual(list(self.pending.glob("*.sqlite")),[])
        self.assertIn('"race_winner_seen": true',
                      (self.root/"qa_recording_diagnostics.jsonl").read_text(
                          encoding="utf-8"))

    def test_rcwn_alone_does_not_publish(self):
        self.feed(3.2)
        self.send(b"RCWN")
        self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
        self.sink.close()
        self.assertEqual(list(self.root.glob("*.sqlite")),[])

    def test_out_of_order_terminal_packets_commit_after_all_evidence(self):
        self.feed(3.2)
        self.send(b"SEND")
        self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
        self.send(None,classification=True)
        self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
        self.send(b"CHQF")
        self.assertEqual(self.sink.completed_count,1)
        self.assertEqual(len(self.store.sessions(self.pilot.profile_id)),1)
        self.assertEqual(list(self.pending.glob("*.sqlite")),[])
        self.assertIn('confirmed_terminal_evidence',
            (self.root/"qa_recording_diagnostics.jsonl").read_text(
                encoding="utf-8"))

    def test_no_checkered_classification_never_publishes(self):
        self.feed(3.0)
        self.send(b"SEND")
        self.send(None,classification=True)
        self.sink.close()
        self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
        self.assertEqual(list(self.root.glob("*.sqlite")),[])

    def test_unfinished_new_uid_discards_old_session(self):
        self.feed()
        first=self.archive.path
        frame=bytearray(make_packets(5)[0])
        frame[7:15]=b"NEXTSIM2"
        self.clock+=.3
        self.sink.accept(bytes(frame),self.clock)
        self.assertFalse(first.exists())
        self.assertTrue(self.sink.is_recording)
        self.assertEqual(self.sink.discarded_count,1)
        self.assertEqual(self.store.sessions(self.pilot.profile_id),[])

    def test_rcwn_is_not_completion_for_practice_or_qualifying(self):
        for session_type in (1, 5):
            with self.subTest(session_type=session_type):
                # Dedicated capture per sub-test must be isolated by UID.
                frame=bytearray(make_packets(2)[0])
                frame[35]=session_type
                self.clock+=.23
                self.sink.accept(bytes(frame),self.clock)
                for packet in make_packets(3.2)[1:]:
                    if packet[6] == 1:
                        altered=bytearray(packet)
                        altered[35]=session_type
                        packet=bytes(altered)
                    self.clock+=.23
                    self.acc.ingest(packet,self.clock)
                    self.sink.accept(packet,self.clock,
                                     snapshot=self.acc.snapshot(self.clock))
                self.send(b"RCWN")
                self.send(None,classification=True)
                self.assertEqual(self.store.sessions(self.pilot.profile_id),[])
                self.sink._discard_pending("test_finished_without_send")
        self.assertEqual(list(self.root.glob("*.sqlite")),[])

    def test_time_trial_and_unverified_session_type_are_not_published(self):
        packet=bytearray(make_packets(2)[0])
        packet[35]=18
        self.clock+=.1
        self.sink.accept(bytes(packet),self.clock)
        for other in make_packets(2)[1:]:
            self.clock+=.3
            self.acc.ingest(other,self.clock)
            self.sink.accept(other,self.clock,snapshot=self.acc.snapshot(self.clock))
        self.send(b"CHQF")
        self.send(b"SEND")
        self.assertEqual(self.store.sessions(self.pilot.profile_id),[])


if __name__=="__main__":
    unittest.main()
