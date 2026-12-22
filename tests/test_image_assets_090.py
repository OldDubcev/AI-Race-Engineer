"""ARE 0.9 external assets, Tk and future PyInstaller compatibility tests."""
from pathlib import Path
import sys
import tkinter as tk
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "ci"))

from ui.assets_090 import asset_file, image, install_window_icon
from ui.app_shell_090 import AppShell090
from ui.dashboard_090 import RaceDashboard090
from ui_assets_manifest_090 import REQUIRED, pyinstaller_asset_args, verify_assets


class AssetFileTests(unittest.TestCase):
    def test_all_required_files_exist_and_have_correct_signatures(self):
        self.assertTrue(verify_assets())
        self.assertEqual(len(REQUIRED), 14)
        self.assertIn("icons/setup_lab.png", REQUIRED)
        self.assertNotEqual(asset_file("setup_lab").read_bytes(), asset_file("tyres").read_bytes())
        self.assertTrue(asset_file("logo").is_file())
        self.assertTrue(asset_file("window").is_file())

    def test_distinct_external_live_pngs_are_not_fallback_house(self):
        from hashlib import sha256
        racing = asset_file("live_race")
        analytics = asset_file("live_analytics")
        self.assertNotEqual(sha256(racing.read_bytes()).digest(),
                            sha256(analytics.read_bytes()).digest())
        self.assertNotEqual(sha256(racing.read_bytes()).digest(),
                            sha256(asset_file("overview").read_bytes()).digest())

    def test_resource_loader_does_not_accept_unsafe_paths(self):
        for name in ("../../private.sqlite", "missing", "", "assets/icons/pace.png"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                asset_file(name)

    def test_pyinstaller_manifest_is_opt_in_and_explicit(self):
        args = pyinstaller_asset_args()
        self.assertEqual(args[0], "--add-data")
        self.assertEqual(args[2], "--icon")
        self.assertTrue(args[3].endswith("are-window-icon.ico"))
        self.assertIn("assets", args[1])

    def test_new_appshell_import_uses_images_not_runtime_vector_drawing(self):
        text = (ROOT / "app" / "ui" / "app_shell_090.py").read_text(
            encoding="utf-8")
        self.assertNotIn("draw_mark(", text)
        self.assertNotIn("draw_navigation_icon(", text)
        self.assertIn('image(self, "logo"', text)


class AssetTkTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("No display — run on Windows Tk for visual smoke")
        self.addCleanup(self.root.destroy)

    def test_logo_and_window_icon_are_real_loadable_pngs(self):
        logo = image(self.root, "logo", subsample=2)
        self.assertEqual((logo.width(), logo.height()), (122, 40))
        icon = install_window_icon(self.root)
        self.assertEqual((icon.width(), icon.height()), (64, 64))
        self.assertIs(icon, self.root._are_icon_090)

    def test_shell_images_are_released_on_tk_main_thread(self):
        shell = AppShell090(self.root)
        photo = self.root._are_icon_090
        self.assertIs(install_window_icon(self.root), photo)
        nav_icons = tuple(shell._nav_icons.values())
        shell.destroy()  # must run on UI thread, not later worker GC
        self.assertIsNone(shell._logo_photo)
        self.assertTrue(all(icon.image_ref is None for icon in nav_icons))
        # Toplevel still owns one shared icon until the real window exits.
        self.assertIs(self.root._are_icon_090, photo)

    def test_all_navigation_icons_load_at_target_resolution(self):
        for name in ("overview", "pace", "compare", "debrief",
                     "tyres", "replay", "profiles", "live_race", "live_analytics", "setup_lab"):
            with self.subTest(name=name):
                loaded = image(self.root, name, subsample=2)
                self.assertEqual((loaded.width(), loaded.height()), (24, 24))

    def test_switching_sections_keeps_photoimage_refs_and_replay_hooks(self):
        shell = AppShell090(self.root)
        shell.pack(fill="both", expand=True)
        self.assertEqual(shell.current_section, "live_race")
        shell.select("overview")
        self.assertTrue(any(isinstance(w, RaceDashboard090)
                            for w in shell.content.winfo_children()))
        self.assertTrue(all(w.image_ref is not None
                            for w in shell._nav_icons.values()))
        shell.select("replay")
        self.assertEqual(shell.current_section, "replay")
        shell.select("overview")
        shell.unregister_screen("overview")
        self.assertTrue(any(isinstance(w, RaceDashboard090)
                            for w in shell.content.winfo_children()))


if __name__ == "__main__":
    unittest.main()
