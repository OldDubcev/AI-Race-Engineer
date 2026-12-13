"""G3 QA existing SQLite opt-in registration, read-only source contract."""
from pathlib import Path
from contextlib import closing
import hashlib
import sqlite3
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from profiles import ProfileStore
from ui.replay_import_090 import (
    ReplayImportError090, register_existing_qa_recording_090)


def raw_packet():
    b=bytearray(1448)
    struct.pack_into("<H", b, 0, 2026)
    b[5]=1
    b[6]=6
    b[7:15]=b"RACEUID1"
    b[27]=4
    struct.pack_into("<fII", b, 15, 10.0, 2, 2)
    return bytes(b)


class ImportExistingQaRecordingTests(unittest.TestCase):
    def setUp(self):
        self.home=tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.store=ProfileStore(self.home.name)
        self.pilot=self.store.create("Test", "Engineer")
        self.other=self.store.create("Other", "Engineer")
        self.path=self.store.recording_dir(self.pilot.profile_id) / "Bahrain.sqlite"
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("create table packets(t REAL,b BLOB)")
            db.execute("create table snapshots(t REAL,state TEXT)")
            db.execute("insert into packets values (?,?)",
                       (0, zlib.compress(raw_packet())))
            db.execute("insert into snapshots values (?,?)", (0, "{}"))
            db.commit()
        self.idle=lambda path: False

    def import_it(self, idle=None, path=None, profile=None):
        return register_existing_qa_recording_090(
            self.store, profile or self.pilot.profile_id,
            path or self.path, is_recording_active=idle or self.idle)

    def test_explicit_import_registers_ownership_without_modifying_source(self):
        before=hashlib.sha256(self.path.read_bytes()).digest()
        self.assertEqual(self.store.sessions(self.pilot.profile_id), [])
        self.assertEqual(self.import_it(), self.path)
        self.assertEqual(len(self.store.sessions(self.pilot.profile_id)), 1)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), before)
        self.assertFalse(self.path.with_name(self.path.name+"-wal").exists())
        self.import_it()
        self.assertEqual(len(self.store.sessions(self.pilot.profile_id)), 1)

    def test_writer_and_wrong_owner_and_external_location_refused(self):
        with self.assertRaises(ReplayImportError090):
            self.import_it(idle=lambda path: True)
        with self.assertRaises(ReplayImportError090):
            self.import_it(idle=lambda path: None)
        with self.assertRaises(ReplayImportError090):
            self.import_it(profile=self.other.profile_id)
        external=Path(self.home.name)/"outside.sqlite"
        external.write_bytes(self.path.read_bytes())
        with self.assertRaises(ReplayImportError090):
            self.import_it(path=external)
        self.assertEqual(self.store.sessions(self.pilot.profile_id), [])

    def test_invalid_or_incomplete_archive_refused_without_ledger_write(self):
        self.path.write_bytes(b"not sqlite")
        with self.assertRaises(ReplayImportError090):
            self.import_it()
        self.assertEqual(self.store.sessions(self.pilot.profile_id), [])

    def test_symlink_refused(self):
        link=self.path.with_name("linked.sqlite")
        try:
            link.symlink_to(self.path)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(ReplayImportError090):
            self.import_it(path=link)
        self.assertEqual(self.store.sessions(self.pilot.profile_id), [])


if __name__=="__main__":
    unittest.main()
