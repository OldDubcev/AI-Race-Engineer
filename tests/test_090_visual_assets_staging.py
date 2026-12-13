"""Offline verified image asset staging and release gating, no user profiles."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
from install_race_visual_assets_090 import FILES, install, inspect_archive
from ui_assets_manifest_090 import RACE_VISUALS, verify_race_visuals


class VisualStagingTests(unittest.TestCase):
    def test_exact_asset_set_and_pinned_hashes(self):
        self.assertEqual(set(FILES), {
            "assets/race_control/car-top.png",
            "assets/race_control/hud-radar.png"})
        self.assertTrue(all(len(sha) == 64 for sha, _ in FILES.values()))
        self.assertEqual(len(RACE_VISUALS), 2)

    def test_missing_visuals_fail_closed(self):
        with TemporaryDirectory() as temp:
            with self.assertRaises(FileNotFoundError):
                verify_race_visuals(temp)

    def test_release_gate_rejects_valid_png_with_unapproved_sha(self):
        from PIL import Image
        with TemporaryDirectory() as temp:
            base = Path(temp) / "assets" / "race_control"
            base.mkdir(parents=True)
            for name in ("car-top.png", "hud-radar.png"):
                dims = (800, 1200) if name == "car-top.png" else (1024, 1024)
                Image.new("RGBA", dims, (25, 90, 120, 100)).save(base / name)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                verify_race_visuals(temp)

    def test_installer_rejects_forged_image_bytes(self):
        with TemporaryDirectory() as temp:
            archive = Path(temp) / "forged.zip"
            with zipfile.ZipFile(archive, "w") as zipped:
                for name in FILES:
                    zipped.writestr(name, b"not-approved-image")
            with self.assertRaises(ValueError):
                inspect_archive(archive)

    def test_install_uses_only_fixed_target_paths(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "repository"
            archive = Path(temp) / "approved.zip"
            archive.touch()
            samples = {name:b"test-fixture" for name in FILES}
            with patch("install_race_visual_assets_090.inspect_archive",
                       return_value=samples):
                self.assertEqual(set(install(archive, root)), set(FILES))
            for name in FILES:
                self.assertEqual((root / name).read_bytes(), b"test-fixture")
            with patch("install_race_visual_assets_090.inspect_archive",
                       return_value=samples):
                self.assertEqual(set(install(archive, root)), set(FILES))
            target = root / next(iter(FILES))
            target.write_bytes(b"unapproved-change")
            with patch("install_race_visual_assets_090.inspect_archive",
                       return_value=samples):
                with self.assertRaises(FileExistsError):
                    install(archive, root)

    def test_png_paths_never_leave_project_assets(self):
        self.assertTrue(all(name.startswith("assets/race_control/")
                            and ".." not in Path(name).parts for name in FILES))


if __name__ == "__main__":
    unittest.main()
