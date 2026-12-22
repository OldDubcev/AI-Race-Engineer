"""Setup Lab view model and production Tk mount, using synthetic packet fixtures."""
from pathlib import Path
import sys
import tempfile
import tkinter as tk
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from live_protocol_090 import LiveAccumulator090
from setup_lab_model import SetupLabModel, GROUPS, changes, format_value
from setup_telemetry import FIELDS
from test_weekend_engineering import session, team, setup, UID
from profiles import ProfileStore
from g1_integrated_host_090 import G1IntegratedHost090


class SetupLabModelTests(unittest.TestCase):
    def test_all_twenty_fields_and_units(self):
        self.assertEqual({k for _,rows in GROUPS for k,_,_ in rows},set(FIELDS))
        self.assertEqual(sum(len(rows) for _,rows in GROUPS),20)
        self.assertEqual(format_value("front_camber",-3.5),"-3.50°")
        self.assertEqual(format_value("front_left_pressure",23.5),"23.5 psi")

    def test_live_change_dedupe_disconnect_reset(self):
        a=LiveAccumulator090()
        m=SetupLabModel()
        token=object()
        def update(t):
            m.update(a.snapshot(t),profile_id="p",source=token,now=t)
        for p in (session(),team(),setup(1,60)):
            a.ingest(p,10)
        update(10.1)
        self.assertEqual(m.current()[0],"live")
        self.assertEqual(m.counter,1)
        a.ingest(setup(1.2,60),10.2)
        update(10.3)
        self.assertEqual(m.counter,1)
        a.ingest(setup(1.5,55),10.4)
        update(10.5)
        self.assertEqual(m.last_changes,(("on_throttle_diff",60,55),))
        self.assertEqual(m.counter,2)
        update(13.1)
        self.assertEqual(m.current()[0],"historical")
        self.assertIsNone(m.view)
        a.ingest(session(stage=5,link=22),14)
        update(14.1)
        self.assertEqual(m.current(),("unknown",{}))
        self.assertEqual(m.counter,0)
        m.reset()
        self.assertEqual(m.versions,[])

    def test_diff_not_performance(self):
        self.assertEqual(changes({"front_wing":32},{"front_wing":30}),(("front_wing",32,30),))
        self.assertEqual(changes({},{"front_wing":30}),())


class SetupLabTkTests(unittest.TestCase):
    def test_real_host_navigation_tabs_profile_clear(self):
        try:
            root=tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as td:
            store=ProfileStore(Path(td)/"Data")
            pilot=store.create("Test pilot","Test engineer")
            store.choose(pilot.profile_id)
            host=G1IntegratedHost090(root,store=store,identity=pilot)
            try:
                self.assertEqual(tuple(k for k,_ in host.shell.sections)[:3],
                                 ("live_race","live_analytics","setup_lab"))
                host.shell.select("setup_lab")
                panel=host.setup_lab.panel
                root.update_idletasks()
                self.assertEqual(len(panel.values),20)
                self.assertTrue(all(w.cget("text")=="—" for w in panel.values.values()))
                a=LiveAccumulator090()
                for p in (session(),team(),setup(1,60)):
                    a.ingest(p,10)
                host.setup_lab.sync(a.snapshot(10.1),profile_id=pilot.profile_id,source="qa",simulation=True)
                panel.render()
                self.assertEqual(panel.values["on_throttle_diff"].cget("text"),"60%")
                self.assertIn("СИМУЛЯЦИЯ",panel.subtitle.cget("text"))
                panel.show("history")
                self.assertEqual(len(panel.options),1)
                panel.show("weekend")
                self.assertIn("Практика 1",panel.weekend_text.cget("text"))
                panel.show("current")
                panel._layout_groups(900)
                self.assertEqual(panel._columns,2)
                panel._layout_groups(600)
                self.assertEqual(panel._columns,1)
                host.setup_lab.before_profile_change()
                self.assertEqual(host.shell.current_section,"live_race")
                self.assertEqual(host.setup_lab.model.versions,[])
                self.assertIsNone(panel.timer)
            finally:
                host.close()
