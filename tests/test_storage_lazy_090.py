"""Regression: storage imports must never create installed user directories."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"


class LazyStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.env = dict(os.environ, LOCALAPPDATA=str(self.base))
        self.env["PYTHONPATH"] = str(APP)

    def run_code(self, code):
        return subprocess.run([sys.executable, "-c", code], cwd=ROOT,
                              env=self.env, text=True, capture_output=True,
                              check=True)

    def test_import_storage_has_no_filesystem_side_effects(self):
        self.run_code("import storage; assert not storage.ROOT.exists()")
        self.assertFalse((self.base / "AI Race Engineer").exists())

    def test_profile_module_import_has_no_filesystem_side_effects(self):
        self.run_code("import profiles; assert not profiles.DEFAULT_DATA.exists()")
        self.assertFalse((self.base / "AI Race Engineer").exists())

    def test_empty_export_does_not_create_recording_directory(self):
        self.run_code("import storage; storage.export_profile("
                      "str(storage.ROOT.parent.parent / 'empty.zip'))")
        self.assertFalse((self.base / "AI Race Engineer" / "Data"
                          / "recordings").exists())

    def test_empty_import_does_not_create_recording_directory(self):
        self.run_code(
            "import storage, zipfile; "
            "p=storage.ROOT.parent/'empty.zip'; "
            "p.parent.mkdir(parents=True); "
            "zipfile.ZipFile(p,'w').close(); "
            "assert storage.import_profile(p)==0")
        self.assertFalse((self.base / "AI Race Engineer" / "Data"
                          / "recordings").exists())

    def test_valid_import_creates_directory_only_when_needed(self):
        self.run_code(
            "import storage, zipfile, sqlite3, tempfile, pathlib; "
            "p=storage.ROOT.parent/'session.zip'; "
            "p.parent.mkdir(parents=True); "
            "tmp=pathlib.Path(tempfile.mkdtemp())/'race.sqlite'; "
            "db=sqlite3.connect(tmp); "
            "db.execute('CREATE TABLE snapshots(t REAL, state BLOB)'); "
            "db.execute('CREATE TABLE packets(t REAL, b BLOB)'); "
            "db.commit(); db.close(); "
            "z=zipfile.ZipFile(p,'w'); "
            "z.write(tmp,'recordings/race.sqlite'); z.close(); "
            "assert storage.import_profile(p)==1; "
            "assert (storage.RECORDINGS/'race.sqlite').is_file()")
        self.assertTrue((self.base / "AI Race Engineer" / "Data"
                         / "recordings" / "race.sqlite").exists())


if __name__ == "__main__":
    unittest.main()
