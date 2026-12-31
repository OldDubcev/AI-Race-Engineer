"""Post-Candidate 39: owned practice programmes and same-weekend memory."""
from pathlib import Path
import json
import struct
import time
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from live_setup_advisor import LiveSetupCore,LiveSetupWorker,decision_for
from local_engineer_ai import practice_prompt_context
from weekend_intelligence import WeekendMemory,time_for_new_experiment
from test_setup_practice_block_b_095 import packets,drive,OWNER
from test_setup_engineering_block_b_095 import collect
from test_setup_local_ai_095 import until


def stage_packet(raw,stage,uid,link,*,weekend=12,team=480,schedule=(1,2,3,5,15),timer=1800):
    b=bytearray(raw)
    b[7:15]=uid
    if b[6]==1:
        b[2]=25
        b[35]=stage
        struct.pack_into("<II",b,674,weekend,link)
        struct.pack_into("<H",b,38,timer)
        b[732]=len(schedule)
        b[733:733+len(schedule)]=bytes(schedule)
    if b[6]==4:
        struct.pack_into("<H",b,35,team)
    return bytes(b)


def stage_drive(core,stage,uid,link,*,timer=1800,team=480,weekend=12,**kw):
    owner=(OWNER[0],uid.hex(),OWNER[2],OWNER[3]+stage)
    for raw,t in packets(**kw):
        core.ingest(stage_packet(raw,stage,uid,link,timer=timer,team=team,weekend=weekend),t,owner)
    return owner


def weekend_review():
    """Actual B experiment in FP1, followed by a fresh C review in FP2."""
    core=LiveSetupCore()
    drive(core)
    drive(core,offset=31.,garage=True)
    drive(core,offset=32.5,garage=True,pressure=23.6)
    drive(core,offset=34.,lap_offset=5,pressure=23.6,wear_rate=.065)
    assert core.practice_cycle.plan.stage=="result",core.practice_cycle.plan
    core.defer_practice_reviews=True
    stage_drive(core,2,b"FP2ABCDE",14,pressure=23.6)
    return core,decision_for(core.state())


