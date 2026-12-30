"""Candidate 39 block E: live weekend -> qualifying, automatic owned archive restore."""
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import sys
import tempfile
import time
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from setup_qualifying_briefing import automatic_briefing,archive_source,snapshot_memory
from weekend_engineering import from_live_weekend,weekend_key,decode_weekend,WeekendView
from live_setup_advisor import LiveSetupWorker,practice_radio_context
from live_protocol_090 import LiveAccumulator090
from production_live_090 import ProductionLive090
from setup_telemetry import FIELDS
from test_setup_practice_block_d_095 import weekend_review,stage_drive,stage_packet
from test_setup_practice_block_b_095 import packets,OWNER
from test_setup_local_ai_095 import until
from test_setup_ab_experiment_095 import trial
from verified_facts import from_live_snapshot
from engineer_conversation import EngineerConversation


def q_snapshot(stage=5,uid=b"QUALIFY1",link=16,pressure=23.6,garage=True):
    acc=LiveAccumulator090()
    for raw,t in packets(pressure=pressure,garage=garage):
        b=bytearray(stage_packet(raw,stage,uid,link))
        if b[6]==2 and garage:
            b[62]=1
        acc.ingest(bytes(b),t)
    return acc.snapshot(t)


def live_weekend():
    core,_=weekend_review()
    stage_drive(core,3,b"FP3ABCDE",15,pressure=23.6)
    return core,snapshot_memory(core)


