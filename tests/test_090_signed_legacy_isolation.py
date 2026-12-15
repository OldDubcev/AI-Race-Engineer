"""0.9 candidate must preserve the signed 0.8.4 module bytes and isolate data."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "app"
spec = importlib.util.spec_from_file_location("bootstrap_090", APP / "production_bootstrap_090.py")
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


class SignedLegacyIsolationTests(unittest.TestCase):
    def test_signed_084_storage_and_feedback_bytes_unchanged(self):
        meta = json.loads((APP / "version.json").read_text("utf-8"))
        self.assertEqual(meta["version"], "0.8.4")
        for name in ("storage.py", "bug_reports.py"):
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((APP / name).read_bytes()).hexdigest(),
                                 meta["sha256"][name])

    def test_candidate_uses_separate_legacy_compatible_data_root(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            candidate = bootstrap.data_directory(base)
            env = dict(os.environ, LOCALAPPDATA=str(candidate.parent.parent))
            env.pop("ARE_DATA_ROOT", None)
            env["PYTHONPATH"] = str(APP)
            script = ("import storage, bug_reports, pathlib, os; "
                      "base=pathlib.Path(os.environ['LOCALAPPDATA']); "
                      "assert storage.ROOT==base/'AI Race Engineer'/'Data'; "
                      "assert bug_reports.data_folder()==storage.ROOT/'feedback'")
            result = subprocess.run([sys.executable, "-c", script], env=env,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(candidate, base / "AI Race Engineer 0.9"
                             / "AI Race Engineer" / "Data")
            self.assertFalse((base / "AI Race Engineer" / "Data").exists())


if __name__ == "__main__":
    unittest.main()