class PracticeBlockD(unittest.TestCase):
    def test_actual_session_transition_to_fresh_review(self):
        core,d=weekend_review()
        state=core.state()
        self.assertEqual(state.program.nominal,"race")
        self.assertTrue(state.previous_laps)
        old=[x for x in state.previous_experiments if x.status=="result"]
        self.assertEqual(len(old),1)
        self.assertEqual((old[0].stage,old[0].before,old[0].requested_after,old[0].confirmed_after,old[0].outcome),
                         (1,23.5,23.6,23.6,"keep_for_check"))
        self.assertIsNone(core.practice_cycle.plan)
        self.assertIsNotNone(core.practice_cycle.pending)
        self.assertEqual(d.context["stage"],2)
        self.assertEqual(d.context["programme"],"race")
        h=d.context["weekend_history"]
        self.assertFalse(h["cross_session_comparable"])
        self.assertFalse(h["car_revision_confirmed"])
        self.assertTrue(any(x["same_configuration"] and x["confirmed_after"]==23.6 for x in h["prior_experiments"]))
        self.assertTrue(all(l.session_uid==core.owner[1] for l in core.practice_cycle.pending.baseline))
        self.assertLess(len(json.dumps(practice_prompt_context(d.context),ensure_ascii=False).encode()),16000)
        stage_drive(core,3,b"FP3ABCDE",15,pressure=23.6)
        state=core.state()
        self.assertEqual(state.program.nominal,"qualifying")
        self.assertEqual({l.stage for l in state.previous_laps},{1,2})
        self.assertEqual({x.stage for x in state.previous_experiments},{1,2})
        self.assertTrue(all(x.confirmed_after is None for x in state.previous_experiments if x.stage==2))
        self.assertIsNone(core.practice_cycle.plan)

    def test_prior_trial_not_confirmed_by_garage_packet_and_rewind(self):
        core=LiveSetupCore();drive(core)
        drive(core,offset=31.,garage=True)
        drive(core,offset=32.5,garage=True,pressure=23.6)
        p=core.practice_cycle.plan
        self.assertIsNotNone(p.variant_id)
        self.assertTrue(core.memory.experiments)
        self.assertTrue(all(x.confirmed_after is None for x in core.memory.experiments))
        drive(core,offset=34.,lap_offset=5,pressure=23.6,wear_rate=.065)
        result=core.memory.experiments[-1]
        self.assertEqual(result.status,"result")
        ends={l.source_end for l in core.memory.laps}
        core.memory.rewind(OWNER[1],13,ends,target=result.game_seconds)
        self.assertTrue(core.memory.experiments)
        self.assertFalse(any(x.status=="result" for x in core.memory.experiments))
        core.memory.rewind(OWNER[1],13,ends,target=0.)
        self.assertFalse(core.memory.experiments)

    def test_isolation_unknown_identity_and_layout(self):
        core,d=weekend_review()
        mem=core.memory;ctx=core.context;uid=core.owner[1]
        old=mem.previous_experiments(uid,ctx)
        self.assertTrue(old); self.assertGreater(len(mem.laps),0)
        self.assertFalse(mem.bind(OWNER[0],ctx,None))
        self.assertEqual(mem.previous_experiments(uid,ctx),())
        self.assertTrue(mem.bind(OWNER[0],ctx,480))
        self.assertEqual(mem.previous_experiments(uid,ctx),old)
        h=mem.context_for(uid,ctx,core.setup_id,(999,999))
        self.assertFalse(any(x["same_configuration"] for x in h["prior_experiments"]))
        self.assertFalse(mem.previous_experiments(uid,dict(ctx,session_link=13)))
        self.assertTrue(mem.bind(OWNER[0],dict(ctx,track_length_m=2000),480))
        self.assertFalse(mem.laps)
        for field,value in (("weekend_link",99),("circuit_id",9),("game_build",(24,1,27))):
            mem=WeekendMemory()
            self.assertTrue(mem.bind(OWNER[0],ctx,480))
            mem.experiments.extend(old)
            self.assertTrue(mem.bind(OWNER[0],dict(ctx,**{field:value}),480))
            self.assertFalse(mem.experiments)
        for profile,team in (("another",480),(OWNER[0],481)):
            mem=WeekendMemory();mem.bind(OWNER[0],ctx,480);mem.experiments.extend(old)
            mem.bind(profile,ctx,team);self.assertFalse(mem.experiments)

    def test_programme_prioritises_actual_measured_questions(self):
        def case(stage,schedule=(1,2,3,5,15)):
            core=LiveSetupCore();core.defer_practice_reviews=True
            uid=b"RANKTEST";owner=(OWNER[0],uid.hex(),0,2)
            def feed(raw,t):
                b=bytearray(stage_packet(raw,stage,uid,14,schedule=schedule))
                if b[6]==10:
                    n=round(t*2)
                    struct.pack_into("<4f",b,29,2+n*.06,2+n*.06,2+n*.12,2+n*.06)
                core.ingest(bytes(b),t,owner)
            collect(direct="front_suspension",packet_sink=feed)
            return core
        first,second,third,sprint=(case(1),case(2),case(3),case(1,(1,10,15,5,15)))
        for c,nom in zip((first,second,third,sprint),("balance","race","qualifying","combined")):
            self.assertEqual(c.state().program.nominal,nom)
            self.assertIsNotNone(c.practice_cycle.pending)
        # Same physical evidence; stage changes the actual first question.
        a=first.practice_cycle.pending.options[0].hypothesis
        b=second.practice_cycle.pending.options[0].hypothesis
        self.assertNotEqual(a.signal,b.signal)
        self.assertEqual(b.primary_metric,"wear_delta_pp_per_lap")
        self.assertNotEqual(a.primary_metric,"wear_delta_pp_per_lap")
        self.assertNotEqual(third.practice_cycle.pending.options[0].hypothesis.primary_metric,"wear_delta_pp_per_lap")

    def test_late_session_does_not_start_five_lap_experiment(self):
        core=LiveSetupCore();core.defer_practice_reviews=True
        stage_drive(core,3,b"SHORTFP3",15,timer=90)
        self.assertFalse(time_for_new_experiment(core.context,core.collector.laps))
        self.assertIsNone(core.practice_cycle.pending)
        self.assertIsNone(core.practice_cycle.plan)
        self.assertTrue(core.memory.laps)
        self.assertTrue(time_for_new_experiment(dict(core.context,time_left_s=0),core.collector.laps))
        self.assertTrue(time_for_new_experiment(dict(core.context,time_left_s=600),core.collector.laps))

    def test_worker_retains_fp1_across_intermission(self):
        worker=LiveSetupWorker(capacity=6000)
        self.addCleanup(worker.close)
        start=time.monotonic()
        def feed(stage,uid,link,base):
            owner=(OWNER[0],uid.hex(),0,stage)
            for raw,t in packets():
                last=base+t
                worker.offer(stage_packet(raw,stage,uid,link),last,owner)
            def current():
                state=worker.latest(last,owner)
                return state if state and state.updated_at==last and state.practice_plan else None
            state=until(current,5)
            self.assertIsNotNone(state,worker.error)
            return owner,state
        first,s1=feed(1,b"WORKERF1",13,start)
        worker.offer(next(packets())[0],start+32,None)
        self.assertIsNone(worker.latest(start+32,first))
        _,s2=feed(2,b"WORKERF2",14,start+40)
        self.assertEqual(s2.program.nominal,"race")
        self.assertTrue(s2.previous_laps)
        self.assertEqual({x.stage for x in s2.previous_experiments},{1})
        self.assertTrue(all(x.confirmed_after is None for x in s2.previous_experiments))
        self.assertNotEqual(s1.practice_plan.owner,s2.practice_plan.owner)

    def test_flashback_other_session_history_stays(self):
        core,d=weekend_review()
        mem=core.memory;uid=core.owner[1];ctx=core.context
        prev=mem.previous_experiments(uid,ctx)
        prev_laps=mem.previous_laps(uid,ctx)
        self.assertTrue(prev);self.assertTrue(prev_laps)
        mem.rewind(uid,14,set(),target=0.)
        self.assertEqual(mem.previous_experiments(uid,ctx),prev)
        self.assertEqual(mem.previous_laps(uid,ctx),prev_laps)
        self.assertFalse(any(n.uid==uid for n in mem.experiments+mem.laps))


if __name__=="__main__":
    unittest.main()
