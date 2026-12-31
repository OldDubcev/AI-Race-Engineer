"""SETUP LAB D1: explicit selection, source authorization and no fake conclusions."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from threading import Event
import sqlite3
import tempfile
import tkinter as tk
from types import SimpleNamespace
import unittest
import zlib

from setup_intelligence import analyze_recording, compare_stints, diagnosis_text, result_text, observation_text
from test_setup_ab_experiment_095 import trial
from test_setup_diagnostics_095 import scenario, series
from test_weekend_engineering import session, team, setup, UID
from profiles import ProfileStore
from ui.setup_lab_screen import archive_intelligence, SetupLabScreen
from setup_lab_model import SetupLabModel
from ui.replay_access_guard_090 import ReplayAccessGuard
from replay_stream_090 import ReplayTimelineError090


class SetupIntelligence095Tests(unittest.TestCase):
    def test_explicit_ab_and_result_language(self):
        a,b=trial(),trial(variant=True)
        report=analyze_recording(a+b,profile_id="p",recording_id="fp")
        self.assertEqual([s.setup_number for s in report.stints],[1,2])
        self.assertEqual(report.clean_laps,10)
        r=compare_stints(report,0,1,count=3,car_revision="R1",objective="pace",confirmed=True)
        self.assertEqual(r.paired_delta_ms,(-450,)*3)
        self.assertIn("− A",result_text(r))
        self.assertIn("не доказательство",result_text(r))
        self.assertIn("требуется минимум 5",result_text(r))
        self.assertEqual(compare_stints(report,0,1,count=3,car_revision="R1",
                     objective="pace").status,"insufficient")
        self.assertEqual(compare_stints(report,0,1,count=8,car_revision="R1",
                     objective="pace",confirmed=True).status,"insufficient")
        with self.assertRaises(ValueError):
            compare_stints(report,0,0,count=3,car_revision="R1",objective="pace",confirmed=True)

    def test_fixed_chronology_not_fastest(self):
        base=trial(n=8)
        base=tuple(replace(l,lap_time_ms=70000 if i>=5 else l.lap_time_ms) for i,l in enumerate(base))
        report=analyze_recording(base,profile_id="p",recording_id="fp")
        self.assertEqual(report.stints[0].laps,base)
        self.assertEqual(report.stints[0].laps[0].lap_time_ms,80000)
        mixed=tuple(replace(l,setup_id="other",exclusions=("setup_changed",)) if i==3 else l
                    for i,l in enumerate(base))
        report=analyze_recording(mixed,profile_id="p",recording_id="fp")
        self.assertEqual([len(s.laps) for s in report.stints],[3,4])
        self.assertEqual(report.clean_laps,7)

    def test_diagnosis_not_instruction(self):
        laps=series(scenario("exit_throttle_lift"),count=6)
        report=analyze_recording(laps,profile_id="p",recording_id="fp")
        self.assertEqual(len(report.stints),1)
        t=diagnosis_text(report.stints[0])
        self.assertIn("Гипотеза для теста",t)
        self.assertIn("Другие причины",t)
        self.assertIn("Изменение не предписано",t)
        self.assertIn("круги 2, 3, 4",t)
        race=tuple(replace(l,exclusions=("practice_context_unknown",)) for l in laps)
        r=analyze_recording(race,profile_id="p",recording_id="fp")
        self.assertEqual(r.stints,())
        self.assertEqual(r.clean_laps,0)
        with self.assertRaises(ValueError):
            analyze_recording(laps,profile_id="not-p",recording_id="fp")

    def test_six_excluded_laps_still_have_measured_observations(self):
        laps=series(scenario("exit_throttle_lift"),count=6)
        for stage_reason in ((),("practice_context_unknown",)):
            excluded=tuple(replace(l,exclusions=("traffic_or_unknown",)+stage_reason)
                           for l in laps)
            report=analyze_recording(excluded,profile_id="p",recording_id="fp")
            self.assertEqual((report.completed_laps,report.clean_laps,report.stints),(6,0,()))
            self.assertEqual(len(report.observations),6)
            self.assertTrue(all(o.exclusions for o in report.observations))
            self.assertTrue(all(o.symptoms for o in report.observations))
            self.assertTrue(all(s.sequences for o in report.observations for s in o.symptoms))
            summary=observation_text(report)
            self.assertIn("6 из 6",summary)
            self.assertIn("сброс газа",summary)
            self.assertIn("не доказательство",summary)
            self.assertNotIn("Гипотеза для теста",summary)
            with self.assertRaises(ValueError):
                compare_stints(report,0,1,count=3,car_revision="R1",objective="pace",confirmed=True)

    def test_actual_owned_archive_and_revocation(self):
        with tempfile.TemporaryDirectory() as td:
            store=ProfileStore(Path(td)/"Data")
            p=store.create("Pilot","Engineer")
            store.choose(p.profile_id)
            path=store.recording_dir(p.profile_id,create=True)/"practice.sqlite"
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
                db.execute("CREATE TABLE packets(t REAL,b BLOB)")
                raw=(session(),team(),setup(1,60),setup(2,55))
                db.executemany("INSERT INTO packets VALUES (?,?)",
                               [(i*.1,zlib.compress(p)) for i,p in enumerate(raw)])
                db.commit()
            store.register_recording(p.profile_id,path,UID.hex(),2026,23)
            row=store.session_rows(p.profile_id)[0]
            record=(row[0],row[1],path,row[3],row[4],row[5])
            guard=ReplayAccessGuard(store,is_recording_active=lambda _:False)
            cancel=Event()
            original=path.read_bytes()
            report,_=archive_intelligence(record,guard,cancel)
            self.assertEqual((report.completed_laps,report.stints),(0,()))
            self.assertEqual(path.read_bytes(),original)
            cancel.set()
            with self.assertRaises(ReplayTimelineError090):
                archive_intelligence(record,guard,cancel)
            cancel.clear()
            other=store.create("Other","Engineer")
            store.choose(other.profile_id)
            with self.assertRaises(ReplayTimelineError090):
                archive_intelligence(record,guard,cancel)


    def test_tk_history_controls_and_reset(self):
        try:
            root=tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(root.destroy)
        report=analyze_recording(trial()+trial(variant=True),profile_id="p",recording_id="fp")
        record=("fp","p",Path("practice.sqlite"),"uid",2026,0)
        current=[(record,report)]
        variant_report=analyze_recording(tuple(replace(l,recording_id="fp2",session_uid="0000000000000002")
            for l in trial(variant=True)),profile_id="p",recording_id="fp2")
        second=("fp2","p",Path("practice2.sqlite"),"0000000000000002",2026,0)
        host=SimpleNamespace(model=SetupLabModel(),closed=False,collect=lambda:None,
            records=lambda:(record,second),verified_loaded=lambda:(),
            verified_analysis=lambda *,variant=False: host.variant_analysis if variant else current[0],
            variant_analysis=None,invalidate_setup=lambda:None,pending_mode=None,
            future=None,message="",load=lambda r:None,analyze=lambda r:None)
        panel=SetupLabScreen(root,host)
        panel.pack()
        panel.show("history")
        self.assertEqual(tuple(panel.tabs),("current","history","weekend"))
        self.assertFalse(panel.archive_open)
        self.assertFalse(panel.archive_panel.winfo_manager())
        panel._toggle_archive()
        self.assertTrue(panel.archive_open)
        self.assertEqual(len(panel.stint_box.cget("values")),2)
        panel.ab_revision_var.set("R1")
        panel.ab_confirmed.set(True)
        panel._compare_ab()
        self.assertIn("Медиана B − A",panel.ab_result.cget("text"))
        panel.variant_box.current(1)
        panel._variant_changed()
        self.assertIsNone(panel.variant_report)
        host.variant_analysis=(second,variant_report)
        panel.render()
        self.assertIs(panel.variant_report,variant_report)
        panel.ab_confirmed.set(True)
        panel.ab_revision_var.set("R1")
        panel._compare_ab()
        self.assertIn("Подтвердите порядок",panel.ab_result.cget("text"))
        panel.cross_confirmed.set(True)
        panel._compare_ab()
        self.assertIn("Медиана B − A",panel.ab_result.cget("text"))
        host.variant_analysis=None
        panel.render()
        self.assertEqual(panel.ab_result.cget("text"),"")
        current[0]=None
        panel.render()
        self.assertEqual(panel.ab_result.cget("text"),"")
        self.assertFalse(panel.ab_confirmed.get())
        self.assertIsNone(panel.analysis_report)
        panel.destroy()


if __name__=="__main__":
    unittest.main()

