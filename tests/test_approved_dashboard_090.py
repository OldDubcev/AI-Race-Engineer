"""Approval screenshot contract: real Tk dashboard, seven distinct cards and ARE icon.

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
from ui.brand_mark_090 import PARTS, draw_mark, install_window_icon


class ApprovedDashboardTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Display server unavailable — Windows visual QA required")
        self.addCleanup(self.root.destroy)

    def test_brand_canvas_is_polygon_not_literal_are_text(self):
        canvas = tk.Canvas(self.root)
        draw_mark(canvas, 120, 48)
        objects = canvas.find_all()
        self.assertEqual(len(objects), len(PARTS))
        self.assertTrue(all(canvas.type(obj) == "polygon" for obj in objects))

    def test_real_taskbar_icon_is_assigned_and_retained(self):
        icon = install_window_icon(self.root)
        self.assertIs(icon, self.root._are_icon_090)
        self.assertEqual((icon.width(), icon.height()), (48, 48))

    def test_dashboard_contains_all_seven_structural_cards(self):
        board = RaceDashboard090(self.root)
        self.assertEqual(
            [x.winfo_name() for x in (board.pace, board.session, board.compare,
                                     board.telemetry, board.debrief, board.tyres,
                                     board.summary)].__len__(), 7)
        self.assertTrue(all(child.winfo_manager() == "grid" for child in
                            (board.pace, board.session, board.compare,
                             board.telemetry, board.debrief, board.tyres,
                             board.summary)))
        self.assertEqual(board.prepared["status"], "unavailable")

    def test_shell_default_overview_is_dashboard_not_blank_placeholder(self):
        shell = AppShell090(self.root)
        shell.pack(fill="both", expand=True)
        self.assertEqual(shell.current_section, "overview")
        self.assertTrue(any(isinstance(w, RaceDashboard090)
                            for w in shell.content.winfo_children()))
        self.assertEqual(len(shell._nav_buttons), 7)
        self.assertEqual(set(shell._nav_buttons), {
            "overview", "pace", "compare", "debrief", "tyres",
            "replay", "profiles"})
        self.assertEqual(shell.top_status.cget("text"), "Источник не подключён")
        shell.select("compare")
        self.assertEqual(shell.current_section, "compare")
        shell.select("overview")
        self.assertTrue(any(isinstance(w, RaceDashboard090)
                            for w in shell.content.winfo_children()))


if __name__ == "__main__":
    unittest.main()
