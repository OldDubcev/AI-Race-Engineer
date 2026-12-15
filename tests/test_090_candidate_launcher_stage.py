"""Runner-only frozen Launcher stage must not modify existing user data."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
from stage_candidate_launcher_090 import stage_unsigned_ci_source


class CandidateLauncherStageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.runner = Path(self.temp.name)
        self.local = self.runner / "ARE-090-launcher-e2e"
        self.local.mkdir()
        self.env = {
            "GITHUB_ACTIONS": "true", "RUNNER_TEMP": str(self.runner),
            "LOCALAPPDATA": str(self.local),
        }

    def test_stages_real_source_without_changing_084_or_data(self):
        original = (ROOT / "app" / "version.json").read_bytes()
        key = stage_unsigned_ci_source(ROOT, self.env)
        self.assertRegex(key, r"^[a-f0-9]{20}$")
        base = self.local / "AI Race Engineer"
        folder = base / "versions" / key
        self.assertTrue((folder / "production_bootstrap_090.py").is_file())
        self.assertEqual((base / "active-version.txt").read_text("utf-8"), key)
        self.assertFalse((base / "Data").exists())
        self.assertFalse((self.local / "AI Race Engineer 0.9").exists())
        self.assertEqual((ROOT / "app" / "version.json").read_bytes(), original)
        self.assertTrue((base / "update_trust.json").is_file())

    def test_refuses_real_user_root_or_non_ci_environment(self):
        for env in (
            dict(self.env, GITHUB_ACTIONS="false"),
            dict(self.env, LOCALAPPDATA=str(self.runner.parent)),
        ):
            with self.subTest(env=env):
                with self.assertRaises(RuntimeError):
                    stage_unsigned_ci_source(ROOT, env)
        self.assertFalse((self.local / "AI Race Engineer").exists())

    def test_refuses_to_replace_any_existing_installation(self):
        base = self.local / "AI Race Engineer"
        base.mkdir()
        marker = base / "keep.txt"
        marker.write_text("unchanged", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "empty installed root"):
            stage_unsigned_ci_source(ROOT, self.env)
        self.assertEqual(marker.read_text("utf-8"), "unchanged")


if __name__ == "__main__":
    unittest.main()
