"""LIVE-first presentation and proactive dispatch without opening SETUP LAB."""
from collections import deque
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from threading import Event
import sys
import time
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from engineer_conversation import EngineerConversation
from engineer_voice import LocalRadioVoice
from live_race_context import LiveRaceContext
from live_setup_advisor import LiveSetupCore
from setup_lab_model import practice_display
from test_setup_live_advisor_095 import stream, OWNER
from test_setup_live_effect_095 import raw_variant
from ui.live_engineer_screen import LiveEngineerScreen
from ui.live_screens_090 import LiveScreens090
from verified_facts import VerifiedFact


def baseline():
    core=LiveSetupCore()
    for packet,t in stream():
        core.ingest(packet,t,OWNER)
    return core


def facts_at(now):
    vals=dict(session_type_id=1,flashback_count=0,safety_car=0,
              speed=180,driver_status=1,pit_status=0,steer=.03,brake=0,throttle=.5,lap=5)
    return tuple(VerifiedFact(k,float(v),"code","LIVE",f"{OWNER[1]}:0:1","p",now,0.,
                    "native-event-counter" if k=="flashback_count" else "packet") for k,v in vals.items())


class LiveFirstPresentationTests(unittest.TestCase):
    def test_live_display_adaptation_and_fallback(self):
        state=baseline().state()
        title,progress,advice=practice_display(state)
        self.assertIn("Гоночный темп",title)
        self.assertIn(str(state.completed),progress)
        self.assertIn("Фокус изменён",progress)
        self.assertNotIn("чист",progress.lower())
        self.assertIn(state.advice.text,advice)
        assisted=replace(state,advice=replace(state.advice,evidence=("local_ai_selection",)))
        self.assertIn("локальный ИИ",practice_display(assisted)[2])
        self.assertIn("Собираем данные",practice_display(replace(state,advice=None))[2])
        self.assertNotIn(state.advice.text," ".join(practice_display(None)))
        self.assertNotIn(state.advice.text," ".join(practice_display(state,context_stage=15)))
        self.assertNotIn(state.advice.text," ".join(practice_display(state,simulation=True)))

    def test_automatic_variant_status_shows_progress_and_real_outcome(self):
        core=baseline()
        for packet,t in raw_variant():
            core.ingest(packet,t,OWNER)
            if packet[6]==5 and t==31.:
                self.assertIn("0 / 3",practice_display(core.state())[2])
        self.assertIn("Темп: -0.500",practice_display(core.state())[2])
        core.reset(OWNER[:3]+(2,),invalidate=True)
        self.assertNotIn("-0.500"," ".join(practice_display(core.state())))

    def test_tick_dispatches_without_mounted_views_and_revokes_old_radio(self):
        state=baseline().state()
        now=state.updated_at
        facts=facts_at(now)
        service=Mock()
        service.latest_setup_status.return_value=state
        service.latest_facts.return_value=facts
        host=LiveScreens090.__new__(LiveScreens090)
        host._closed=False
        host._timer=None
        host._radio=EngineerConversation()
        host._radio.update(facts,now=now-10)
        host._voice=Mock()
        host._voice_owner=None
        host._race_context=LiveRaceContext()
        host._setup_announced=deque(maxlen=128)
        host._engineer_views=[]
        host._widgets=[]
        host.service=service
        host.shell=Mock()
        host.simulation=False
        host.interval_ms=250
        with patch("ui.live_screens_090.project_live",return_value={"source":"live-f1-25"}), \
             patch("ui.live_screens_090.time.monotonic",return_value=now):
            host._tick()
            host._tick()
        setup=[call for call in host._voice.submit.call_args_list
               if call.args[0].code=="SETUP_CHECK"]
        self.assertEqual(len(setup),1)
        self.assertEqual(setup[0].args[0].text,state.advice.text)
        validator=setup[0].kwargs["validator"]
        self.assertTrue(validator())
        service.latest_setup_status.return_value=None
        self.assertFalse(validator())

    def test_near_traffic_report_reaches_playback_after_braking_without_duplicate(self):
        state=replace(baseline().state(),traffic="near")
        now=state.updated_at
        facts=facts_at(now)
        service=Mock()
        service.latest_setup_status.return_value=state
        host=LiveScreens090.__new__(LiveScreens090)
        host._closed=False
        host._radio=EngineerConversation()
        host._radio.update(facts,now=now-10)
        host._radio.update(facts,now=now)
        host._setup_announced=deque(maxlen=128)
        host._setup_pending=None
        host.service=service
        host.simulation=False
        # Check the actual two-phase Piper contract, not just submit().
        synth,release,synth_done,played=Event(),Event(),Event(),Event()
        operations=[]
        class Piper:
            def start(self,cancel): pass
            def stop(self): release.set()
            def request(self,op,**kwargs):
                operations.append(op)
                if op=="synth":
                    synth.set()
                    release.wait(2)
                    synth_done.set()
                elif op=="play":
                    played.set()
        voice=LocalRadioVoice(piper_command=("test-sidecar",),clock=lambda:now)
        voice._piper=Piper()
        host._voice=voice
        self.addCleanup(voice.close)
        self.addCleanup(release.set)
        voice.refresh(facts)
        host._maybe_setup_check(now,facts)
        self.assertTrue(synth.wait(1))
        braking=tuple(replace(f,value=.6) if f.channel=="brake" else f for f in facts)
        voice.refresh(braking)
        release.set()
        self.assertTrue(synth_done.wait(1))
        self.assertFalse(played.wait(.1))
        voice.refresh(facts)
        self.assertTrue(played.wait(1))
        host._maybe_setup_check(now,facts)
        host._maybe_setup_check(now,facts)
        self.assertEqual(operations,["synth","play"])
        self.assertEqual(sum(e.code=="SETUP_CHECK" for e in host._radio.entries),1)
        self.assertEqual(service.capture_radio.call_count,1)

    def test_tk_radio_focus_clears_without_erasing_transcript(self):
        try:
            root=tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(root.destroy)
        clicked=[]
        view=LiveEngineerScreen(root,on_ai_change=clicked.append)
        view.set_local_ai_status(None)
        self.assertEqual(view.ai_button.cget("state"),"disabled")
        view.set_local_ai_status((True,"ready",123))
        self.assertEqual(view.ai_button.cget("state"),"normal")
        view._toggle_ai()
        self.assertEqual(clicked,[False])
        state=baseline().state()
        signature=view._last_signature
        view.set_practice_status(state)
        self.assertTrue(view.practice_label.winfo_manager())
        self.assertIn("Обработано кругов",view.practice_label.cget("text"))
        view.set_practice_status(None)
        self.assertFalse(view.practice_label.winfo_manager())
        self.assertEqual(view._last_signature,signature)


if __name__=="__main__":
    unittest.main()

