"""ARE 0.9.2 preflight: owner-accepted G4 UI, immutable source/visuals.

No user Data, UDP bind, signing keys or Release API used by these tests.
"""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "ci"), str(ROOT / "app"), str(ROOT / "client")]

from preflight_release_092 import SIGNED_ASSETS, release_member_bytes, stage_manifest
from ui.assets_090 import _NAMES, asset_file
from update_crypto import safe_app_member


class ARE092ReleaseTests(unittest.TestCase):
    def test_signed_inventory_includes_all_runtime_pngs(self):
        manifest = json.loads(stage_manifest(ROOT).read_text("utf-8"))
        self.assertEqual(manifest["version"], "0.9.2")
        self.assertEqual(manifest["launcher_entry"], "race.py")
        self.assertEqual(manifest["bundle_protocol"], 2)
        self.assertEqual(set(SIGNED_ASSETS),
                         {"assets/" + name.replace("-", "_") for name in _NAMES.values()})
        self.assertEqual(len(SIGNED_ASSETS), len(set(SIGNED_ASSETS)))
        for member in SIGNED_ASSETS:
            with self.subTest(member=member):
                self.assertTrue(safe_app_member(member))
                data = release_member_bytes(ROOT, member)
                self.assertEqual(hashlib.sha256(data).hexdigest(),
                                 manifest["sha256"][member])
                self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
                # No changes to the immutable published Launcher's filename parser.
                self.assertNotIn("-", member)
        for name in ("live_engineer_feed.py", "verified_facts.py",
                     "measured_race_status.py", "ui/live_engineer_screen.py"):
            self.assertIn(name, manifest["sha256"])

    def test_src_asset_loader_prefers_declared_version_root(self):
        # The installed versions/<sha>/ui/assets_090.py must resolve
        # versions/<sha>/assets before Launcher frozen assets.
        code = (ROOT / "app/ui/assets_090.py").read_text("utf-8")
        self.assertIn("roots = [module_path.parents[1], module_path.parents[2]]", code)
        self.assertLess(code.index("roots = [module_path.parents[1]"),
                        code.index("roots.append(Path(frozen_root))"))
        for icon in ("live_race", "live_analytics", "race_car_top"):
            self.assertTrue(asset_file(icon).is_file())

    def test_acceptance_is_specific_to_g4_qa_not_unverified_new_strategy(self):
        gate = json.loads((ROOT / "docs/ARE_092_RELEASE_ACCEPTANCE.json").read_text("utf-8"))
        self.assertTrue(gate["g4_qa_owner_accepted"])
        self.assertEqual(gate["version"], "0.9.2")
        self.assertEqual(gate["g4_qa_pr"], 150)
        notes = (ROOT / "docs/release-notes/v0.9.2.md").read_text("utf-8")
        self.assertIn("LIVE ANALYTICS", notes)
        self.assertIn("not yet included", notes)

    def test_legacy_signed_084_baseline_remains_unchanged(self):
        meta = json.loads((ROOT / "app/version.json").read_text("utf-8"))
        self.assertEqual(meta["version"], "0.8.4")


if __name__ == "__main__":
    unittest.main()
