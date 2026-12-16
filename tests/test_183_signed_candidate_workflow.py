"""Protect the manual signed 1.8.3 candidate workflow from release drift."""
from pathlib import Path
import json
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SignedCandidate183WorkflowTests(unittest.TestCase):
    def test_protected_main_candidate_only_no_release_or_app_overwrite(self):
        source = (ROOT / ".github/workflows/launcher-183-signed-candidate.yml").read_text("utf-8")
        self.assertIn("workflow_dispatch:", source)
        self.assertIn("\n  push:", source)
        self.assertIn("branches: [main]", source)
        self.assertIn("launcher-183-signed-candidate.yml", source)
        self.assertNotIn("\n  pull_request:", source)
        self.assertIn("contents: read", source)
        self.assertNotIn("gh release create", source)
        self.assertNotIn("contents: write", source)
        self.assertNotIn("ARE_RELEASE_SIGNING_KEY_B64: ", source.split("name: Build complete")[0])
        self.assertIn("secrets.ARE_RELEASE_SIGNING_KEY_B64", source)
        self.assertIn("python ci/build_windows_launcher_183.py", source)
        self.assertIn("python ci/sign_launcher_binary.py", source)
        self.assertIn("python ci/verify_launcher_183_signed_candidate.py", source)
        self.assertIn("launcher-183-authentic-signed-candidate", source)
        self.assertIn("Complete onedir", source.replace("COMPLETE onedir","Complete onedir"))
        self.assertIn("launcher-release.json", source)
        # Fail closed on a truncated multiline Windows smoke-check step.
        self.assertIn("- name: Pack COMPLETE onedir folder", source)
        self.assertEqual(source.count("- name: Pack COMPLETE onedir folder"), 1)
        self.assertTrue(source.rstrip().endswith("# Stable publication requires separate owner approval."))
        self.assertIn("Prove actual 0.9.0 signed app boots", source)
        self.assertIn("Signed app key invalid", source)
        self.assertIn("ARE-182-CI-FAKE-USER-DATA", source)
        self.assertNotIn("20}        shell:", source)
        self.assertIn("    @", source.replace("          $cases = @(", "    @("))

    def test_release_notes_and_signer_are_version_pinned(self):
        notes=(ROOT / "docs/release-notes/launcher-v1.8.3.md").read_text("utf-8")
        self.assertIn("NOT PUBLISHED", notes)
        self.assertIn("Ed25519", notes)
        self.assertIn("1.8.2", notes)
        self.assertIn("2.0", notes)
        manifest=json.loads((ROOT/"release/launcher-183.json").read_text("utf-8"))
        self.assertEqual(manifest["launcher_tag"],"launcher-v1.8.3")
        source=(ROOT/"ci/verify_launcher_183_signed_candidate.py").read_text("utf-8")
        self.assertIn('verify_manifest(manifest.read_bytes(), trusted, "launcher-v1.8.3")', source)
        self.assertIn("stage_runtime(signed, archive, destination, check=check)", source)
        self.assertIn("synthetic-private-recording.bin", source)


if __name__ == "__main__":
    unittest.main()
