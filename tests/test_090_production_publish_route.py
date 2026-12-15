"""Only accepted 0.9.0 metadata can enter the dedicated publication route."""
import ast
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "preflight_release_090", ROOT / "ci" / "preflight_release_090.py")
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class ProductionReleaseRouteTests(unittest.TestCase):
    def test_baseline_084_never_passes_090_publication(self):
        # The original signed 0.8.4 metadata stays immutable.
        # Staged 0.9 manifest cannot bypass missing owner evidence.
        with self.assertRaisesRegex(RuntimeError, "missing compact production acceptance"):
            module.verify_release_source(ROOT)

    def test_builder_uses_production_entry_and_acceptance(self):
        source = (ROOT / "ci" / "build_windows_release_090.py").read_text("utf-8")
        ast.parse(source)
        self.assertIn("stage_manifest(root)", source)
        self.assertIn("production_bootstrap_090.py", source)
        self.assertIn("str(metadata_file) + os.pathsep", source)
        self.assertNotIn("str(app / \"version.json\") + os.pathsep", source)
        self.assertNotIn("stage_candidate_manifest_090", source)
        self.assertNotIn("candidate-metadata", source)
        signing=(ROOT / "ci" / "build_release.py").read_text("utf-8")
        self.assertIn("ARE_RELEASE_090_STAGED", signing)
        self.assertIn("manifest_path.read_bytes()", signing)
        self.assertIn("stage_manifest(ROOT)", signing)
        self.assertIn("release_member_bytes(ROOT,name)", signing)
        self.assertIn("launcher_entry",
                      (ROOT / "ci" / "preflight_release_090.py").read_text("utf-8"))

    def test_manual_publication_isolated_from_legacy_084(self):
        new = (ROOT / ".github" / "workflows" /
               "publish-release-090.yml").read_text("utf-8")
        old = (ROOT / ".github" / "workflows" /
               "publish-release.yml").read_text("utf-8")
        self.assertIn("workflow_dispatch:", new)
        self.assertNotIn("on:\n  push:", new)
        self.assertIn("python ci/preflight_release_090.py", new)
        self.assertIn("python ci/build_windows_release_090.py", new)
        self.assertIn("python ci/build_release.py", new)
        self.assertIn("gh release create", new)
        self.assertIn("gh release view", new)
        self.assertIn("sha256sum --check", new)
        self.assertIn("needs: [verify, windows, sign, signed-install]", new)
        self.assertIn("ci/verify_090_production_signed_ci.py", new)
        self.assertIn("ref: v0.8.4", new)
        self.assertIn("name: approved-are-090-signed-update", new)
        self.assertNotIn("gh release delete", new)
        self.assertNotIn("AI-Race-Launcher-v0.8.4-Windows.zip", new)
        self.assertIn("workflow_dispatch:", old)
        self.assertNotIn("on:\n  push:", old)


if __name__ == "__main__":
    unittest.main()
