"""Regression gates for independent LIVE presenters and modular Tk screens.

No real UDP sockets, personal saved games or profile writes.
"""
from pathlib import Path
import sys
import tkinter as tk
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "app"))
from live_protocol_090 import LiveSnapshot090
from live_presenters_090 import project_live
from ui.app_shell_090 import AppShell090
from ui.live_screens_090 import LiveScreens090, RaceControl090, Peloton090


def snapshot(*,status="LIVE",uid="abcdef0123456789",player=2, own=None,field=None):
    return LiveSnapshot090(
        status=status,session_uid=uid,player_car_index=player,
        data=own or {},field=field or {},packet_rate=42.0,
        age_seconds=0.1,generation=1)


class LivePresenterTests(unittest.TestCase):
    def test_verified_car_fields_and_natural_unknown_state(self):
        state=project_live(snapshot(own={"speed":289,"gear":7,"rpm":12000,
            "fuel":24.6,"ers":57.1,"lap":9,"lastlap":94500}))
        self.assertEqual(state["source"],"live-f1-25")
        self.assertEqual(state["car"]["speed"],289)
        self.assertEqual(state["car"]["lastlap"],94500)
        self.assertNotIn("wear",state["car"])

    def test_only_verified_peloton_positions_and_sorted_rows(self):
        state=project_live(snapshot(field={"laps":{
            2:{"pos":3,"lap":14,"lastlap":90000,"gap":1500,"leader":5000},
            1:{"pos":1,"lap":14,"lastlap":89000,"gap":0,"leader":0}},
            "names":{1:"DRIVER A",2:"DRIVER B"},
            "tyres":{2:(16,4)}}))
        self.assertEqual([x["pos"] for x in state["peloton"]],[1,3])
        self.assertEqual(state["peloton"][1]["gap"],"+1.500")
        self.assertEqual(state["peloton"][1]["tyre"],"Soft")
        self.assertTrue(state["peloton"][1]["player"])

    def test_stale_status_never_renders_cached_car_or_peloton(self):
        state=project_live(snapshot(status="СИГНАЛ ПОТЕРЯН",
                                    own={"speed":300},
                                    field={"laps":{1:{"pos":1,"lap":1}}}))
        self.assertEqual(state["source"],"unavailable")
        self.assertEqual(state["car"],{})
        self.assertEqual(state["peloton"],())

    def test_invalid_floats_boolean_and_unknown_compound_rejected(self):
        state=project_live(snapshot(own={"speed":True,"fuel":float("nan"),
            "wear":[101,12,12,12],"compound":42,"ers":-1,"gear":99}))
        self.assertEqual(state["car"],{})

    def test_malformed_peloton_rows_fail_closed(self):
        state=project_live(snapshot(field={"laps":{
            2:{"pos":0,"lap":1},3:{"pos":3,"lap":True},
            4:{"pos":4,"lap":15},"x":{"pos":2,"lap":10}}}))
        self.assertEqual(len(state["peloton"]),1)
        self.assertEqual(state["peloton"][0]["name"],"Болид 4")

    def test_presenter_does_not_import_data_or_tk(self):
        source=(Path(__file__).resolve().parents[1]/"app"/
                "live_presenters_090.py").read_text(encoding="utf-8")
        for forbidden in ("import tkinter", "sqlite3", "socket.socket(",
                          "ProfileStore(", "open("):
            self.assertNotIn(forbidden,source)


class LiveScreenTkTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root=tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(self.root.destroy)

    def test_feature_modules_mount_in_shell_without_core_edits(self):
        class Service:
            def latest(self):
                return snapshot(own={"speed":302},field={"laps":{
                    2:{"pos":1,"lap":5,"lastlap":92000}}})
        shell=AppShell090(self.root)
        host=LiveScreens090(shell,Service())
        shell.select("race_control")
        host._tick()
        race=next(w for w in shell.content.winfo_children()
                  if isinstance(w,RaceControl090))
        self.assertIn("302",race.values["speed"][0].cget("text"))
        host.close()

    def test_peloton_rows_clear_on_signal_loss(self):
        class Service:
            state=snapshot(field={"laps":{2:{"pos":2,"lap":5,"lastlap":91200}}})
            def latest(self):
                return self.state
        service=Service()
        shell=AppShell090(self.root)
        host=LiveScreens090(shell,service)
        shell.select("peloton")
        host._tick()
        pane=next(w for w in shell.content.winfo_children()
                  if isinstance(w,Peloton090))
        self.assertEqual(len(pane.tree.get_children()),1)
        service.state=snapshot(status="СИГНАЛ ПОТЕРЯН",
                               field={"laps":{2:{"pos":2,"lap":5}}})
        host._tick()
        self.assertEqual(len(pane.tree.get_children()),0)
        host.close()
