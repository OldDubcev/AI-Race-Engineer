"""Setup Lab view model and production Tk mount, using synthetic packet fixtures."""
from pathlib import Path
from contextlib import closing
import sqlite3
from threading import Event
from types import SimpleNamespace
import zlib
import sys
import tempfile
import tkinter as tk
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from live_protocol_090 import LiveAccumulator090, EXPECTED
from setup_lab_model import (SetupLabModel, comparison_options, GROUPS, changes,
                             format_value, format_session_time, stage_labels)
from setup_telemetry import FIELDS, configuration_id, decode_setup
from test_weekend_engineering import session, team, setup, UID, setup_observation, confirmed_change
from profiles import ProfileStore
from g1_integrated_host_090 import G1IntegratedHost090
from ui.setup_lab_screen import archive_history
from ui.replay_access_guard_090 import ReplayAccessGuard
from replay_stream_090 import ReplayTimelineError090



def garage_edit(acc, clock, diff, now, *, stage=1, link=13):
    """Stage an edit in the garage, then observe it on the flying lap."""
    for offset,driver,pit,speed in ((-1.,0,1,0),(-.505,0,1,0),
                                    (-.495,1,0,150),(0.,1,0,150)):
        at=now+offset
        game=clock+offset
        acc.ingest(session(stage=stage,link=link,clock=game),at)
        for packet in setup_observation(game,diff,driver=driver,pit=pit,speed=speed):
            acc.ingest(packet,at)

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
        garage_edit(a,1.5,55,11.0)
        update(11.1)
        self.assertEqual(m.last_changes,(("on_throttle_diff",60,55),))
        self.assertEqual(m.counter,2)
        update(14.1)
        self.assertEqual(m.current()[0],"historical")
        self.assertIsNone(m.view)
        a.ingest(session(stage=5,link=22),15)
        update(15.1)
        self.assertEqual(m.current(),("unknown",{}))
        self.assertEqual(m.counter,0)
        m.reset()
        self.assertEqual(m.versions,[])

    def test_configuration_identity_return_to_original_and_time(self):
        a=LiveAccumulator090()
        m=SetupLabModel()
        for p in (session(),team(),setup(1,60)):
            a.ingest(p,10)
        m.update(a.snapshot(10.1),profile_id="p",source="qa",now=10.1)
        for t,diff in ((11.,55),(12.,60)):
            garage_edit(a,t,diff,t)
            m.update(a.snapshot(t+.01),profile_id="p",source="qa",now=t+.01)
        self.assertEqual(len(m.versions),3)
        self.assertEqual(m.counter,3)
        self.assertEqual([v.number for v in m.versions],[1,2,1])
        first,second,third=m.versions
        self.assertEqual(first.configuration_id,third.configuration_id)
        self.assertNotEqual(first.configuration_id,second.configuration_id)
        self.assertNotEqual(first.game_seconds,third.game_seconds)
        self.assertEqual(configuration_id(first.as_dict()),configuration_id(dict(reversed(list(first.as_dict().items())))))

    def test_garage_transient_does_not_create_setup_version_before_flying(self):
        a=LiveAccumulator090()
        m=SetupLabModel()
        def observe(t,diff,driver,pit,speed):
            a.ingest(session(clock=t),t)
            for p in setup_observation(t,diff,driver=driver,pit=pit,speed=speed):
                a.ingest(p,t)
            m.update(a.snapshot(t),profile_id="p",source="qa",now=t)
        observe(0.,60,0,1,0)
        observe(7.5,90,0,1,0)
        observe(8.,90,0,1,0)
        self.assertEqual(m.current()[0],"pending")
        self.assertEqual([v.number for v in m.versions],[1])
        observe(22.4,90,3,1,80)
        observe(36.5,90,3,0,150)
        observe(37.,60,3,0,152)
        observe(114.,60,1,0,250)
        observe(596.,60,0,1,0)
        self.assertEqual(m.current()[0],"live")
        self.assertEqual([v.number for v in m.versions],[1])
        # A deliberate subsequent edit is not lost, but remains provisional
        # until repeated on the flying lap.
        observe(600.,55,0,1,0)
        observe(600.5,55,0,1,0)
        observe(601.,55,3,1,80)
        observe(610.,55,1,0,190)
        self.assertEqual([v.number for v in m.versions],[1])
        observe(610.5,55,1,0,195)
        self.assertEqual([v.number for v in m.versions],[1,2])
        self.assertEqual(m.versions[-1].game_seconds,610.5)

    def test_new_session_numbering_and_archive_comparison(self):
        a=LiveAccumulator090()
        m=SetupLabModel()
        def update(t,simulation=False):
            m.update(a.snapshot(t),profile_id="p",source="qa",now=t,simulation=simulation)
        # FP1 A -> B. FP2 starts with A; its first change to C must be #2,
        # not #3, even if FP1 is loaded for comparison.
        for p in (session(),team(),setup(1,60)):
            a.ingest(p,10)
        update(10.1)
        garage_edit(a,2,55,11.)
        update(11.1)
        self.assertEqual([v.number for v in m.versions],[1,2])
        archive=SimpleNamespace(versions=tuple(
            SimpleNamespace(setup=decode_setup(setup(1,diff)),weekend_key=None,break_before=False)
            for diff in (60,55,60)))
        for p in (session(stage=2,link=22),team(),setup(173,60)):
            a.ingest(p,12)
        update(12.1)
        self.assertEqual([v.number for v in m.versions],[1])
        self.assertEqual(m.versions[0].stage,"Практика 2")
        garage_edit(a,444,65,13.,stage=2,link=22)
        update(13.1)
        self.assertEqual([v.number for v in m.versions],[1,2])
        self.assertEqual(m.counter,2)
        options=comparison_options(m.versions,(archive,))
        self.assertEqual([o[0] for o in options],
                         ["Архив · SETUP №1","SETUP №1 · Текущий заезд","SETUP №2 · Текущий заезд"])
        self.assertEqual([o[1]["on_throttle_diff"] for o in options],[55,60,65])
        garage_edit(a,449,60,14.,stage=2,link=22)
        update(14.1)
        self.assertEqual([v.number for v in m.versions],[1,2,1])
        self.assertEqual(comparison_options(m.versions,(archive,)),options)
        # Simulation starts a new timeline and does not merge with a real archive.
        update(14.2,simulation=True)
        self.assertEqual([v.number for v in m.versions],[1])
        options=comparison_options(m.versions,(archive,),simulation=True)
        self.assertEqual([o[0] for o in options],
                         ["Архив · SETUP №1","Архив · SETUP №2","SETUP №1 · СИМУЛЯЦИЯ"])
        self.assertEqual([o[1]["on_throttle_diff"] for o in options],[60,55,60])
        m.reset()
        self.assertEqual(m.versions,[])

    def test_session_time(self):
        for value,expected in ((0,'00:00'),(59.99,'00:59'),(60,'01:00'),
                               (1331.6,'22:11'),(1451.2,'24:11'),(1492.6,'24:52'),
                               (3600,'60:00'),(None,'—'),(-1,'—'),(float('nan'),'—')):
            with self.subTest(value=value):
                self.assertEqual(format_session_time(value),expected)

    def test_schedule_labels(self):
        self.assertEqual(stage_labels((1,13,16,8,15)),("FP1","SQ","SPRINT","Q","RACE"))
        self.assertEqual(stage_labels((1,2,3,5,6,7,15)),("FP1","FP2","FP3","Q1","Q2","Q3","RACE"))
        self.assertEqual(stage_labels((1,16,15)),("FP1","R2","RACE"))
        self.assertEqual(stage_labels((1,13,15,8,15)),("FP1","SQ","RACE","Q","RACE"))

    def test_diff_not_performance(self):
        self.assertEqual(changes({"front_wing":32},{"front_wing":30}),(("front_wing",32,30),))
        self.assertEqual(changes({},{"front_wing":30}),())


