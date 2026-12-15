"""Static guards for real production signed installation/rollback CI stage.

Test-key smoke is a separate procedure. This script must never use private
signing secrets and can run only on a disposable Windows Actions runner.
"""
import ast
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]


class SignedProductionAcceptanceTests(unittest.TestCase):
    def test_signed_windows_ci_has_genuine_prepublication_gate(self):
        workflow=(ROOT/".github/workflows/publish-release-090.yml").read_text(
            encoding="utf-8")
        self.assertIn("signed-install:",workflow)
        self.assertIn("needs: [verify, sign]",workflow)
        self.assertIn("needs: [verify, windows, sign, signed-install]",workflow)
        self.assertIn("ref: v0.8.4",workflow)
        self.assertIn("name: approved-are-090-signed-update",workflow)
        self.assertIn("--ci-production",workflow)
        self.assertIn("ci/verify_090_production_signed_ci.py",workflow)

    def test_signed_windows_acceptance_enforces_production_public_key(self):
        src=(ROOT/"ci/verify_090_production_signed_ci.py").read_text(
            encoding="utf-8")
        ast.parse(src)
        self.assertIn('load_trusted_keys(ROOT/"keys"/"release-public.json")',src)
        self.assertIn('validate_bundle(bundle,manifest.read_bytes(),keys,"v0.9.0")',src)
        self.assertIn('old_worker.apply(base,bundle,manifest,"v0.9.0")',src)
        self.assertIn("new_worker.rollback(base)",src)
        self.assertIn("if sentinel.read_bytes()!=before",src)
        self.assertIn("if old_root==ROOT",src)
        self.assertIn('os.environ.get("GITHUB_ACTIONS","").lower()',src)
        self.assertNotIn("Ed25519PrivateKey",src)
        self.assertIn("ARE_090_ACTUAL_PRODUCTION_SIGNED_084_UPGRADE_ROLLBACK_PASS",src)


if __name__=="__main__":
    unittest.main()
