"""Radio persistence regression with real completed-only SQLite recording."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from engineer_conversation import RadioEntry
from engineer_radio_archive import RadioCapture, MAX_RADIO, read_journal
from profiles import ProfileStore
from recording_sink_090 import RecordingSink090
from replay import Archive, load
from replay_stream_090 import ReplayPacketCursor090, ReplayTimelineError090

UID = 0x123456789ABC
UID_BYTES = UID.to_bytes(8, "little")
UID_HEX = UID_BYTES.hex()


def packet(packet_id, size, event=None, uid=UID, player=0):
    raw = bytearray(size)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = packet_id
    struct.pack_into("<Q", raw, 7, uid)
    raw[27] = player
    if packet_id == 1:
        raw[35] = 15
        raw[36] = 3
    if packet_id == 6:
        struct.pack_into("<H", raw, 29, 285)
    if event:
        raw[29:33] = event
    return bytes(raw)


def entry(profile, sequence=1, **changes):
    return replace(RadioEntry(sequence, 1001.1 + sequence / 10, 2,
                              UID_HEX + ":0", profile, "DEFEND",
                              "Разрыв — полсекунды.", ("gap_behind",), 2, False,
                              (("gap_behind", .5),)), **changes)


class RadioRecordingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = ProfileStore(Path(self.temp.name) / "Data")
        self.identity = self.store.choose(self.store.create("Test Pilot", "Engineer").profile_id)
        self.profile = self.identity.profile_id
        self.root = self.store.recording_dir(self.profile, create=True)
        self.stage = self.root / ".pending"
        self.stage.mkdir()
        self.sink = RecordingSink090(store=self.store, identity=self.identity,
                                     archive=Archive(self.stage), completed_only=True)
        self.addCleanup(self.sink.close)

    def start_race(self, uid=UID):
        self.sink.accept(packet(1, 926, uid=uid), 1000.)
        snap = SimpleNamespace(status="LIVE", session_uid=uid.to_bytes(8, "little").hex(),
                               player_car_index=0, data={"speed": 285, "lap": 2}, field={})
        self.sink.accept(packet(6, 1448, uid=uid), 1001., snapshot=snap)

    def finish(self, uid=UID):
        self.sink.accept(packet(3, 45, b"CHQF", uid), 1005.)
        self.sink.accept(packet(3, 45, b"SEND", uid), 1006.)
        self.sink.accept(packet(8, 1134, uid=uid), 1007.)
        self.assertEqual(self.sink.completed_count, 1)
        return next(self.root.glob("*.sqlite"))

    def test_completed_capture_preserves_actual_chronology_across_flashback(self):
        self.start_race()
        first = entry(self.profile)
        self.assertTrue(self.sink.capture_radio(first))
        flash = bytearray(packet(3, 45, b"FLBK"))
        struct.pack_into("<If", flash, 33, 5, 1.)
        self.sink.accept(bytes(flash), 1002.)
        second = entry(self.profile, 2, created_at=1003., lap=1, text="Пит-стоп завершён.")
        self.assertTrue(self.sink.capture_radio(second))
        self.assertFalse(self.sink.capture_radio(second))
        path = self.finish()
        self.assertFalse(self.sink.capture_radio(entry(self.profile, 3)))
        self.assertFalse(list(self.stage.glob("*.sqlite")))
        self.assertEqual(len(load(path)), 1)
        with ReplayPacketCursor090(path, profile_id=self.profile, authorize=lambda *_: True) as cursor:
            history = cursor.read_radio_journal()
        self.assertEqual(history["status"], "available")
        rows = history["entries"]
        self.assertEqual([r.sequence for r in rows], [1, 2])
        self.assertEqual([r.lap for r in rows], [2, 1])
        self.assertEqual(tuple(r.text for r in rows), (first.text, second.text))
        self.assertAlmostEqual(rows[1].capture_seconds, 3.)
        self.assertEqual(rows[0].measurements, (("gap_behind", .5),))

    def test_reject_foreign_owner_simulation_probe_and_prestart(self):
        self.assertFalse(self.sink.capture_radio(entry(self.profile)))
        self.start_race()
        for sample in (entry("wrong"),
                       entry(self.profile, session_key="bbbbbbbbbbbbbbbb:0"),
                       entry(self.profile, session_key=UID_HEX+":1"),
                       entry(self.profile, simulation=True),
                       entry(self.profile, code="VOICE_TEST"),
                       entry(self.profile, created_at=999.)):
            self.assertFalse(self.sink.capture_radio(sample))
        path = self.finish()
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(read_journal(db, 7.)["status"], "empty")

    def test_abandoned_race_not_saved_and_new_uid_clears_buffer(self):
        self.start_race()
        self.assertTrue(self.sink.capture_radio(entry(self.profile)))
        new_uid = UID+1
        self.start_race(new_uid)
        self.assertFalse(self.sink.capture_radio(entry(self.profile, 2)))
        self.assertTrue(self.sink.capture_radio(entry(self.profile, 3, session_key=new_uid.to_bytes(8, "little").hex()+":0")))
        path = self.finish(new_uid)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual([r.sequence for r in read_journal(db, 7.)["entries"]], [3])
        self.assertEqual(len(list(self.root.glob("*.sqlite"))), 1)
        self.assertEqual(self.sink.discarded_count, 1)

    def test_capture_is_thread_safe_and_bounded(self):
        cap = RadioCapture(self.profile)
        cap.begin(UID_BYTES, 0, 1000.)
        def producer():
            for n in range(1, MAX_RADIO+21):
                cap.submit(entry(self.profile, n))
        t=threading.Thread(target=producer)
        t.start()
        t.join()
        rows = cap.seal(2000.)
        self.assertEqual(len(rows), MAX_RADIO)
        self.assertEqual(rows[-1].sequence, MAX_RADIO+20)
        self.assertFalse(cap.submit(entry(self.profile, MAX_RADIO+21)))

    def test_optional_journal_write_failure_preserves_completed_race(self):
        self.start_race()
        self.assertTrue(self.sink.capture_radio(entry(self.profile)))
        with patch("recording_sink_090.write_journal", side_effect=sqlite3.OperationalError("test")):
            path = self.finish()
        self.assertIsNotNone(self.sink.radio_error)
        self.assertEqual(len(load(path)), 1)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(read_journal(db, 7.)["status"], "unavailable")

    def test_legacy_or_corrupt_optional_table_never_breaks_replay(self):
        a = Archive(self.root)
        a.add(packet(1, 926), 1000.)
        path = a.path
        a.close()
        allowed = [True]
        cursor = ReplayPacketCursor090(path, profile_id=self.profile, authorize=lambda *_: allowed[0])
        cursor.open()
        self.addCleanup(cursor.close)
        self.assertEqual(cursor.read_radio_journal()["status"], "unavailable")
        allowed[0] = False
        with self.assertRaises(ReplayTimelineError090):
            cursor.read_radio_journal()
        cursor.close()
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE engineer_radio_v1(x TEXT)")
            db.commit()
            self.assertEqual(read_journal(db, 0.)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
