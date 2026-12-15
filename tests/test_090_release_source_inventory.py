"""Review-only 0.9 source inventory must be complete and non-mutating."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "stage_release_manifest_090", ROOT / "ci" / "stage_release_manifest_090.py")
stage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stage)


class ReleaseSourceInventory090Tests(unittest.TestCase):
    def test_real_inventory_includes_host_and_replay_without_mutation(self):
        baseline = (ROOT / "app" / "version.json").read_bytes()
        manifest = stage.build_manifest()
        self.assertEqual(manifest["version"], "0.9.0")
        self.assertNotIn("candidate_only", manifest)
        self.assertTrue(stage.REQUIRED <= manifest["sha256"].keys())
        self.assertEqual(baseline, (ROOT / "app" / "version.json").read_bytes())

    def test_baseline_tampering_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            app = Path(td)
            (app / "version.json").write_text(json.dumps({
                "product": "AI Race Engineer", "version": "0.8.4",
                "bundle_protocol": 2, "data_schema": 1,
                "sha256": {"race.py": "0" * 64},
            }), encoding="utf-8")
            (app / "race.py").write_bytes(b"tampered")
            with self.assertRaisesRegex(RuntimeError, "baseline source modified"):
                stage.build_manifest(app)


if __name__ == "__main__":
    unittest.main()
