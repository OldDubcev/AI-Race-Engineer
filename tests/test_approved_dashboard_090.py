"""Approval screenshot contract: two separate LIVE RACE/Overview routes and five real cards.

On Linux without DISPLAY, visual tests skip explicitly; on Windows they run
against actual Tk widgets. Never open production race data or create profiles.
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import tkinter as tk

from ui.app_shell_090 import AppShell090
from ui.dashboard_090 import RaceDashboard090
from ui.assets_090 import asset_file, image, install_window_icon


class ApprovedDashboardTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Display server unavailable — Windows visual QA required")
        self.addCleanup(self.root.destroy)

    def test_real_brand_logo_is_external_png(self):
        path = asset_file("logo")
        self.assertEqual(path.suffix, ".png")
        brand = image(self.root, "logo", subsample=2)
        self.assertEqual((brand.width(), brand.height()), (122, 40))

    def test_real_taskbar_icon_is_assigned_and_retained(self):
        icon = install_window_icon(self.root)
        self.assertIs(icon, self.root._are_icon_090)
        self.assertEqual((icon.width(), icon.height()), (64, 64))

    def test_overview_has_five_structural_cards_and_no_lap_comparison(self):
        board = RaceDashboard090(self.root)
        cards=(board.pace,board.session,board.debrief,board.tyres,board.summary)
        self.assertEqual(len(cards),5)
        self.assertTrue(all(child.winfo_manager()=="grid" for child in cards))
        self.assertFalse(hasattr(board,"compare"))
        self.assertFalse(hasattr(board,"telemetry"))
        self.assertFalse(hasattr(board,"lap_selectors"))
        self.assertEqual(board.prepared["status"], "unavailable")

    def test_shell_default_overview_is_dashboard_not_blank_placeholder(self):
        shell = AppShell090(self.root)
        shell.pack(fill="both", expand=True)
        self.assertEqual(shell.current_section, "live_race")
        self.assertEqual(len(shell._nav_buttons), 4)
        self.assertEqual(set(shell._nav_buttons), {
            "live_race", "overview", "replay", "profiles"})
        self.assertEqual(shell.top_status.cget("text"), "Источник не подключён")
        self.assertEqual(shell.sections[:2],
                         (("live_race","LIVE RACE"),("overview","Обзор")))
        self.assertTrue({"pace", "debrief", "tyres", "compare"}.isdisjoint(shell._nav_buttons))
        shell.select("overview")
        self.assertTrue(any(isinstance(w, RaceDashboard090)
                            for w in shell.content.winfo_children()))


if __name__ == "__main__":
    unittest.main()
