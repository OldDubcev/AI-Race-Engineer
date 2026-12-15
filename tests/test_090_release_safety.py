"""Compact 0.9.x signed-release guard: fail closed until real acceptance."""
from pathlib import Path
import importlib.util
import json
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "guard_090_release", ROOT / "ci" / "guard_090_release.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class ReleaseSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "docs").mkdir()
        self.meta = {
            "product": "AI Race Engineer", "version": "0.9.0",
            "bundle_protocol": 2, "data_schema": 1, "sha256": {},
        }
        self.path = self.root / "docs" / "ARE_090_RELEASE_ACCEPTANCE.json"

    def acceptance(self):
        return {
            "version": "0.9.0", "scope_contract": guard.CONTRACT,
            "gates": {gate: {"accepted": True, "evidence": "https://github.com/example/proof"}
                      for gate in guard.GATES},
            "explicit_user_approval": True,
            "approval_reference": "written approval reference",
        }

    def write(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def test_feedback_deferred_but_core_release_guards_still_mandatory(self):
        self.assertNotIn("feedback", guard.GATES)
        self.assertEqual(len(guard.GATES), 9)
        self.assertIn("feedback-deferred", guard.CONTRACT)
        self.meta["sha256"] = {name: "placeholder"
                               for name in guard.REQUIRED_MODULES}
        doc = self.acceptance()
        self.assertNotIn("feedback", doc["gates"])
        self.write(doc)
        guard.assert_release_ready(self.root, self.meta)
        # Old acceptance contracts or incomplete PS5/rollback evidence cannot
        # bypass release safety after the owner has deferred feedback.
        doc["scope_contract"] = "ARE-0.9.0-compact-v1"
        self.write(doc)
        with self.assertRaisesRegex(RuntimeError, "incorrect release scope"):
            guard.assert_release_ready(self.root, self.meta)
        doc["scope_contract"] = guard.CONTRACT
        doc["gates"]["signed_update_rollback"]["accepted"] = False
        self.write(doc)
        with self.assertRaisesRegex(RuntimeError, "signed_update_rollback"):
            guard.assert_release_ready(self.root, self.meta)

    def test_existing_stable_084_is_not_blocked(self):
        guard.assert_release_ready(self.root, {"version": "0.8.4"})

    def test_current_090_is_blocked_without_acceptance(self):
        with self.assertRaisesRegex(RuntimeError, "BLOCKED"):
            guard.assert_release_ready(self.root, self.meta)

    def test_old_full_parity_gate_does_not_authorize_compact_release(self):
        doc = self.acceptance()
        doc.pop("scope_contract")
        doc["gates"] = {name: {"accepted": True, "evidence": "historical pass only"}
                        for name in ("G1_production_host", "G2_live_recording",
                                     "G3_replay_strategy", "G4_windows_ux",
                                     "G5_signed_launcher_update", "P01_P16_parity")}
        self.write(doc)
        with self.assertRaisesRegex(RuntimeError, "incorrect release scope"):
            guard.assert_release_ready(self.root, self.meta)

    def test_empty_or_fake_approval_does_not_pass(self):
        doc = self.acceptance()
        doc["gates"] = {}
        doc["explicit_user_approval"] = False
        self.write(doc)
        with self.assertRaisesRegex(RuntimeError, "missing compact-scope gates"):
            guard.assert_release_ready(self.root, self.meta)
        doc["gates"] = {name: {"accepted": True, "evidence": ""}
                        for name in guard.GATES}
        self.write(doc)
        with self.assertRaisesRegex(RuntimeError, "lacks verified evidence"):
            guard.assert_release_ready(self.root, self.meta)
        for gate in guard.GATES:
            doc["gates"][gate]["evidence"] = "https://github.com/example/proof"
        self.write(doc)
        with self.assertRaisesRegex(RuntimeError, "user acceptance missing"):
            guard.assert_release_ready(self.root, self.meta)

    def test_unsigned_candidate_is_not_a_release_manifest(self):
        self.write(self.acceptance())
        self.meta["candidate_only"] = True
        self.meta["signed"] = False
        with self.assertRaisesRegex(RuntimeError, "candidate metadata"):
            guard.assert_release_ready(self.root, self.meta)

    def test_wrong_protocol_and_schema_still_block(self):
        self.write(self.acceptance())
        for field, value in (("bundle_protocol", 1), ("data_schema", 2)):
            with self.subTest(field=field):
                old = self.meta[field]
                self.meta[field] = value
                with self.assertRaisesRegex(RuntimeError, "updater metadata"):
                    guard.assert_release_ready(self.root, self.meta)
                self.meta[field] = old

    def test_complete_compact_acceptance_still_requires_production_modules(self):
        self.write(self.acceptance())
        with self.assertRaisesRegex(RuntimeError, "production modules"):
            guard.assert_release_ready(self.root, self.meta)
        self.meta["sha256"] = {name: "placeholder"
                               for name in guard.REQUIRED_MODULES}
        # Only the acceptance-gate shape passes. The builder validates hashes.
        guard.assert_release_ready(self.root, self.meta)

    def test_wrong_version_and_false_evidence_still_block(self):
        doc = self.acceptance()
        doc["version"] = "0.9.1"
        self.write(doc)
        with self.assertRaisesRegex(RuntimeError, "version mismatch"):
            guard.assert_release_ready(self.root, self.meta)
        doc["version"] = "0.9.0"
        doc["gates"]["live_race_udp_ps5"]["accepted"] = False
        self.write(doc)
        with self.assertRaisesRegex(RuntimeError, "live_race_udp_ps5"):
            guard.assert_release_ready(self.root, self.meta)


if __name__ == "__main__":
    unittest.main()
