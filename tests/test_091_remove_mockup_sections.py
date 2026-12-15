"""0.9.1 regression: mockup-only navigation is gone, core screens remain.

No real profile, recording, UDP socket or user Data is opened.
"""
import pathlib
import sys
import tkinter as tk
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))

from ui.app_shell_090 import APPROVED_NAV, AppShell090
from ui.layout_contract import PANELS, SECTIONS, panels_for, validate_registry
from ui.dashboard_090 import RaceDashboard090

REMOVED = frozenset({"pace", "debrief", "tyres"})
EXPECTED_DEFAULT = ("live_race", "overview", "replay", "profiles")


class RemovedMockupRoutesContract(unittest.TestCase):
    def test_removed_routes_are_not_in_any_public_navigation_manifest(self):
        self.assertEqual(APPROVED_NAV, EXPECTED_DEFAULT)
        self.assertTrue(validate_registry())
        keys = tuple(k for k, _ in SECTIONS)
        self.assertEqual(keys[:2], ("live_race", "overview"))
        self.assertFalse(REMOVED.intersection(keys))
        self.assertFalse(REMOVED.intersection(APPROVED_NAV))
        self.assertFalse(REMOVED.intersection(p.section for p in PANELS))
        self.assertEqual(dict(SECTIONS)["replay"], "REPLAY STUDIO")
        self.assertEqual(dict(SECTIONS)["peloton"], "Пелотон")
        self.assertEqual(dict(SECTIONS)["profiles"], "Профиль")
        self.assertEqual(dict(SECTIONS)["diagnostics"], "Диагностика")

    def test_remove_only_navigation_not_shared_overview_telemetry(self):
        # The 'Обзор' dashboard is a different feature; keep its existing cards.
        self.assertIn("pace-trend", [p.key for p in PANELS])
        self.assertIn("tyre-trend", [p.key for p in PANELS])
        self.assertEqual(
            [p.key for p in panels_for("overview", ("measured-laps",))],
            ["pace-trend"])
        with self.assertRaises(ValueError):
            panels_for("debrief")


class RemovedMockupRoutesTkSmoke(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("No display; Windows Tk check runs in CI")
        self.addCleanup(self.root.destroy)

    def test_visible_sidebar_has_only_approved_default_routes(self):
        shell = AppShell090(self.root)
        shell.pack(fill="both", expand=True)
        self.assertEqual(tuple(shell._nav_buttons), EXPECTED_DEFAULT)
        self.assertEqual(shell.current_section, "live_race")
        for removed in REMOVED:
            with self.subTest(removed=removed), self.assertRaises(ValueError):
                shell.select(removed)
        self.assertEqual(shell.current_section, "live_race")
        shell.select("overview")
        self.assertIsInstance(shell.content.winfo_children()[0], RaceDashboard090)
        for active in ("replay", "profiles", "live_race"):
            shell.select(active)
            self.assertEqual(shell.current_section, active)
            self.assertTrue(shell.content.winfo_children())


if __name__ == "__main__":
    unittest.main()
