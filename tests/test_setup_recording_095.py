"""Completed practice recordings: real wire packets, owned SQLite, UID transition."""
import json
from contextlib import closing
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from live_protocol_090 import LiveAccumulator090, RAW_PACKET_SIZES
from profiles import ProfileStore
from recording_sink_090 import RecordingFailure090, RecordingSink090
from replay import Archive
from test_setup_live_advisor_095 import stream, UID

FP2=b"fp2-test"


def terminal(uid,typ,*,status=3,reason=2,position=1,laps=3,best=80000,event=b"SEND"):
    packet=bytearray(RAW_PACKET_SIZES[typ])
    packet[:2]=b"\xea\x07"
    packet[5:7]=bytes((1,typ))
    packet[7:15]=uid
    struct.pack_into("<fII",packet,15,31.,64,64)
    if typ==8:
        packet[29]=1
        packet[30:32]=bytes((position,laps))
        packet[35:37]=bytes((status,reason))
        struct.pack_into("<I",packet,37,best)
    elif typ==3:
        packet[29:33]=event
    return bytes(packet)


class PracticeRecordingTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store=ProfileStore(Path(tmp.name)/"Data")
        self.owner=self.store.create("Pilot","Engineer")
        self.store.choose(self.owner.profile_id)
        self.root=self.store.recording_dir(self.owner.profile_id,create=True)
        self.pending=self.root/".pending"
        self.sink=RecordingSink090(store=self.store,identity=self.owner,
                                   archive=Archive(self.pending),completed_only=True)
        self.addCleanup(self.sink.close)
        self.acc=LiveAccumulator090()

    def feed(self,packet,t):
        self.acc.ingest(packet,t)
        self.sink.accept(packet,t,self.acc.snapshot(t))

    def practice(self,uid=UID,stage=1,start=0):
        for packet,t in stream(stage=stage,uid=uid,laps=3):
            # Keep the countdown positive: missing its exact zero or SEND
            # is the field failure this regression is meant to exercise.
            if packet[6]==1:
                b=bytearray(packet)
                struct.pack_into("<HH",b,38,60,1800)
                packet=bytes(b)
            self.feed(packet,start+t)

    def test_final_classification_only_saves_fp1_before_fp2(self):
        self.practice()
        self.feed(terminal(UID,8),31.)
        self.assertEqual(self.sink.completed_count,1)
        self.assertEqual(self.sink.discarded_count,0)
        rows=self.store.session_rows(self.owner.profile_id)
        self.assertEqual(len(rows),1)
        path=next(self.root.glob("*.sqlite"))
        with closing(sqlite3.connect(path)) as db:
            self.assertGreater(db.execute("SELECT count(*) FROM packets").fetchone()[0],100)
            self.assertGreater(db.execute("SELECT count(*) FROM snapshots").fetchone()[0],1)
        self.practice(FP2,2,32.)
        self.assertEqual(self.sink.completed_count,1)
        self.assertTrue(self.sink.is_recording)
        self.assertEqual(self.sink._current_uid,FP2)
        self.assertEqual(len(list(self.pending.glob("*.sqlite"))),1)

    def test_simulated_result_remains_unregistered_but_recoverable(self):
        self.practice()
        self.feed(terminal(UID,8,reason=10),31.)
        self.feed(terminal(UID,3),31.1)
        self.assertEqual(self.sink.completed_count,0)
        stage=self.sink.archive.path
        self.practice(FP2,2,32.)
        self.assertEqual(self.sink.recovery_count,1)
        self.assertTrue(stage.exists())
        self.assertEqual(self.store.session_rows(self.owner.profile_id),[])
        with closing(sqlite3.connect(stage)) as db:
            self.assertGreater(db.execute("SELECT count(*) FROM snapshots").fetchone()[0],1)
        self.assertFalse(self.sink.accept(terminal(UID,8),63.))
        self.assertEqual(self.sink._current_uid,FP2)
        ledger=[json.loads(row) for row in
                (self.root/"qa_recording_diagnostics.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any(row["result"]=="recoverable" and
                            row["reason"]=="new_session_uid_without_completion" for row in ledger))

    def test_actual_send_only_trace_saves_measured_practice_at_uid_boundary(self):
        self.practice()
        self.assertGreaterEqual(len(self.sink._measured_laps),1)
        self.feed(terminal(UID,3),31.)
        self.assertEqual(self.sink.completed_count,0)
        self.practice(FP2,2,32.)
        self.assertEqual(self.sink.completed_count,1)
        self.assertEqual(self.sink.recovery_count,0)
        self.assertEqual(len(list(self.root.glob("*_Ended.sqlite"))),1)
        self.assertEqual(self.sink._current_uid,FP2)
        ledger=[json.loads(row) for row in
                (self.root/"qa_recording_diagnostics.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any(row["reason"]=="session_ended_at_uid_transition" for row in ledger))

    def test_skipped_classification_with_driven_laps_is_ended_not_full_duration(self):
        self.practice()
        self.feed(terminal(UID,8,reason=9),31.)
        self.assertEqual(self.sink.completed_count,0)
        self.practice(FP2,2,32.)
        self.assertEqual(self.sink.completed_count,1)
        self.assertEqual(len(list(self.root.glob("*_Ended.sqlite"))),1)

    def test_flashback_without_resumed_lap_evidence_keeps_staging(self):
        self.practice()
        self.assertTrue(self.sink._measured_laps)
        self.feed(terminal(UID,3,event=b"FLBK"),31.)
        self.feed(terminal(UID,3),31.1)
        self.practice(FP2,2,32.)
        self.assertEqual(self.sink.completed_count,0)
        self.assertEqual(self.sink.recovery_count,1)

    def test_send_without_recorded_lap_does_not_publish(self):
        for packet,t in stream(laps=3):
            if t>=2.:
                break
            self.feed(packet,t)
        self.assertFalse(self.sink._measured_laps)
        self.feed(terminal(UID,3),3.)
        self.practice(FP2,2,4.)
        self.assertEqual(self.sink.completed_count,0)
        self.assertEqual(self.sink.recovery_count,1)

    def test_no_terminal_packets_keeps_fp1_in_staging(self):
        self.practice()
        first=self.sink.archive.path
        self.practice(FP2,2,32.)
        self.assertTrue(first.exists())
        self.assertEqual(self.sink.recovery_count,1)
        self.assertFalse(list(self.root.glob("*.sqlite")))
        self.assertEqual(self.sink._current_uid,FP2)

    def test_shutdown_after_unconfirmed_results_retains_recording(self):
        self.practice()
        stage=self.sink.archive.path
        self.feed(terminal(UID,3,event=b"CHQF"),31.)
        self.sink.close()
        self.assertTrue(stage.exists())
        self.assertEqual(self.sink.recovery_count,1)
        self.assertFalse(list(self.root.glob("*.sqlite")))

    def test_aborted_practice_on_shutdown_still_not_published_or_retained(self):
        self.practice()
        stage=self.sink.archive.path
        self.sink.close()
        self.assertFalse(stage.exists())
        self.assertEqual(self.sink.recovery_count,0)
        self.assertFalse(list(self.root.glob("*.sqlite")))

    def test_race_still_requires_its_existing_terminal_path(self):
        self.practice(stage=15)
        self.feed(terminal(UID,8),31.)
        self.assertEqual(self.sink.completed_count,0)
        self.feed(terminal(UID,3,event=b"RCWN"),31.1)
        self.assertEqual(self.sink.completed_count,1)

    def test_failed_registration_keeps_closed_database(self):
        self.practice()
        stage=self.sink.archive.path
        with patch.object(self.store,"register_recording",side_effect=OSError("test")):
            with self.assertRaises(RecordingFailure090):
                self.feed(terminal(UID,8),31.)
        self.assertTrue(stage.exists())
        self.assertFalse(list(self.root.glob("*.sqlite")))
        self.assertEqual(self.sink.recovery_count,1)
        with closing(sqlite3.connect(stage)) as db:
            self.assertGreater(db.execute("SELECT count(*) FROM packets").fetchone()[0],100)

    def test_invalid_classification_is_not_completion(self):
        self.practice()
        for kwargs in (dict(status=2),dict(laps=0),dict(best=0),dict(reason=10),
                       dict(position=0),dict(position=2)):
            self.feed(terminal(UID,8,**kwargs),31.)
            self.assertEqual(self.sink.completed_count,0)
        self.feed(terminal(UID,3,event=b"CHQF"),31.1)
        self.assertEqual(self.sink.completed_count,0)
        self.feed(terminal(UID,3),31.2)
        self.assertEqual(self.sink.completed_count,1)


if __name__=="__main__":
    unittest.main()
