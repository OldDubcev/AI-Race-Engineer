"""Live practice integration: real wire packets, bounded worker and guarded radio."""
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import struct
import sys
import time
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

from live_setup_advisor import LiveSetupCore, LiveSetupWorker, practice_owner, safe_radio_window
from weekend_intelligence import WeekendMemory, practice_program
from weekend_engineering import decode_weekend
from live_protocol_090 import EXPECTED, LiveAccumulator090
from engineer_conversation import EngineerConversation, RadioEntry
from engineer_voice import LocalRadioVoice
from verified_facts import VerifiedFact
from test_setup_telemetry import sample
from test_weekend_engineering import session
from test_setup_recommendation_gate_095 import evidence

UID=b"12345678"
OWNER=("p",UID.hex(),0,1)


def stream(stage=1,uid=UID,link=13,low=False):
    """Three complete synthetic timed laps, actual packet decoder path."""
    for n in range(61+1):
        game=n*.5
        lap,dist=(1,950) if not n else (2+(n-1)//20,((n-1)%20)*50)
        def packet(kind,template=None):
            b=bytearray(template or bytes(EXPECTED[kind]))
            b[:2]=b"\xea\x07"
            b[5:7]=bytes((1,kind))
            b[7:15]=uid
            struct.pack_into("<fII",b,15,game,n+1,n+1)
            b[27]=0
            return b
        sess=packet(1,session(stage,uid=uid,clock=game,link=link))
        struct.pack_into("<H",sess,33,1000)
        sess[30:32]=bytes((30,24))
        yield bytes(sess),game
        team=packet(4)
        team[29]=1
        struct.pack_into("<H",team,35,480)
        yield bytes(team),game
        yield bytes(packet(5,sample(player=0,uid=uid))),game
        b=packet(7)
        struct.pack_into("<f",b,34,(5. if low else 24.)-n*.05)
        b[55:57]=bytes((16,lap))
        yield bytes(b),game
        b=packet(10)
        struct.pack_into("<4f",b,29,*([2.+n*.02]*4))
        yield bytes(b),game
        b=packet(6)
        steer=.12 if dist==100 else .30 if dist==150 else .08
        struct.pack_into("<Hfff",b,29,150,.3,steer,.05)
        b[59:67]=bytes((95,95,95,95,95,95,95,95))
        yield bytes(b),game
        b=packet(0)
        struct.pack_into("<3h",b,65,1500,0,1000)
        yield bytes(b),game
        b=packet(2)
        struct.pack_into("<I",b,29,80000)
        struct.pack_into("<f",b,49,float(dist))
        b[61:64]=bytes((1,lap,0))
        b[73:75]=bytes((1,2))
        yield bytes(b),game


class LiveAdvisorTests(unittest.TestCase):
    def test_raw_stream_to_repeated_observation_and_actual_run(self):
        core=LiveSetupCore()
        for packet,t in stream():
            core.ingest(packet,t,OWNER)
        state=core.state()
        self.assertEqual(state.program.nominal,"balance")
        self.assertEqual(state.program.focus,"race")
        self.assertTrue(state.advice, [(l.lap,l.exclusions) for l in core.collector.laps])
        self.assertEqual(state.advice.code,"steering_response")
        self.assertEqual(state.advice.kind,"observation")
        self.assertEqual(state.advice.support,(2,3,4))
        self.assertTrue(all(l.source=="LIVE_RAW" for l in core.collector.laps))
        self.assertEqual(state.traffic,"clear")
        self.assertTrue(core.memory.notes)

    def test_directional_test_from_independent_signals_only(self):
        for corroborated in (True,False):
            core=LiveSetupCore()
            core.reset(OWNER)
            core.context=decode_weekend(session(1))
            laps=tuple(replace(l,source="LIVE_RAW",session_uid=OWNER[1],
                recording_id=core.recording_id) for l in evidence(corroborated=corroborated).laps)
            core.collector.laps=list(laps)
            core.setup_id=laps[-1].setup_id
            core._completed_lap(90.)
            self.assertEqual(core.advice.kind,"test" if corroborated else "observation")
            self.assertEqual("боксы" in core.advice.text,corroborated)
            core.reset(OWNER[:3]+(2,))
            self.assertIsNone(core.advice)

    def test_stage_defaults_and_adaptation(self):
        for stage,focus in ((1,"balance"),(2,"race"),(3,"qualifying"),(4,"combined")):
            self.assertEqual(practice_program(dict(session_type=stage)).focus,focus)
        self.assertEqual(practice_program(dict(session_type=1,schedule=(1,10,16,5,15))).focus,"combined")
        self.assertIsNone(practice_program(dict(session_type=15)))
        core=LiveSetupCore()
        for packet,t in stream(stage=2,low=True):
            core.ingest(packet,t,OWNER)
        # Actual low fuel is not labelled qualifying intent; focus is adjusted.
        self.assertEqual(core.program.nominal,"race")
        self.assertEqual(core.program.observed_run,"low_fuel")
        self.assertEqual(core.program.focus,"qualifying")

    def test_weekend_memory_and_profile_isolation(self):
        core=LiveSetupCore()
        for packet,t in stream():
            core.ingest(packet,t,OWNER)
        self.assertTrue(core.memory.notes)
        uid=b"87654321"
        for packet,t in stream(stage=2,uid=uid,link=14):
            core.ingest(packet,t,("p",uid.hex(),0,2))
        state=core.state()
        self.assertTrue(state.previous_notes)
        self.assertIn("прошлой практике",state.advice.text)
        core.reset(("p",uid.hex(),0,3),invalidate=True)
        self.assertTrue(all(n.stage==1 for n in core.memory.notes))
        core.reset(("other",uid.hex(),0,4))
        self.assertFalse(core.memory.notes)

    def test_fresh_owner_worker_and_rewind(self):
        worker=LiveSetupWorker()
        self.addCleanup(worker.close)
        packet=next(stream())[0]
        acc=LiveAccumulator090()
        start=time.monotonic()
        acc.ingest(packet,start)
        snap=acc.snapshot(start+.01)
        owner=practice_owner(snap,"p")
        self.assertIsNotNone(owner)
        worker.offer(packet,start,owner)
        deadline=time.monotonic()+1
        while worker.latest(time.monotonic(),owner) is None and time.monotonic()<deadline:
            time.sleep(.01)
        self.assertIsNotNone(worker.latest(time.monotonic(),owner))
        worker.offer(packet,time.monotonic(),None)
        self.assertIsNone(worker.latest(time.monotonic(),owner))

    def test_production_receiver_fans_out_without_second_socket(self):
        from unittest.mock import patch,Mock
        from production_live_090 import ProductionLive090

        class Receiver:
            def __init__(self,**kw):
                self.acc=LiveAccumulator090()
                self.callback=kw["on_valid_packet"]
                self.error=None
                self.capture_time=None
            def start(self): pass
            def close(self): pass
            def latest(self):
                return self.acc.snapshot(self.capture_time if self.capture_time is not None else time.monotonic())
            def feed(self,packet,now):
                self.acc.ingest(packet,now)
                self.capture_time=now
                try:
                    self.callback(packet,now)
                finally:
                    self.capture_time=None

        identity=SimpleNamespace(profile_id="p")
        context=SimpleNamespace(identity=identity,store=SimpleNamespace(active=lambda:identity),
                                is_recording=lambda:False,archive=object())
        recorder=Mock(failure=None)
        recorder.accept.return_value=True
        with patch("production_live_090.RecordingSink090",return_value=recorder):
            live=ProductionLive090(context=context,receiver_factory=Receiver)
            live.start()
            self.addCleanup(live.stop)
            receiver=live.receiver
            # This is a fast simulated live stream with a single monotonic
            # time base. Ending near now permits the real freshness guard.
            base=time.monotonic()-30.5
            for packet,t in stream():
                receiver.feed(packet,base+t)
            deadline=time.monotonic()+1
            state=None
            while time.monotonic()<deadline:
                state=live.latest_setup_status()
                if state and state.advice:
                    break
                time.sleep(.01)
            self.assertIsNotNone(state)
            self.assertIsNotNone(state.advice)
            self.assertGreater(recorder.accept.call_count,100)
            changed=bytearray(sample(player=0))
            changed[31]=55
            struct.pack_into("<fII",changed,15,31.,63,63)
            receiver.feed(bytes(changed),time.monotonic())
            current=live.latest_setup_status()
            self.assertTrue(current is None or current.advice is None)
            live.stop()
            self.assertIsNone(live.latest_setup_status())

    def test_radio_safe_window_and_context(self):
        core=LiveSetupCore()
        for packet,t in stream():
            core.ingest(packet,t,OWNER)
        state=core.state()
        now=state.updated_at
        def facts(stage=1,brake=0):
            v=dict(session_type_id=stage,flashback_count=0,safety_car=0,
                   speed=180,driver_status=1,pit_status=0,steer=.03,brake=brake,throttle=.5,lap=5)
            return tuple(VerifiedFact(k,float(val),"code","LIVE",
                         f"{OWNER[1]}:0:1","p",now,0.,
                         "native-event-counter" if k=="flashback_count" else "packet") for k,val in v.items())
        self.assertTrue(safe_radio_window(state,facts(),now))
        self.assertFalse(safe_radio_window(state,facts(brake=.2),now))
        self.assertFalse(safe_radio_window(state,facts(stage=15),now))
        radio=EngineerConversation()
        radio.update(facts(),now=now-10)
        radio.update(facts(),now=now)
        entry=radio.setup_check(state.advice,now=now+9,validator=lambda:True)
        self.assertIsNotNone(entry)
        self.assertEqual(entry.code,"SETUP_CHECK")
        self.assertIsNone(radio.setup_check(state.advice,now=now+10,validator=lambda:True))
        radio.update(facts(stage=15),now=now+60)
        self.assertIsNone(radio.setup_check(state.advice,now=now+70,validator=lambda:True))
        voice=LocalRadioVoice(enabled=True,runner=lambda _:None)
        self.addCleanup(voice.close)
        self.assertFalse(voice.submit(replace(entry,created_at=time.monotonic()),validator=lambda:True))
        voice.refresh(facts(stage=15))
        self.assertFalse(voice.submit(replace(entry,created_at=time.monotonic()),validator=lambda:True))


if __name__=="__main__":
    unittest.main()
