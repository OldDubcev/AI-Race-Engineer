"""G4 UI regression: visible LIVE ordering and distinct bundled PNGs."""
from pathlib import Path
import sys
import tkinter as tk
import unittest
from types import SimpleNamespace
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from ui.app_shell_090 import AppShell090
from ui.live_screens_090 import LiveScreens090
from ui.assets_090 import asset_file

class G4NavigationTests(unittest.TestCase):
    def test_live_assets_are_real_different_pngs(self):
        from PIL import Image
        for key in ("live_race", "live_analytics"):
            with Image.open(asset_file(key)) as icon:
                self.assertEqual(icon.size, (48, 48))
                self.assertEqual(icon.format, "PNG")
        self.assertNotEqual(asset_file("live_race").read_bytes(),
                            asset_file("live_analytics").read_bytes())

    def test_installed_live_analytics_immediately_after_live_race(self):
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable; Windows QA runs real Tk")
        self.addCleanup(root.destroy)
        shell = AppShell090(root)
        shell.pack(fill="both", expand=True)
        service = SimpleNamespace(latest=lambda: None)
        adapter = LiveScreens090(shell, service)
        self.addCleanup(adapter.close)
        expected = ("live_race", "live_analytics", "overview", "replay",
                    "profiles", "peloton")
        self.assertEqual(tuple(key for key, title in shell.sections), expected)
        actual = [key for row in shell.sidebar.pack_slaves()
                  for key, widget in shell._nav_rows.items() if row == widget]
        self.assertEqual(tuple(actual), expected)
        self.assertIsNot(shell._nav_icons["live_race"].image_ref,
                         shell._nav_icons["live_analytics"].image_ref)

    def test_position_arg_requires_valid_integer(self):
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(root.destroy)
        from ui.section_registry_090 import Section090
        shell = AppShell090(root)
        for bad in (-1, 999, 1.0, True):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                shell.add_section(Section090("faux", "not present", "overview"), position=bad)

if __name__ == "__main__":
    unittest.main()
