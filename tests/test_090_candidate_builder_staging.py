"""Candidate build stages metadata only under out/, never overwrites 0.8.4."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
sys.path.insert(0, str(ROOT / "app"))
import build_windows_candidate_090 as builder
from stage_candidate_manifest_090 import build_manifest


class CandidateBuilderStagingTests(unittest.TestCase):
    def test_staged_manifest_passes_full_source_integrity(self):
        with tempfile.TemporaryDirectory() as td:
            manifest = Path(td) / "version.json"
            manifest.write_text(json.dumps(build_manifest(ROOT / "app")), encoding="utf-8")
            self.assertEqual(builder.validate_candidate_metadata(ROOT, manifest), "0.9.0")

    def test_candidate_builder_references_staged_not_legacy_manifest(self):
        source = (ROOT / "ci" / "build_windows_candidate_090.py").read_text("utf-8")
        self.assertIn("candidate-metadata", source)
        self.assertIn("validate_candidate_metadata(root, metadata_file)", source)
        self.assertIn("str(metadata_file) + os.pathsep", source)
        self.assertNotIn('str(root / "app" / "version.json") + os.pathsep', source)

    def test_091_stages_separate_native_and_app_versions(self):
        manifest = build_manifest(ROOT / "app", version="0.9.1")
        self.assertEqual(manifest["version"], "0.9.1")
        self.assertTrue(manifest["candidate_only"])
        self.assertFalse(manifest["signed"])


if __name__ == "__main__":
    unittest.main()