class SetupLabArchiveTests(unittest.TestCase):
    def test_real_owned_archive_worker_and_revocation(self):
        with tempfile.TemporaryDirectory() as td:
            store=ProfileStore(Path(td)/"Data")
            p=store.create("Pilot","Engineer")
            store.choose(p.profile_id)
            path=store.recording_dir(p.profile_id,create=True)/"practice.sqlite"
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
                db.execute("CREATE TABLE packets(t REAL,b BLOB)")
                packets=(session(),team(),setup(1,60),*confirmed_change(3,55))
                db.executemany("INSERT INTO packets VALUES (?,?)",
                    [(i*.2,zlib.compress(raw)) for i,raw in enumerate(packets)])
                db.commit()
            store.register_recording(p.profile_id,path,UID.hex(),2026,23)
            before=path.read_bytes()
            row=store.session_rows(p.profile_id)[0]
            record=(row[0],row[1],path,row[3],row[4],row[5])
            guard=ReplayAccessGuard(store,is_recording_active=lambda _:False)
            cancel=Event()
            result,stamp=archive_history(record,guard,cancel)
            self.assertEqual([v.setup.as_dict()["on_throttle_diff"] for v in result.versions],[60,55])
            self.assertTrue(stamp)
            self.assertEqual(path.read_bytes(),before)
            cancel.set()
            with self.assertRaises(ReplayTimelineError090):
                archive_history(record,guard,cancel)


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
                self.assertTrue(panel.current_title.cget("text").startswith("SETUP №1 ·"))
                self.assertIn("СИМУЛЯЦИЯ",panel.subtitle.cget("text"))
                garage_edit(a,62,55,11.)
                host.setup_lab.sync(a.snapshot(11.1),profile_id=pilot.profile_id,source="qa",simulation=True)
                panel.show("history")
                self.assertEqual(len(panel.options),2)
                self.assertEqual(len(panel.diff_rows.winfo_children()),1)
                self.assertIn("1 / 20",panel.compare.cget("text"))
                self.assertIn("Одна текущая сессия",panel.compare.cget("text"))
                garage_edit(a,123,60,12.)
                host.setup_lab.sync(a.snapshot(12.1),profile_id=pilot.profile_id,source="qa",simulation=True)
                panel.render()
                self.assertEqual(len(panel.options),2)
                self.assertEqual(len(host.setup_lab.model.versions),3)
                self.assertEqual([o[0] for o in panel.options],
                                 ["SETUP №1 · СИМУЛЯЦИЯ","SETUP №2 · СИМУЛЯЦИЯ"])
                self.assertEqual([o[0].split(" · ")[0] for o in panel.options],
                                 ["SETUP №1","SETUP №2"])
                self.assertEqual([card.winfo_children()[0].cget("text") for card in panel.live_history.winfo_children()],
                                 ["SETUP №1  ·  Практика 1  ·  02:03",
                                  "SETUP №2  ·  Практика 1  ·  01:02",
                                  "SETUP №1  ·  Практика 1  ·  00:01"])
                panel.show("weekend")
                self.assertIn("Практика 1",panel.weekend_text.cget("text"))
                panel.show("current")
                self.assertTrue(panel.current_title.cget("text").startswith("SETUP №1 ·"))
                host.setup_lab.offline()
                panel.render()
                self.assertTrue(panel.current_title.cget("text").startswith("SETUP №1 ·"))
                self.assertIn("не LIVE",panel.current_title.cget("text"))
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
