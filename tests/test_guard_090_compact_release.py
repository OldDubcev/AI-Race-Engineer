"""Focused fail-closed tests for the compact ARE 0.9 release gate."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "guard_090_release", ROOT / "ci" / "guard_090_release.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class ReleaseGate090Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "docs").mkdir()
        self.meta = {"version": "0.9.0", "sha256": {
            member: "testhash" for member in guard.REQUIRED_MEMBERS}}
        self.acceptance = {
            "version": "0.9.0",
            "gates": {name: {"accepted": True,
                             "evidence": "verified-test-reference-123"}
                      for name in guard.GATES},
            "explicit_user_approval": True,
            "approval_reference": "owner-approval-reference-123",
        }

    def write(self):
        (self.root / "docs" / "ARE_090_RELEASE_ACCEPTANCE.json").write_text(
            json.dumps(self.acceptance), encoding="utf-8")

    def test_no_manifest_blocks(self):
        with self.assertRaisesRegex(RuntimeError, "missing production"):
            guard.assert_release_ready(self.root, self.meta)

    def test_accepted_manifest(self):
        self.write()
        guard.assert_release_ready(self.root, self.meta)

    def test_old_parity_gate_is_not_required(self):
        self.assertNotIn("P01_P16_parity", guard.GATES)
        self.assertNotIn("strategy.py", guard.REQUIRED_MEMBERS)
        self.write()
        guard.assert_release_ready(self.root, self.meta)

    def test_missing_or_unaccepted_gate_blocks(self):
        for name in guard.GATES:
            with self.subTest(name=name):
                self.acceptance["gates"][name]["accepted"] = False
                self.write()
                with self.assertRaisesRegex(RuntimeError, "lacks verified evidence"):
                    guard.assert_release_ready(self.root, self.meta)
                self.acceptance["gates"][name]["accepted"] = True

    def test_unapproved_release_blocks(self):
        self.acceptance["explicit_user_approval"] = False
        self.write()
        with self.assertRaisesRegex(RuntimeError, "explicit user acceptance"):
            guard.assert_release_ready(self.root, self.meta)

    def test_missing_production_member_blocks(self):
        self.write()
        del self.meta["sha256"]["entrypoint_090.py"]
        with self.assertRaisesRegex(RuntimeError, "modules missing"):
            guard.assert_release_ready(self.root, self.meta)

    def test_other_versions_unaffected(self):
        guard.assert_release_ready(self.root, {"version": "0.8.4"})


if __name__ == "__main__":
    unittest.main()
