"""0.9 manifest staging must preserve 0.8.4 source and reject tampering."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
from stage_candidate_manifest_090 import build_manifest, REQUIRED


class CandidateManifestStagingTests(unittest.TestCase):
    def test_real_source_manifest_is_unsigned_and_legacy_untouched(self):
        original = (ROOT / "app" / "version.json").read_bytes()
        result = build_manifest(ROOT / "app")
        self.assertEqual(result["version"], "0.9.0")
        self.assertTrue(result["candidate_only"])
        self.assertFalse(result["signed"])
        self.assertEqual((ROOT / "app" / "version.json").read_bytes(), original)
        for name in REQUIRED:
            self.assertEqual(result["sha256"][name],
                             hashlib.sha256((ROOT / "app" / name).read_bytes()).hexdigest())

    def test_tampered_baseline_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            app = Path(td)
            (app / "storage.py").write_text("tampered", encoding="utf-8")
            (app / "version.json").write_text(json.dumps({
                "product": "AI Race Engineer", "version": "0.8.4",
                "sha256": {"storage.py": "0" * 64}
            }), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "baseline modified"):
                build_manifest(app)


if __name__ == "__main__":
    unittest.main()
