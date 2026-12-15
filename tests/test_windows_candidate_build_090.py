"""Candidate build must never silently package 0.8.4 or QA entrypoint."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
sys.path.insert(0, str(ROOT / "app"))
spec = importlib.util.spec_from_file_location(
    "candidate_builder_090", ROOT / "ci" / "build_windows_candidate_090.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class CandidateBuild090Tests(unittest.TestCase):
    def test_current_084_manifest_refuses_candidate_build(self):
        with self.assertRaisesRegex(RuntimeError, "requires 0.9.x"):
            builder.validate_candidate_metadata(ROOT)

    def test_candidate_and_qa_are_separate(self):
        self.assertNotEqual(builder.NAME, "AI Race Engineer G3 QA")
        self.assertIn("windows-090-candidate", str(builder.OUT))
        source = (ROOT / "ci" / "build_windows_candidate_090.py").read_text("utf-8")
        self.assertIn("production_bootstrap_090.py", source)
        self.assertNotIn('str(root / "ci" / "g2_qa_app_090.py")', source)
        self.assertNotIn('"--onefile"', source)
        self.assertNotIn('"--noconsole"', source)

    def test_no_release_signing_or_publish_side_effect(self):
        source = (ROOT / "ci" / "build_windows_candidate_090.py").read_text("utf-8")
        self.assertNotIn("gh release", source)
        self.assertNotIn("signtool", source)
        self.assertNotIn("update_worker.apply", source)


if __name__ == "__main__":
    unittest.main()
