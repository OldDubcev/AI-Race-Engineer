"""Opt-in Replay read-only SQLite checks. All data are synthetic and temporary."""
from pathlib import Path
from contextlib import closing
import hashlib
import json
from tempfile import TemporaryDirectory
import sqlite3
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from replay import load
from ui.replay_readonly_090 import load_readonly


class ReadOnlyReplayTests(unittest.TestCase):
    def test_existing_recording_can_be_read_without_writing(self):
        with TemporaryDirectory() as root:
            file = Path(root) / "fixture.sqlite"
            with closing(sqlite3.connect(file)) as db:
                db.execute("CREATE TABLE snapshots(t REAL, state TEXT)")
                db.execute("CREATE TABLE packets(t REAL, b BLOB)")
                db.execute('INSERT INTO snapshots VALUES (1, ?)',
                           ('{"data":{"lap":1,"lastlap":90000}}',))
                db.commit()
            before = file.read_bytes()
            rows = load_readonly(file, clean=False)
            after = file.read_bytes()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][1]["data"]["lap"], 1)
            self.assertEqual(after, before)

    def test_missing_database_does_not_get_created(self):
        with TemporaryDirectory() as root:
            file = Path(root) / "absent.sqlite"
            with self.assertRaises((sqlite3.Error, OSError)):
                load_readonly(file)
            self.assertFalse(file.exists())

    def test_signed_legacy_replay_has_exact_manifest_hash(self):
        app = Path(__file__).resolve().parents[1] / "app"
        manifest = json.loads((app / "version.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256((app / "replay.py").read_bytes()).hexdigest(),
                         manifest["sha256"]["replay.py"])

    def test_raw_parity_with_legacy_source_reader(self):
        with TemporaryDirectory() as root:
            file = Path(root) / "parity.sqlite"
            with closing(sqlite3.connect(file)) as db:
                db.execute("CREATE TABLE snapshots(t REAL, state TEXT)")
                db.execute("CREATE TABLE packets(t REAL, b BLOB)")
                for i in range(3):
                    db.execute("INSERT INTO snapshots VALUES (?,?)",
                               (i, json.dumps({"data": {"lap": i + 1}})))
                db.commit()
            self.assertEqual(load_readonly(file), load(file))

    def test_old_legacy_signature_stays_supported(self):
        # The old caller does not need to provide any new argument.
        with TemporaryDirectory() as root:
            file = Path(root) / "legacy.sqlite"
            with closing(sqlite3.connect(file)) as db:
                db.execute("CREATE TABLE snapshots(t REAL, state TEXT)")
                db.execute("CREATE TABLE packets(t REAL, b BLOB)")
                db.execute('INSERT INTO snapshots VALUES (0, ?)',
                           ('{"data":{"lap":1}}',))
                db.commit()
            self.assertEqual(len(load(file, clean=False)), 1)


if __name__ == "__main__":
    unittest.main()
