"""0.9.1 storage routing must preserve signed 0.8.4 modules and old user Data."""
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

    def test_091_clean_root_and_populated_090_legacy_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            canonical = bootstrap.data_directory(base)
            legacy = bootstrap.legacy_data_directory(base)
            self.assertEqual(bootstrap.select_data_directory(base), canonical)
            self.assertEqual(canonical, base / "AI Race Engineer" / "Data")

            # Signed 0.8.4 storage/feedback code MUST remain unchanged; with
            # no LOCALAPPDATA override on a clean install it resolves to the
            # same shared Launcher Data that production bootstrap selected.
            script = ("import storage, bug_reports, pathlib, os; "
                      "base=pathlib.Path(os.environ['LOCALAPPDATA']); "
                      "assert storage.ROOT==base/'AI Race Engineer'/'Data'; "
                      "assert bug_reports.data_folder()==storage.ROOT/'feedback'")
            env = dict(os.environ, LOCALAPPDATA=str(base))
            env.pop("ARE_DATA_ROOT", None)
            env["PYTHONPATH"] = str(APP)
            result = subprocess.run([sys.executable, "-c", script], env=env,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(legacy.exists())

            # An installed 0.9.0 may contain profiles/recordings in its
            # original prerelease path. Never silently relocate them.
            legacy.mkdir(parents=True)
            sentinel = legacy / "registry.sqlite"
            sentinel.write_bytes(b"synthetic immutable old profile")
            self.assertEqual(bootstrap.select_data_directory(base), legacy)
            legacy_env = dict(env, LOCALAPPDATA=str(legacy.parent.parent))
            result = subprocess.run([sys.executable, "-c", script],
                                    env=legacy_env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(sentinel.read_bytes(),
                             b"synthetic immutable old profile")



if __name__ == "__main__":
    unittest.main()
