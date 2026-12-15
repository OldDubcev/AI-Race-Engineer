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
        with self.assertRaisesRegex(RuntimeError, "refuses v0.8.x"):
            module.verify_release_source(ROOT)

    def test_builder_uses_production_entry_and_acceptance(self):
        source = (ROOT / "ci" / "build_windows_release_090.py").read_text("utf-8")
        ast.parse(source)
        self.assertIn("verify_release_source(root)", source)
        self.assertIn("production_bootstrap_090.py", source)
        self.assertIn("app / \"version.json\"", source)
        self.assertNotIn("stage_candidate_manifest_090", source)
        self.assertNotIn("candidate-metadata", source)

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
        self.assertIn("needs: [verify, windows, sign]", new)
        self.assertNotIn("gh release delete", new)
        self.assertNotIn("AI-Race-Launcher-v0.8.4-Windows.zip", new)
        self.assertIn("workflow_dispatch:", old)
        self.assertNotIn("on:\n  push:", old)


if __name__ == "__main__":
    unittest.main()
