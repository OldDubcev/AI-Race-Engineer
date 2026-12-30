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
from test_weekend_engineering import session, flbk, setup_observation
from test_setup_recommendation_gate_095 import evidence

UID=b"12345678"
OWNER=("p",UID.hex(),0,1)


def stream(stage=1,uid=UID,link=13,low=False,laps=3,neutral=False):
    """Three complete synthetic timed laps, actual packet decoder path."""
    for n in range(laps*20+2):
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
        steer=.08 if neutral else .12 if dist==100 else .30 if dist==150 else .08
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

    def test_nine_normal_laps_produce_periodic_feedback_and_model_choices(self):
        from live_setup_advisor import decision_for
        core=LiveSetupCore()
        reports={}
        for packet,t in stream(laps=9,neutral=True):
            core.ingest(packet,t,OWNER)
            state=core.state()
            if state and state.advice and state.advice.code.startswith("progress:"):
                reports[state.advice.code]=decision_for(state)
        self.assertGreaterEqual(len(reports),3)
        self.assertIn("progress:1:pace", reports)
        self.assertIn("progress:2:pace", reports)
        for code,decision in reports.items():
            self.assertIsNotNone(decision)
            self.assertIn("evidence_quality",decision.context)
            self.assertTrue(decision.context["measured_laps"])
            self.assertTrue(any("Замер" in c["radio"] or "замер" in c["radio"] for c in decision.choices))
        self.assertGreaterEqual(core.completed,9)

    def test_rolling_reports_rotate_instead_of_repeating_identical_fact(self):
        core=LiveSetupCore()
        reports={}
        for packet,t in stream(laps=9,neutral=True):
            core.ingest(packet,t,OWNER)
            state=core.state()
            if state and state.advice and state.advice.code.startswith("progress:"):
                reports[state.advice.key]=state.advice
        texts=[a.text for a in reports.values()]
        self.assertEqual(len(texts),len(set(texts)))
        self.assertTrue(any(a.code.endswith(":fuel") for a in reports.values()))
        self.assertTrue(any(a.code.endswith(":wear") for a in reports.values()))

    def test_six_laps_without_any_setup_still_produce_measured_ai_decisions(self):
        from live_setup_advisor import decision_for, independent_practice_advice
        core=LiveSetupCore()
        reports={}
        for packet,t in stream(laps=6,neutral=True):
            if packet[6]==5:
                continue
            core.ingest(packet,t,OWNER)
            state=core.state()
            if state and state.advice:
                reports[state.advice.key]=state
        self.assertGreaterEqual(len(reports),3)
        self.assertEqual(core.state().practice_completed,6)
        self.assertIsNone(core.state().setup_id)
        self.assertEqual(core.completed,0)
        self.assertTrue(all(not l.eligible for l in core.collector.laps))
        for state in reports.values():
            self.assertTrue(independent_practice_advice(state.advice))
            self.assertIsNotNone(decision_for(state))
            self.assertTrue(all(not l["same_setup"] for l in state.measured_laps))
            self.assertFalse(any(a.code.endswith("setup_pace") for a in state.options))

    def test_setup_conflicts_for_entire_stint_do_not_silence_measured_pace(self):
        from live_setup_advisor import decision_for
        from setup_lab_model import SetupLabModel
        acc=LiveAccumulator090()
        model=SetupLabModel()
        core=LiveSetupCore()
        reports={}
        for packet,t in stream(laps=6,neutral=True):
            if packet[6]==5 and t>=1.:
                b=bytearray(packet)
                b[29:33]=bytes((40,37,90,35))
                packet=bytes(b)
            accepted=acc.ingest(packet,t)
            model.update(acc.snapshot(t),profile_id="p",source="udp",now=t)
            if accepted:
                core.ingest(packet,t,OWNER)
            state=core.state()
            if state and state.advice:
                reports[state.advice.key]=state
        self.assertEqual(len(model.versions),1)
        self.assertEqual(len(core.setup_marks),1)
        self.assertEqual(core.state().practice_completed,6)
        self.assertGreaterEqual(len(reports),3)
        self.assertTrue(all(decision_for(s) is not None for s in reports.values()))
        self.assertTrue(all(not l.eligible for l in core.collector.laps))
        # Exercise the actual production freshness guard on the same receiver
        # snapshot. The worker's measured result must survive absent CarSetup.
        from production_live_090 import ProductionLive090
        identity=SimpleNamespace(profile_id="p")
        context=SimpleNamespace(identity=identity,store=SimpleNamespace(active=lambda:identity),
                                is_recording=lambda:False)
        live=ProductionLive090(context=context)
        live.receiver=SimpleNamespace(latest=lambda:acc.snapshot(t),error=None)
        state=core.state()
        live.setup_worker=SimpleNamespace(latest=lambda now,owner:state if owner==state.owner else None)
        result=live.latest_setup_status()
        self.assertIsNotNone(result)
        self.assertEqual(result.advice,state.advice)
        self.assertTrue(result.options)
        self.assertIsNone(result.effect)

    def test_traffic_does_not_suppress_practice_reports_or_invent_setup_cause(self):
        from setup_traffic import NEAR
        core=LiveSetupCore()
        reports={}
        def with_traffic(packet):
            b=bytearray(packet)
            if b[6]==4:
                b[29]=2
            if b[6]==2:
                offset=29+57
                dist=struct.unpack_from("<f",b,49)[0]
                struct.pack_into("<f",b,offset+20,(dist+100)%1000)
                b[offset+32]=2
                b[offset+34]=0
                b[offset+44:offset+46]=bytes((1,2))
            return b
        def ingest(packet,t):
            core.ingest(packet,t,OWNER)
            state=core.state()
            if state and state.advice and state.advice.code.startswith("progress:"):
                reports[state.advice.key]=state
        # Repeat the failed QA shape: six laps on A, four on B, traffic
        # present throughout and a measured half-second pace change.
        for packet,t in stream(laps=6,neutral=True):
            ingest(bytes(with_traffic(packet)),t)
        for packet,t in stream(laps=4,neutral=True):
            b=with_traffic(packet)
            struct.pack_into("<fII",b,15,t+61.,int(t*2)+124,int(t*2)+124)
            if b[6]==5:
                b[31]=55
            if b[6]==2:
                b[62]+=7
                struct.pack_into("<I",b,29,80500)
            ingest(bytes(b),t+61.)
        self.assertGreaterEqual(len(reports),3)
        self.assertEqual(len({s.setup_id for s in reports.values()}),2)
        comparison=next(s.advice for s in reports.values() if s.advice.code.endswith(":setup_pace"))
        self.assertIn("0.50 сек. медленнее",comparison.text)
        self.assertIn("Условия не сопоставлены",comparison.text)
        for state in reports.values():
            self.assertEqual(state.traffic,NEAR)
            self.assertEqual(state.advice.kind,"observation")
            self.assertFalse(state.advice.region_m)
            self.assertNotIn("боксы",state.advice.text)
        self.assertTrue(all(not l.eligible for l in core.collector.laps))

    def test_conflicting_setup_for_seven_seconds_never_creates_track_version(self):
        from setup_lab_model import SetupLabModel
        acc=LiveAccumulator090()
        model=SetupLabModel()
        core=LiveSetupCore()
        for packet,t in stream(laps=9,neutral=True):
            if packet[6]==5 and 32.<=t<39.:
                b=bytearray(packet)
                b[31]=55
                packet=bytes(b)
            accepted=acc.ingest(packet,t)
            snap=acc.snapshot(t)
            model.update(snap,profile_id="p",source="udp",now=t)
            if accepted:
                core.ingest(packet,t,OWNER)
        self.assertEqual(len(model.versions),1)
        self.assertEqual(len(core.setup_marks),1)
        self.assertGreaterEqual(core.completed,8)
        self.assertEqual(model.versions[0].as_dict()["on_throttle_diff"],60)
        # A real edit remains provisional until confirmed after departure.
        for t,driver,pit,speed in ((91.,0,1,0),(91.6,0,1,0),
                                    (92.2,1,0,150),(92.8,1,0,150)):
            b=bytearray(session(clock=t))
            b[27]=0
            struct.pack_into("<I",b,23,200)
            packets=(bytes(b),*setup_observation(t,55,driver=driver,pit=pit,speed=speed,player=0))
            for raw in packets:
                b=bytearray(raw)
                struct.pack_into("<I",b,23,200)
                packet=bytes(b)
                if acc.ingest(packet,t):
                    core.ingest(packet,t,OWNER)
                model.update(acc.snapshot(t),profile_id="p",source="udp",now=t)
        self.assertEqual([v.number for v in model.versions],[1,2])
        self.assertEqual(len(core.setup_marks),2)
        self.assertEqual(core.completed,0)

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
            # A corroborated mechanical observation is factual; the
            # independent candidate/AI decision separately authorizes a task.
            self.assertEqual(core.advice.kind,"observation")
            self.assertNotIn("боксы",core.advice.text)
            if corroborated:
                self.assertIn("раскрутка",core.advice.text)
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

    def test_native_flashback_keeps_completed_laps_and_rejects_future_advice(self):
        # Real wire packet path: accumulator -> practice owner -> worker.
        worker=LiveSetupWorker()
        self.addCleanup(worker.close)
        acc=LiveAccumulator090()
        base=time.monotonic()-31.
        raw=list(stream())
        def deliver(packet,at):
            accepted=acc.ingest(packet,at)
            snap=acc.snapshot(at)
            owner=practice_owner(snap,"p")
            worker.offer(packet if accepted else b"",at,owner,
                         rewind_count=snap.flashback_count,
                         timeline_epoch=snap.setup_timeline_epoch,rewinds=snap.setup_rewinds)
            return owner
        def await_state(owner,at,check):
            deadline=time.monotonic()+2
            while time.monotonic()<deadline:
                value=worker.latest(at,owner)
                if value is not None and check(value):
                    return value
                time.sleep(.005)
            self.fail("Expected a fresh worker state")
        for packet,t in raw:
            owner=deliver(packet,base+t)
        old=await_state(owner,base+30.5,lambda s:s.advice is not None and s.lap==5 and s.updated_at==base+30.5)
        self.assertGreaterEqual(old.completed,3)
        def rewind(target,frame,at):
            b=bytearray(flbk(32.,target))
            b[27]=0
            struct.pack_into("<I",b,23,frame)
            deliver(bytes(b),at)
        def burst(game,frame,at):
            source=[p for p,t in raw if t==game]
            for p in source:
                b=bytearray(p)
                struct.pack_into("<I",b,23,frame)
                result=deliver(bytes(b),at)
            return result
        now=base+31.
        # Flashback within the current lap; previous completed laps survive.
        rewind(30.5+.25,100,now)
        self.assertIsNone(worker.latest(now,owner))
        # Fresh packet timestamps must return to the confirmed target.
        # Last complete boundary is at 30.5; reuse its wire values at 30.75.
        for packet,t in raw[-8:]:
            b=bytearray(packet)
            struct.pack_into("<fI",b,15,30.75,100)
            struct.pack_into("<I",b,23,101)
            owner2=deliver(bytes(b),now+.01)
        surviving=await_state(owner2,now+.01,lambda s:s.setup_id==old.setup_id and s.lap is not None)
        self.assertEqual(surviving.completed,old.completed)
        self.assertIsNone(surviving.advice)
        self.assertIsNone(surviving.effect)
        # Cross a completed-lap boundary; only the abandoned suffix is lost.
        rewind(20.5,110,now+.02)
        owner3=burst(20.5,111,now+.03)
        earlier=await_state(owner3,now+.03,lambda s:s.setup_id==old.setup_id and s.lap is not None)
        # The native target is the timing-line boundary itself: the
        # measured prefix survived and the resumed packet closes it once.
        self.assertEqual(earlier.completed,old.completed-1)
        if earlier.advice is not None:
            self.assertEqual(earlier.advice.owner,owner3)
            self.assertLessEqual(max(earlier.advice.support),3)
            self.assertGreaterEqual(earlier.advice.created_at,now+.03)
        # A second unknown target is not proof that any lap survived.
        rewind(float("nan"),120,now+.04)
        owner4=burst(20.5,121,now+.05)
        reset=await_state(owner4,now+.05,lambda s:s.setup_id==old.setup_id and s.lap is not None)
        self.assertEqual(reset.completed,0)

    def test_rollback_restores_previous_setup_progress_and_keeps_sequence(self):
        core=LiveSetupCore()
        for packet,t in stream():
            core.ingest(packet,t,OWNER)
        old_count=core.completed
        old_id=core.setup_id
        old_seq=core.seq
        changed=bytearray(sample(player=0))
        changed[31]=55
        struct.pack_into("<fII",changed,15,31.,63,63)
        core.ingest(bytes(changed),31.,OWNER)
        self.assertEqual(core.completed,0)
        self.assertNotEqual(core.setup_id,old_id)
        core.rewind(OWNER[:3]+(2,),30.75)
        self.assertEqual(core.setup_id,old_id)
        self.assertEqual(core.completed,old_count)
        self.assertGreaterEqual(core.seq,old_seq)
        self.assertIsNone(core.collector.current)
        self.assertIsNone(core.advice)
        self.assertIsNone(core.evaluation.effect)
        self.assertTrue(core.collector.laps)
        self.assertTrue(all(l.end_sequence<=old_seq for l in core.collector.laps))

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
                self.last_packet_accepted=self.acc.ingest(packet,now)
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
                # The first advisory can be published while final packets
                # are still in the asynchronous worker queue. Flash back only
                # after the fixture's complete prefix (outlap + 3 timed laps).
                if state and state.advice and state.completed==4:
                    break
                time.sleep(.01)
            self.assertIsNotNone(state)
            self.assertIsNotNone(state.advice)
            self.assertEqual(state.completed,4)
            self.assertGreater(recorder.accept.call_count,100)
            count=state.completed
            event=bytearray(flbk(32.,30.75))
            event[27]=0
            struct.pack_into("<I",event,23,100)
            receiver.feed(bytes(event),time.monotonic())
            self.assertIsNone(live.latest_setup_status())
            for packet,t in list(stream())[-8:]:
                b=bytearray(packet)
                struct.pack_into("<fII",b,15,30.75,63,101)
                receiver.feed(bytes(b),time.monotonic())
            deadline=time.monotonic()+1
            after=None
            while time.monotonic()<deadline:
                after=live.latest_setup_status()
                if after is not None and after.setup_id==state.setup_id and after.lap is not None:
                    break
                time.sleep(.01)
            self.assertIsNotNone(after)
            self.assertEqual(after.completed,count)
            if after.advice is not None:
                self.assertIsNone(after.advice.setup_id)
                self.assertIn("practice_stint_box",after.advice.evidence)
                self.assertEqual(after.advice.kind,"observation")
            changed=bytearray(sample(player=0))
            changed[31]=55
            struct.pack_into("<fII",changed,15,31.,64,102)
            receiver.feed(bytes(changed),time.monotonic())
            current=live.latest_setup_status()
            if current and current.advice:
                self.assertIsNone(current.advice.setup_id)
                self.assertIn("practice_stint_box",current.advice.evidence)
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

