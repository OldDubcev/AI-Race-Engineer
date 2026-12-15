"""Explicit 0.9 storage routing must not alter 0.8.4 defaults."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "app"


class ExplicitDataRoot090Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.env = dict(os.environ, LOCALAPPDATA=str(self.base),
                        PYTHONPATH=str(APP))
        self.env.pop("ARE_DATA_ROOT", None)

    def run_python(self, script, env):
        return subprocess.run([sys.executable, "-c", script], env=env,
                              capture_output=True, text=True, check=True)

    def test_legacy_default_is_unchanged_and_lazy(self):
        self.run_python(
            "import storage, bug_reports; "
            "assert storage.ROOT == bug_reports.data_folder().parent; "
            "assert not storage.ROOT.exists()", self.env)
        self.assertFalse((self.base / "AI Race Engineer").exists())

    def test_explicit_override_routes_both_modules(self):
        target = self.base / "ARE isolated" / "Data"
        env = dict(self.env, ARE_DATA_ROOT=str(target))
        self.run_python(
            "import storage, bug_reports, os, pathlib; "
            "p=pathlib.Path(os.environ['ARE_DATA_ROOT']); "
            "assert storage.ROOT==p; "
            "assert bug_reports.data_folder()==p/'feedback'; "
            "assert not p.exists()", env)
        self.assertFalse(target.exists())

    def test_explicit_report_base_takes_priority(self):
        target = self.base / "ARE isolated" / "Data"
        env = dict(self.env, ARE_DATA_ROOT=str(target))
        self.run_python(
            "import bug_reports, pathlib; "
            "assert bug_reports.data_folder(pathlib.Path('custom'))"
            "==pathlib.Path('custom')", env)

    def test_feedback_creates_only_isolated_directory(self):
        target = self.base / "ARE isolated" / "Data"
        env = dict(self.env, ARE_DATA_ROOT=str(target))
        self.run_python(
            "import bug_reports; "
            "bug_reports.create_report('Test', 'Detail', 'Steps', 'v0.9.0'); "
            "assert len(bug_reports.list_reports())==1", env)
        self.assertTrue((target / "feedback").is_dir())
        self.assertFalse((self.base / "AI Race Engineer").exists())


if __name__ == "__main__":
    unittest.main()
