"""Regressions from the owner's 13-lap practice; no private RAW in Git."""
import re
import time
import unittest
from dataclasses import replace
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from setup_corner_phases import locate
from engineer_conversation import normalize_radio_speech
from setup_recommendation_gate import REFERENCE_TRIAL_GRIDS,_valid_grid
from setup_telemetry import FIELDS
import test_setup_race_engineer_block_d_095 as fixtures
from test_setup_live_advisor_095 import stream, OWNER
from live_setup_advisor import LiveSetupWorker, LiveSetupCore
from production_live_090 import directed_practice


class AfterQA095(unittest.TestCase):
    def test_hungary_numbered_landmarks_and_finish_straight(self):
        ctx=dict(packet_format=2026,circuit_id=9,game_build=(25,1,27),
                 track_length_m=4378,sector_starts_m=(1689.48767,3246.123))
        for region,sector,corner in [((3100,3250),2,"11"),((3500,3700),3,"12")]:
            loc=locate(ctx,4378,region,sector=sector)
            self.assertEqual(loc.corner,corner)
            self.assertIn(corner,loc.text)
            self.assertNotIn("метров",loc.text)
            self.assertEqual(loc.region,region)
        for region,sector in [((0,250),1),((200,250),1),((4350,4400),3)]:
            loc=locate(ctx,4378,region,sector=sector)
            self.assertIsNone(loc.corner)
            self.assertIn("старт-финиш",loc.text)
            self.assertIn("поворотом 1",loc.text)
        self.assertIsNone(locate(ctx,4378,(1650,1750),sector=1).corner)

    def test_russian_speech_uses_units_and_no_raw_digits(self):
        pairs=[
            ("Лучший круг — 1 мин. 21.54 сек.","одна минута, двадцать одна секунда и пятьдесят четыре сотых"),
            ("Сектор 3, район поворота 12.","сектор третий, район поворота двенадцатого"),
            ("Потеря 0.38 секунды.","тридцать восемь сотых секунды"),
            ("Быстрее на 0.1 секунды.","на одну десятую секунды"),
            ("Быстрее на 1 секунду.","на одну секунду"),
            ("Расход 1.05 кг на круг.","один килограмм пятьдесят граммов"),
            ("Разница на 6 процентных пунктов.","шесть процентных пунктов"),
            ("на 23 градуса","двадцать три градуса"),
            ("было 60%, попробуй 55%.","шестьдесят процентов, попробуй пятьдесят пять процентов"),
            ("24.2 PSI","двадцать четыре целых две десятых фунта на квадратный дюйм"),
            ("−3.50 градуса","минус три целых пять десятых градуса"),
        ]
        for raw,expected in pairs:
            with self.subTest(raw=raw):
                spoken=normalize_radio_speech(raw)
                self.assertIn(expected,spoken.lower())
                self.assertIsNone(re.search(r"\d",spoken))
                self.assertEqual(spoken,normalize_radio_speech(spoken))

    def test_actual_voice_backend_receives_words_not_journal_digits(self):
        from unittest.mock import Mock,patch
        from threading import Event
        from engineer_conversation import RadioEntry
        from engineer_voice import LocalRadioVoice
        played=Event()
        fake=Mock()
        fake.request.side_effect=lambda op,**kw: played.set() if op=="play" else None
        with patch("engineer_voice.PiperClient",return_value=fake):
            local=LocalRadioVoice(piper_command=("test","model"))
            try:
                entry=RadioEntry(1,time.monotonic(),1,"s","p","ATTACK",
                    "Сектор 3, расход 1.05 кг.",(),2,False)
                self.assertTrue(local.submit(entry))
                self.assertTrue(played.wait(2))
                synth=[c.kwargs["text"] for c in fake.request.call_args_list if c.args[0]=="synth"]
                self.assertEqual(synth,["Сектор третий, расход один килограмм пятьдесят граммов."])
                self.assertEqual(entry.text,"Сектор 3, расход 1.05 кг.")
            finally:
                local.close()

    def test_reference_grids_cover_all_twenty(self):
        self.assertEqual(set(REFERENCE_TRIAL_GRIDS),set(FIELDS))
        for k,grid in REFERENCE_TRIAL_GRIDS.items():
            self.assertTrue(_valid_grid(grid,k),k)

    def test_reference_gate_rejects_stale_unverified_or_forbidden_edit(self):
        from test_setup_engineering_block_b_095 import collect
        from setup_recommendation_gate import prepare_reference,still_valid
        from test_setup_recommendation_gate_095 import live
        core=LiveSetupCore()
        def packet(raw,t):
            raw=bytearray(raw); raw[2:5]=bytes((25,1,27))
            core.ingest(bytes(raw),t,OWNER)
        collect(direct="front_suspension",packet_sink=packet)
        a=core.state().trial_options[0]
        c=a.candidate
        snap=live(c,setup=dict(zip(FIELDS,core.collector.laps[-1].conditions.setup_values)),
                  track=c.temperatures[0],air=c.temperatures[2])
        snap.session_uid=OWNER[1];snap.generation=OWNER[3]
        snap.data["weekend"].update(session_uid=OWNER[1],session_link=c.session_link,
                                     session_type=1)
        snap.data["setup_metadata"].update(session_uid=OWNER[1],
                    engine_braking_percent=c.auxiliary_setup[0],ballast=c.auxiliary_setup[1])
        kw=dict(profile_id=OWNER[0],received_at=100.,now=100.1,simulation=False,
                source_verified=lambda candidate:candidate is c)
        proposal=prepare_reference(c,snap,**kw)
        self.assertIsNotNone(proposal)
        self.assertFalse(proposal.confirmation.menu_available)
        self.assertEqual(proposal.confirmation.car_revision,"")
        self.assertTrue(still_valid(proposal,snap,**kw))
        self.assertIsNone(prepare_reference(c,snap,**dict(kw,simulation=True)))
        self.assertIsNone(prepare_reference(c,snap,**dict(kw,now=101.)))
        self.assertIsNone(prepare_reference(c,snap,**dict(kw,source_verified=lambda _:False)))
        for key,value in (("network_game",1),("parc_ferme_rules",255),("game_build",(26,1,27)),("formula",0)):
            old=snap.data["weekend"][key]
            snap.data["weekend"][key]=value
            self.assertIsNone(prepare_reference(c,snap,**kw),key)
            snap.data["weekend"][key]=old
        snap.data["speed"]=5
        self.assertIsNone(prepare_reference(c,snap,**kw))

    def test_garage_debrief_even_without_direction_and_stable_key(self):
        fixtures.RaceEngineerD.setUpClass()
        case=fixtures.RaceEngineerD()
        snap=case.snapshot()
        state=replace(case.reviewed,analysis_disposition="inspect",
                      selected_trial=None,ai_advice=None)
        t=state.updated_at
        debrief=directed_practice(state,snap,None,OWNER[0],t).ai_advice
        self.assertIn(":garage:debrief:",debrief.code)
        self.assertIn("Оставь настройки",debrief.text)
        self.assertEqual(debrief.key,directed_practice(state,snap,None,OWNER[0],t).ai_advice.key)
        snap.data["weekend"]["time_left_s"]=60
        late=directed_practice(state,snap,None,OWNER[0],t).ai_advice
        self.assertIn("не хватает времени",late.text)
        self.assertNotIn("проедь три зачётных",late.text)
        snap.data["driver_status"]=1
        self.assertIsNone(directed_practice(state,snap,None,OWNER[0],t).ai_advice)

    def test_worker_same_timeline_gap_preserves_completed_not_pending(self):
        worker=LiveSetupWorker()
        self.addCleanup(worker.close)
        raw=list(stream())
        for packet,t in raw:
            worker.offer(packet,t,OWNER,timeline_epoch=1)
        def wait(t,check):
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                state=worker.latest(t,OWNER)
                if state is not None and check(state):
                    return state
                time.sleep(.005)
            self.fail("worker did not produce expected state")
        old=wait(raw[-1][1],lambda s:s.completed>=4 and s.updated_at==raw[-1][1])
        worker.offer(b"",40.,None,timeline_epoch=1)
        self.assertIsNone(worker.latest(40.,OWNER))
        # Restore the same fresh session and clock after a forward gap.
        import struct
        packet=bytearray(raw[-1][0])
        struct.pack_into("<fII",packet,15,45.,1000,1000)
        worker.offer(bytes(packet),45.,OWNER,timeline_epoch=1)
        new=wait(45.,lambda s:s.updated_at==45.)
        self.assertEqual(new.completed,old.completed)
        self.assertEqual(new.practice_completed,old.practice_completed)
        self.assertFalse(new.trial_options)
        self.assertIsNone(new.advice)


if __name__=="__main__":
    unittest.main()
