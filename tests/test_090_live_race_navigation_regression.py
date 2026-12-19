"""P0 acceptance: LIVE RACE car AND Replay overview are distinct visible tabs.

Regression for the user screenshot (13 Dec 2026): replacing overview by LIVE
deleted the car because ReplayController invalidates/re-registers overview.
These tests inspect actual Tk widgets, not just renamed navigation strings.
"""
import pathlib
import sys
import tkinter as tk
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"app"))
from ui.app_shell_090 import AppShell090
from ui.dashboard_090 import RaceDashboard090
from ui.live_screens_090 import LiveScreens090, RaceControl090
from ui.assets_090 import asset_file
from importlib.util import find_spec
from live_protocol_090 import LiveSnapshot090
from ui.replay_overview_controller import ReplayOverviewController
from unittest.mock import Mock


class FakeService:
    def latest(self):
        return LiveSnapshot090("ОЖИДАНИЕ UDP",None,0,{}, {},0.,None,0)


class LiveRaceOverviewRegressionTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root=tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("GUI display unavailable")
        self.addCleanup(self.root.destroy)
        self.shell=AppShell090(self.root)
        self.shell.pack(fill="both",expand=True)
        self.live=LiveScreens090(self.shell,FakeService())
        self.addCleanup(self.live.close)

    def test_exact_navigation_and_bolid_first_not_overview_replacement(self):
        self.assertEqual(self.shell.sections[0],("live_race","LIVE RACE"))
        # G4 adds LIVE ANALYTICS directly after LIVE RACE while keeping
        # the distinct historical Replay overview screen intact.
        self.assertEqual(self.shell.sections[1],("live_analytics","LIVE ANALYTICS"))
        self.assertEqual(self.shell.sections[2],("overview","Обзор"))
        visible = [key for row in self.shell.sidebar.pack_slaves()
                   for key, widget in self.shell._nav_rows.items() if row == widget]
        self.assertEqual(visible[:3],["live_race","live_analytics","overview"])
        self.assertNotIn("compare",self.shell._nav_buttons)
        self.assertEqual(self.shell.current_section,"live_race")
        live=self.shell.content.winfo_children()
        self.assertEqual(len(live),1)
        self.assertIsInstance(live[0],RaceControl090)
        self.assertTrue(live[0].car_view.winfo_exists())
        self.assertTrue(asset_file("race_car_top").is_file())
        if find_spec("PIL") is not None:
            self.assertIsNotNone(live[0].car_view._car_asset)
        self.assertEqual(len(live[0].values),10)
        self.shell.select("overview")
        overview=self.shell.content.winfo_children()
        self.assertEqual(len(overview),1)
        self.assertIsInstance(overview[0],RaceDashboard090)
        self.assertFalse(hasattr(overview[0],"compare"))
        self.assertFalse(hasattr(overview[0],"telemetry"))
        self.shell.select("live_race")
        self.assertIsInstance(self.shell.content.winfo_children()[0],
                              RaceControl090)

    def test_replay_invalidation_never_removes_bolid_route(self):
        replay=ReplayOverviewController(self.shell,Mock(return_value=True))
        try:
            replay.invalidate()
            self.assertNotIn("overview",self.shell.renderers)
            self.shell.select("live_race")
            self.assertIsInstance(self.shell.content.winfo_children()[0],
                                  RaceControl090)
            self.shell.select("overview")
            self.assertIsInstance(self.shell.content.winfo_children()[0],
                                  RaceDashboard090)
            self.assertIn("live_race",self.shell.renderers)
        finally:
            replay.close()

    def test_live_and_overview_have_independent_renderer_ownership(self):
        live_factory=self.shell.renderers["live_race"]
        self.shell.register_screen(
            "overview",lambda parent:RaceDashboard090(parent))
        self.assertIs(self.shell.renderers["live_race"],live_factory)
        self.shell.unregister_screen("overview")
        self.assertIs(self.shell.renderers["live_race"],live_factory)
        self.shell.select("live_race")
        self.assertIsInstance(self.shell.content.winfo_children()[0],
                              RaceControl090)


if __name__=="__main__":
    unittest.main()
