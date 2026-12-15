"""Regression contract for launcher-only 1.8.2 runtime and signed 0.9.0."""

import ast
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ci"))
from build_windows_launcher_182 import REQUIRED_HIDDEN, REQUIRED_COLLECTIONS


class Launcher182Tests(unittest.TestCase):
    def test_pinned_launcher_binary_only_contract(self):
        manifest=json.loads((ROOT/"release"/"launcher-182.json").read_text("utf-8"))
        self.assertEqual(manifest["launcher_version"],"1.8.2")
        self.assertEqual(manifest["launcher_tag"],"launcher-v1.8.2")
        self.assertEqual(manifest["compatible_app_release"],"v0.9.0")
        self.assertTrue(manifest["signed_app_assets_unchanged"])
        baseline=json.loads((ROOT/"app"/"version.json").read_text("utf-8"))
        self.assertEqual(baseline["version"],"0.8.4")
        delivery=json.loads((ROOT/"release"/"project-delivery.json").read_text("utf-8"))
        self.assertEqual(delivery["launcher_version"],"1.8.1")

    def test_collect_real_signed_090_dynamic_imports(self):
        self.assertIn("ui",REQUIRED_COLLECTIONS)
        self.assertIn("concurrent",REQUIRED_COLLECTIONS)
        self.assertIn("concurrent.futures",REQUIRED_HIDDEN)
        self.assertIn("hmac",REQUIRED_HIDDEN)
        source=(ROOT/"ci"/"build_windows_launcher_182.py").read_text("utf-8")
        ast.parse(source)
        self.assertIn('argv[-1:-1] = extra',source)
        self.assertIn('from build_windows_launcher import ROOT',source)
        self.assertIn('verify_assets(ROOT)',source)
        self.assertIn('verify_race_visuals(ROOT)',source)
        self.assertIn('str(ROOT / "assets") + os.pathsep + "assets"',source)

    def test_launcher_host_probes_are_ci_sandboxed(self):
        src=(ROOT/"client"/"launcher_host.py").read_text("utf-8")
        ast.parse(src)
        self.assertIn("--probe-startup-imports",src)
        self.assertIn("--probe-host",src)
        self.assertIn("BASE.resolve().relative_to",src)
        self.assertIn("GITHUB_ACTIONS",src)
        self.assertNotIn("Для первого запуска из приватного репозитория",src)
        self.assertIn("type(exc).__name__",src)

    def test_signed_staging_guard_never_uses_unsigned_app_sources(self):
        source=(ROOT/"ci"/"stage_signed_090_for_launcher_182.py").read_text("utf-8")
        ast.parse(source)
        self.assertIn('validate_bundle(bundle,manifest.read_bytes(),keys,"v0.9.0")',source)
        self.assertIn("prepare_new_version(base,verified",source)
        self.assertIn("Refusing to overwrite",source)
        self.assertIn("RUNNER_TEMP",source)
        self.assertNotIn('ROOT/"app"/"race.py"',source)


if __name__=="__main__":
    unittest.main()
