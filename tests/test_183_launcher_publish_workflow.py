"""Prevent unsafe changes to the immutable Launcher 1.8.3 release workflow."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]


class Launcher183PublishWorkflowContract(unittest.TestCase):
    def test_only_successful_production_signed_main_candidate_can_publish(self):
        source=(ROOT/".github/workflows/publish-launcher-183.yml").read_text("utf-8")
        self.assertIn("workflow_run:", source)
        self.assertIn("types: [completed]", source)
        self.assertIn("workflow_run.conclusion == 'success'", source)
        self.assertIn("workflow_run.event == 'push'", source)
        self.assertIn("workflow_run.head_branch == 'main'", source)
        self.assertIn("github.event.workflow_run.head_sha", source)
        # A literal backslash before ${{ breaks actions/checkout ref and
        # can falsely appear to be a valid workflow in basic YAML tests.
        self.assertNotIn(chr(92) + "$" + "{{", source)
        self.assertIn("ref: " + "$" + "{{ github.event.workflow_run.head_sha }}", source)
        self.assertIn("GH_TOKEN: " + "$" + "{{ github.token }}", source)
        self.assertIn("latest", source)
        self.assertIn("ORIGIN_SHA", source)
        self.assertIn("launcher-183-authentic-signed-candidate", source)
        self.assertIn("embedded_trust", source)
        self.assertIn("verify_manifest", source)
        self.assertIn("sha256sum --check", source)
        self.assertIn("gh release view launcher-v1.8.3", source)
        self.assertIn("gh release create launcher-v1.8.3", source)
        self.assertIn("out/launcher-183/launcher-release.json", source)
        self.assertIn("docs/release-notes/launcher-v1.8.3-published.md", source)
        self.assertIn("permissions:\n  contents: read", source)
        self.assertIn("contents: write", source)
        self.assertNotIn("gh release delete", source)
        self.assertNotIn("--clobber", source)
        self.assertNotIn("v0.9.0 --", source)
        self.assertNotIn("AI-Race-Engineer.bundle.zip", source)
        self.assertNotIn("\n  push:", source)
        self.assertNotIn("\n  pull_request:", source)

    def test_release_notes_warn_about_first_manual_update_and_backups(self):
        notes=(ROOT/"docs/release-notes/launcher-v1.8.3-published.md").read_text("utf-8")
        for value in ("1.8.3","1.8.2","2.0","Ed25519","launcher-release.json",
                      "вручную", "одна предыдущая", "Проверить обновления Launcher"):
            self.assertIn(value, notes)


if __name__=="__main__":
    unittest.main()
