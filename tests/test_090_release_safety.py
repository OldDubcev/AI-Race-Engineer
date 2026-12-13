"""No v0.9 publication based on a Preview-only green CI run."""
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
        self.meta = {"version": "0.9.0", "sha256": {}}

    def test_existing_stable_084_is_not_blocked(self):
        guard.assert_release_ready(self.root, {"version": "0.8.4"})

    def test_current_090_is_blocked_without_acceptance(self):
        with self.assertRaisesRegex(RuntimeError, "BLOCKED"):
            guard.assert_release_ready(self.root, self.meta)

    def test_empty_or_fake_approval_does_not_pass(self):
        doc = {"version": "0.9.0", "gates": {},
               "explicit_user_approval": False}
        path = self.root / "docs" / "ARE_090_RELEASE_ACCEPTANCE.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "missing parity gates"):
            guard.assert_release_ready(self.root, self.meta)
        doc["gates"] = {name: {"accepted": True, "evidence": ""}
                        for name in guard.GATES}
        path.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "lacks verified evidence"):
            guard.assert_release_ready(self.root, self.meta)
        for gate in guard.GATES:
            doc["gates"][gate]["evidence"] = "https://github.com/example/proof"
        path.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "user acceptance missing"):
            guard.assert_release_ready(self.root, self.meta)

    def test_all_acceptance_still_requires_signed_full_host(self):
        doc = {"version": "0.9.0",
               "gates": {gate: {"accepted": True, "evidence": "manual test proof"}
                         for gate in guard.GATES},
               "explicit_user_approval": True,
               "approval_reference": "written approval reference"}
        path = self.root / "docs" / "ARE_090_RELEASE_ACCEPTANCE.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "production modules"):
            guard.assert_release_ready(self.root, self.meta)
        self.meta["sha256"] = {name: "placeholder"
                               for name in (
                                   "race.py", "profiles.py", "replay.py",
                                   "strategy.py", "bug_reports.py",
                                   "ui/bug_report.py",
                                   "production_context_090.py",
                                   "ui/legacy_actions_port_090.py",
                                   "ui/app_shell_090.py")}
        guard.assert_release_ready(self.root, self.meta)

    def test_acceptance_wrong_version_still_blocks(self):
        path = self.root / "docs" / "ARE_090_RELEASE_ACCEPTANCE.json"
        path.write_text('{"version":"0.9.1"}', encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "version mismatch"):
            guard.assert_release_ready(self.root, self.meta)


if __name__ == "__main__":
    unittest.main()
