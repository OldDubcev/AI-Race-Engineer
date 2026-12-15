"""Visual pass 2: real Tk widget and measured-Replay compatibility tests.

These tests do not create user data, require GitHub Actions, or write records.
Actual Windows screenshot approval and EXE icon verification remain manual.
"""
from pathlib import Path
from types import SimpleNamespace
import sys
import tkinter as tk
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from ui.app_shell_090 import AppShell090
from ui.dashboard_090 import RaceDashboard090
from ui.assets_090 import asset_file, image
from ui.overview_model import build_overview
from ui.overview_screen_090 import register_replay_overview


def frame(time, lap, last=0):
    return (time, {"data": {"lap": lap, "lastlap": last}})


class VisualPassTwoTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("No display server; GUI test requires Windows/Xvfb")
        self.addCleanup(self.root.destroy)

    def test_sidebar_uses_png_icon_for_each_retained_screen(self):
        shell = AppShell090(self.root)
        self.assertEqual(tuple(shell._nav_icons), ("live_race", "overview", "replay", "profiles"))
        self.assertEqual(set(shell._nav_icons), set(shell._nav_buttons))
        self.assertTrue(all(icon.image_ref is not None
                            and icon.image_ref.width() == 24
                            and icon.image_ref.height() == 24
                            for icon in shell._nav_icons.values()))
        shell.select("replay")
        self.assertEqual(shell.current_section, "replay")
        self.assertEqual(shell._nav_icons["replay"].cget("bg"),
                         shell._nav_rows["replay"].cget("bg"))

    def test_status_pill_does_not_claim_fake_live_session(self):
        shell = AppShell090(self.root)
        self.assertEqual(shell.top_status.cget("text"), "Источник не подключён")
        shell.set_source_status("REPLAY · загрузка проверенной записи…")
        self.assertEqual(shell.top_status.cget("text"),
                         "REPLAY · загрузка проверенной записи…")
        self.assertEqual(shell.footer.cget("text"),
                         "REPLAY · загрузка проверенной записи…")

    def test_empty_overview_has_five_cards_and_no_fabricated_numbers(self):
        screen = RaceDashboard090(self.root)
        self.assertEqual(len((screen.pace, screen.session,
                              screen.debrief, screen.tyres,
                              screen.summary)), 5)
        self.assertFalse(hasattr(screen, "compare"))
        self.assertFalse(hasattr(screen, "telemetry"))
        screen._draw_pace(SimpleNamespace(widget=screen.chart, width=740, height=180))
        chart_strings = [screen.chart.itemcget(item, "text")
                         for item in screen.chart.find_all()
                         if screen.chart.type(item) == "text"]
        self.assertTrue(any("Нет подтверждённых кругов" in s for s in chart_strings))
        self.assertEqual(screen.prepared["status"], "unavailable")

    def test_verified_replay_renders_lap_line_without_fake_second_series(self):
        model = build_overview(
            [frame(0, 1), frame(1, 2, 92500),
             frame(2, 3, 91000), frame(3, 4, 92000)],
            selected_laps=(1, 2))
        screen = RaceDashboard090(self.root, model=model)
        self.assertEqual(screen.prepared["status"], "ready")
        self.assertEqual(screen.prepared["count"], 3)
        screen._draw_pace(SimpleNamespace(widget=screen.chart, width=760, height=180))
        colors = [screen.chart.itemcget(item, "fill")
                  for item in screen.chart.find_all()
                  if screen.chart.type(item) == "line"]
        from ui.design_system import PALETTE
        self.assertEqual(colors.count(PALETTE["accent"]), 1)

    def test_replay_screen_factory_preserves_full_dashboard(self):
        class FakeShell:
            def __init__(self):
                self.sections = []
            def register_screen(self, key, factory):
                self.sections.append((key, factory))
        shell = FakeShell()
        model = build_overview([frame(0, 1), frame(1, 2, 91000)])
        register_replay_overview(shell, model)
        self.assertEqual(shell.sections[0][0], "overview")
        widget = shell.sections[0][1](self.root)
        self.assertIsInstance(widget, RaceDashboard090)
        self.assertEqual(widget.prepared["count"], 1)

    def test_demo_preview_is_clearly_isolated_from_real_replay(self):
        ci = Path(__file__).resolve().parents[1] / "ci"
        sys.path.insert(0, str(ci))
        from preview_dashboard_090 import synthetic_preview_model
        demo = synthetic_preview_model()
        self.assertEqual(demo["lap_count"], 56)
        self.assertEqual(demo["availability"], "ready")
        self.assertIsNotNone(demo["comparison"])
        demo_board = RaceDashboard090(self.root, model=demo, demo=True)
        self.assertTrue(demo_board.preview_demo)
        regular_board = RaceDashboard090(self.root)
        self.assertFalse(regular_board.preview_demo)
        self.assertEqual(regular_board.prepared["status"], "unavailable")

    def test_every_nav_icon_is_a_versioned_png_asset(self):
        for key in ("overview", "pace", "debrief",
                    "tyres", "replay", "profiles"):
            with self.subTest(key=key):
                path = asset_file(key)
                self.assertEqual(path.suffix, ".png")
                self.assertTrue(path.is_file())
                photo = image(self.root, key, subsample=2)
                self.assertEqual((photo.width(), photo.height()), (24, 24))


if __name__ == "__main__":
    unittest.main()
