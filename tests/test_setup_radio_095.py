"""Guarded garage radio; no audio device, game write or network."""
import sys
from dataclasses import replace
import tempfile
from types import SimpleNamespace
from pathlib import Path
from threading import Event
import unittest
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

from engineer_conversation import EngineerConversation, RadioEntry
from engineer_voice import LocalRadioVoice
from verified_facts import VerifiedFact


class SetupRadioTests(unittest.TestCase):
    def test_transcript_owner_generation_and_cooldown(self):
        radio=EngineerConversation()
        uid="1234567890abcdef"
        facts=(VerifiedFact("flashback_count",0.,"count","LIVE",uid+":0:4","p",10.,0.,"native-event-counter"),
               VerifiedFact("speed",0.,"km/h","LIVE",uid+":0:4","p",10.,0.,"packet"))
        radio.update(facts,now=10.)
        args=dict(profile_id="p",session_uid=uid,player_index=0,generation=4,now=11.,
                  text="На следующий выезд попробуй: дифференциал — тридцать пять процентов.",
                  evidence=("setup_hypothesis",),validator=lambda:True)
        self.assertIsNone(radio.setup_trial(**dict(args,generation=3)))
        self.assertIsNone(radio.setup_trial(**dict(args,validator=lambda:False)))
        e=radio.setup_trial(**args)
        self.assertEqual(e.code,"SETUP_TRIAL")
        self.assertEqual(e.session_key,uid+":0")
        self.assertEqual(radio.entries[0],e)
        self.assertIsNone(radio.setup_trial(**dict(args,now=12.)))

    def test_voice_queue_requires_guard_and_rechecks_at_delivery(self):
        started=Event()
        release=Event()
        spoken=[]
        def run(text):
            spoken.append(text)
            if text=="block":
                started.set()
                release.wait(2)
        voice=LocalRadioVoice(enabled=True,runner=run)
        self.addCleanup(voice.close)
        self.addCleanup(release.set)
        def entry(seq,code,text):
            return RadioEntry(seq,time.monotonic(),None,"s","p",code,text,(),3,False)
        self.assertFalse(voice.submit(entry(1,"SETUP_TRIAL","unguarded")))
        self.assertTrue(voice.submit(entry(2,"RADIO_ON","block")))
        self.assertTrue(started.wait(1))
        valid=[True]
        self.assertTrue(voice.submit(entry(3,"SETUP_TRIAL","stale"),validator=lambda:valid[0]))
        valid[0]=False
        release.set()
        # A normal following message proves the queued stale instruction was skipped.
        self.assertTrue(voice.submit(entry(4,"RADIO_ON","after")))
        deadline=time.monotonic()+1
        while "after" not in spoken and time.monotonic()<deadline:
            time.sleep(.01)
        self.assertEqual(spoken,["block","after"])

    def test_host_confirmation_and_fresh_source_dispatch(self):
        from profiles import ProfileStore
        from test_profile_portability import recording
        from test_setup_recommendation_gate_095 import evidence,live
        from setup_intelligence import analyze_recording
        from setup_recommendation_gate import candidate_from_stint
        from ui.setup_lab_screen import SetupLabHost,_stamp
        with tempfile.TemporaryDirectory() as td:
            store=ProfileStore(Path(td)/"Data")
            owner=store.create("Pilot","Engineer")
            store.choose(owner.profile_id)
            path=store.recording_dir(owner.profile_id)/"fp.sqlite"
            recording(path,4)
            uid="1234567890abcdef"
            store.register_recording(owner.profile_id,path,uid,2026,1)
            sid=store.session_rows(owner.profile_id)[0][0]
            laps=tuple(replace(l,profile_id=owner.profile_id,recording_id=sid,
                               session_uid=uid,player_index=1) for l in evidence().laps)
            report=analyze_recording(laps,profile_id=owner.profile_id,recording_id=sid)
            c=candidate_from_stint(report.stints[0],0,"on_throttle_diff")
            source=object()
            current=[live(c)]
            delivered=[]
            host=SetupLabHost(SimpleNamespace(add_section=lambda *a,**k:None),store,
                is_recording_active=lambda _:False,
                live_provider=lambda:(source,current[0],time.monotonic(),False),
                send_setup=lambda p,v:delivered.append((p,v)) or True)
            self.addCleanup(host.executor.shutdown,wait=True)
            host.profile=owner.profile_id
            host.analysis=((sid,owner.profile_id,path,uid,2026,1),report,_stamp(path))
            kwargs=dict(minimum="10",maximum="100",step="5",revision="R1",
                        menu_available=True,comparable=True)
            self.assertIsNone(host.recommend_setup(report,0,0,"on_throttle_diff",
                                               **dict(kwargs,menu_available=False)))
            p=host.recommend_setup(report,0,0,"on_throttle_diff",**kwargs)
            self.assertEqual(p.after,35)
            self.assertTrue(delivered[0][1]())
            current[0]=live(c,speed=2)
            self.assertFalse(delivered[0][1]())
            current[0]=live(c)
            host.invalidate_setup()
            self.assertFalse(delivered[0][1]())

    def test_active_setup_guard_revokes(self):
        started=Event()
        release=Event()
        def run(text):
            started.set()
            release.wait(2)
        voice=LocalRadioVoice(enabled=True,runner=run)
        self.addCleanup(voice.close)
        self.addCleanup(release.set)
        valid=[True]
        e=RadioEntry(1,time.monotonic(),None,"s","p","SETUP_TRIAL","setup",(),3,False)
        self.assertTrue(voice.submit(e,validator=lambda:valid[0]))
        self.assertTrue(started.wait(1))
        cancel=voice._active_cancel
        valid[0]=False
        voice.refresh(())
        self.assertTrue(cancel.is_set())


if __name__=="__main__":
    unittest.main()