class PracticeBlockE(unittest.TestCase):
    def test_fp1_fp2_fp3_use_measured_history_not_strict_gate(self):
        core,memory=live_weekend()
        snap=q_snapshot()
        v=from_live_weekend(snap,profile_id=OWNER[0])
        self.assertIsNotNone(v)
        self.assertIsNotNone(v.setup)
        brief=automatic_briefing(v,memory)
        self.assertEqual(brief.status,"evidence",brief.text)
        for stage in ("FP1:","FP2:","FP3:"):
            self.assertIn(stage,brief.text)
        self.assertIn("23.5 → 23.6",brief.text)
        self.assertIn("рабочая основа",brief.text)
        self.assertIn("Незавершённые",brief.text)
        self.assertIn("расход",brief.text.lower())
        self.assertIn("не прогноз",brief.text)
        self.assertIn("Ревизия",brief.text)
        self.assertLessEqual(len(brief.radio),400)
        # Traffic blocks strict comparison, not an actual timed valid lap.
        congested=replace(memory,laps=tuple(replace(l,eligible=False,exclusions=("traffic_near",)) for l in memory.laps),
                          experiments=(),notes=())
        b=automatic_briefing(v,congested)
        self.assertEqual(b.status,"evidence")
        self.assertIn("0 чистых",b.text)
        self.assertIn("Преимущество другого сетапа не установлено",b.text)
        self.assertNotIn("Измеренные изменения:",b.text)
        self.assertTrue(b.radio)
        pending=automatic_briefing(v,congested,archive_pending=True)
        self.assertEqual(pending.status,"evidence")
        self.assertFalse(pending.radio)

    def test_real_q1_snapshot_production_and_conversation(self):
        core,memory=live_weekend()
        snap=q_snapshot()
        svc=ProductionLive090.__new__(ProductionLive090)
        svc.context=SimpleNamespace(identity=SimpleNamespace(profile_id=OWNER[0]),
                                    store=SimpleNamespace(active=lambda:SimpleNamespace(profile_id=OWNER[0])))
        svc._closed=False;svc.sink=None
        svc.receiver=SimpleNamespace(latest=lambda:snap,error=None)
        svc.setup_worker=SimpleNamespace(latest=lambda now,owner:None,weekend_snapshot=lambda:memory)
        state=svc.latest_setup_status()
        self.assertIsNotNone(state)
        self.assertEqual(state.advice.code,"qualifying_briefing")
        self.assertIsNone(state.practice_plan)
        self.assertIsNone(state.selected_trial)
        self.assertEqual(state.owner[1],snap.session_uid)
        now=time.monotonic()
        def facts(at):
            return from_live_snapshot(snap,session_key=f"{snap.session_uid}:0:{snap.generation}",
                profile_key=OWNER[0],observed_at=at-snap.age_seconds,now=at)
        f=facts(now)
        self.assertTrue(practice_radio_context(state,f,now))
        convo=EngineerConversation()
        convo.update(f,now=now)
        convo.update(facts(now+10),now=now+10)
        entry=convo.setup_check(state.advice,now=now+10,validator=lambda:True)
        self.assertIsNotNone(entry)
        self.assertIn("qualifying_briefing",entry.evidence)
        self.assertEqual(entry.code,"SETUP_CHECK")
        from engineer_voice import LocalRadioVoice
        voice=LocalRadioVoice.__new__(LocalRadioVoice)
        voice._values={x.channel:x.value for x in facts(now+10)}
        voice._setup_validators={(entry.profile_key,entry.session_key,entry.sequence):lambda:True}
        self.assertTrue(voice._valid(entry,now+10))
        voice._values.update(speed=180,driver_status=1)
        self.assertFalse(voice._valid(entry,now+10))
        # Q cannot admit ordinary garage test or practice advice.
        self.assertIsNone(convo.setup_check(replace(state.advice,code="ordinary",kind="test",evidence=()),
                                           now=now+30,validator=lambda:True))
        # Flying lap must not get this radio or resurrect a practice plan.
        flying=q_snapshot(garage=False)
        svc.receiver.latest=lambda:flying
        flying_state=svc.latest_setup_status()
        self.assertIsNotNone(flying_state)
        self.assertIsNone(flying_state.advice)
        self.assertTrue(flying_state.briefing)

    def test_scope_wrong_context_ambiguous_attempt_and_dedup(self):
        _,mem=live_weekend()
        v=from_live_weekend(q_snapshot(),profile_id=OWNER[0])
        reference=automatic_briefing(v,mem)
        self.assertEqual(reference.status,"evidence")
        for wrong in (replace(v,profile_id="other"),replace(v,key=("other",)+v.key[1:]),
                      replace(v,context={**v.context,"track_length_m":2000}),
                      replace(v,player_index=2)):
            self.assertNotEqual(automatic_briefing(wrong,mem).status,"evidence")
        self.assertEqual(automatic_briefing(v,mem,(replace(mem,origin="archive"),)).text,reference.text)
        extra=replace(mem.laps[0],uid="otherfp1",session_link=999)
        b=automatic_briefing(v,replace(mem,laps=mem.laps+(extra,)))
        self.assertIn("несколько несвязанных попыток",b.text)
        self.assertNotIn("23.5 → 23.6",b.text)
        q2=replace(v,context={**v.context,"schedule":(1,2,3,5,6,7,15),"session_type":6})
        self.assertEqual(automatic_briefing(q2,mem).status,"unavailable")
        self.assertEqual(automatic_briefing(v,mem,simulation=True).status,"unavailable")
        sprint=replace(v,context={**v.context,"schedule":(1,10,11,12,16,5,6,7,15),"session_type":10})
        first=mem.laps[0]
        sprint_memory=replace(mem,stage=1,link=first.session_link,
            owner=(mem.owner[0],first.uid,mem.owner[2],mem.owner[3]),
            laps=tuple(l for l in mem.laps if l.stage==1),
            experiments=tuple(e for e in mem.experiments if e.stage==1),
            notes=tuple(n for n in mem.notes if n.stage==1))
        sq=automatic_briefing(sprint,sprint_memory)
        self.assertEqual(sq.status,"evidence")
        self.assertIn("FP1:",sq.text)
        self.assertNotIn("FP2:",sq.text)
        self.assertNotIn("FP3:",sq.text)

    def test_synthetic_clean_archives_restore_observed_change_without_fake_request(self):
        laps=tuple(trial(n=3)+trial(n=3,variant=True))
        l=laps[0];c=l.conditions
        key=(l.profile_id,c.team_id)+tuple(l.context[i] for i in (0,1,2,3,4,5,6,7,10))
        src=archive_source(laps,key=key,layout=(l.track_length_m,l.sector_starts_m),
                           owner=(l.profile_id,l.session_uid,l.player_index,0),stage=l.context[9],link=l.context[8])
        self.assertTrue(src.laps)
        self.assertTrue(src.experiments)
        e=src.experiments[0]
        self.assertEqual(e.origin,"archive")
        self.assertIsNone(e.requested_after)
        self.assertIsNotNone(e.confirmed_after)
        self.assertTrue(e.detail)
        bad=archive_source(tuple(replace(x,exclusions=("traffic_near",)) for x in laps),
                           key=key,layout=src.layout,owner=src.owner,stage=src.stage,link=src.link)
        self.assertTrue(bad.laps)
        self.assertFalse(bad.experiments)

    def test_worker_snapshot_survives_q1_handoff(self):
        worker=LiveSetupWorker(capacity=6000)
        self.addCleanup(worker.close)
        base=time.monotonic()
        uid=b"RESTORE3";owner=(OWNER[0],uid.hex(),0,4)
        for raw,t in packets():
            worker.offer(stage_packet(raw,3,uid,15),base+t,owner)
        mem=until(lambda:worker.weekend_snapshot() if worker.weekend_snapshot()
                  and len(worker.weekend_snapshot().laps)>=3 else None,5)
        self.assertIsNotNone(mem,worker.error)
        worker.offer(next(packets())[0],base+32,None)
        self.assertIsNone(worker.latest(base+32,owner))
        v=from_live_weekend(q_snapshot(pressure=23.5),profile_id=OWNER[0])
        self.assertEqual(automatic_briefing(v,worker.weekend_snapshot()).status,"evidence")

    def test_registered_replay_records_restore_after_restart(self):
        from profiles import ProfileStore
        from replay import Archive
        from recording_sink_090 import RecordingSink090
        from test_setup_recording_095 import terminal
        from ui.setup_lab_screen import scan_weekend_archives
        from ui.replay_access_guard_090 import ReplayAccessGuard
        with tempfile.TemporaryDirectory() as temp:
            store=ProfileStore(Path(temp)/"Data")
            person=store.create("Pilot","Engineer");store.choose(person.profile_id)
            home=store.recording_dir(person.profile_id,create=True)
            sink=RecordingSink090(store=store,identity=person,archive=Archive(home/".pending"),completed_only=True)
            acc=LiveAccumulator090()
            try:
                for stage,uid in ((1,b"ARCHIVE1"),(2,b"ARCHIVE2"),(3,b"ARCHIVE3")):
                    start=stage*40.
                    for raw,t in packets():
                        b=stage_packet(raw,stage,uid,12+stage)
                        acc.ingest(b,start+t);sink.accept(b,start+t,acc.snapshot(start+t))
                    b=terminal(uid,8);acc.ingest(b,start+31.);sink.accept(b,start+31.,acc.snapshot(start+31.))
            finally:
                sink.close()
            self.assertEqual(len(store.session_rows(person.profile_id)),3)
            records=tuple((r[0],r[1],Path(store.data_root)/r[2],r[3],r[4],r[5])
                          for r in reversed(store.session_rows(person.profile_id)))
            q=from_live_weekend(q_snapshot(pressure=23.5),profile_id=person.profile_id)
            guard=ReplayAccessGuard(store,is_recording_active=lambda _:False)
            found=scan_weekend_archives(records,guard,Event(),q.key,(1000,None),0,(1,2,3))
            self.assertEqual({x[1].stage for x in found},{1,2,3},found)
            b=automatic_briefing(q,None,tuple(x[1] for x in found))
            self.assertEqual(b.status,"evidence",b.text)
            self.assertIn("FP1:",b.text);self.assertIn("FP2:",b.text);self.assertIn("FP3:",b.text)
            # Rejected/active recording is not reinterpreted.
            denied=scan_weekend_archives(records,lambda *a:False,Event(),q.key,(1000,None),0,(1,2,3))
            self.assertEqual(denied,())
            # Real host poll, no user action or opened analysis screen.
            from ui.setup_lab_screen import SetupLabHost
            from concurrent.futures import ThreadPoolExecutor
            host=SetupLabHost.__new__(SetupLabHost)
            host.briefing_future=None;host.future=None
            host._reset_auto_briefing()
            host.records=lambda:records
            host.guard=guard
            published=[]
            source=SimpleNamespace(set_weekend_briefing_sources=lambda *args:published.append(args),
                                   weekend_memory=lambda:None)
            with ThreadPoolExecutor(max_workers=1) as host.executor:
                host._sync_auto_briefing(source,q)
                self.assertTrue(published[-1][2])
                host.briefing_future.result(timeout=15)
                host._sync_auto_briefing(source,q)
                self.assertEqual({x.stage for x in published[-1][1]},{1,2,3})
                self.assertFalse(published[-1][2])
                # Revocation clears previous result without another click.
                host.guard=lambda *a:False
                host._sync_auto_briefing(source,q)
                self.assertFalse(published[-1][1])
                host._sync_auto_briefing(source,None)
                self.assertEqual(published[-1],(None,()))


if __name__=="__main__":
    unittest.main()
