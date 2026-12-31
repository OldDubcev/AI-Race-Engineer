"""Production practice resource/return policy; synthetic facts, no physical QA."""
import sys
from pathlib import Path
from dataclasses import replace
from types import SimpleNamespace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

from weekend_intelligence import PracticeStintPlanner,estimate_budget
from test_setup_live_advisor_095 import stream,OWNER
from live_setup_advisor import LiveSetupCore


def lap(n,burn=1.3,exclusions=(),completed=True):
    return SimpleNamespace(lap=n,start_sequence=10*n,end_sequence=10*n+10,
        game_completed=completed,game_valid=True,lap_time_ms=90000,exclusions=exclusions,
        resources=SimpleNamespace(fuel_used_kg=burn,changes=()))


def observe(planner, *, fuel=10.,left=1200,rows=(),number=1,seq=1,driver=1,pit=0,plan=None):
    planner.observe(now=float(seq),sequence=seq,lapdata={"driver_status":driver,"pit_status":pit,"lap":number},
        speed=0 if driver==0 else 180,fuel=fuel,context={"session_type":1,"time_left_s":left},
        laps=tuple(rows),plan=plan,game=float(seq))


class StintTests(unittest.TestCase):
    def test_fuel_budget_uses_measured_burn_despite_traffic_not_partial_or_refuel(self):
        samples=(lap(1,1.2,("traffic_near",)),lap(2,1.3,("invalid_or_unknown",)),
                 lap(3,9.,("partial_start",)),lap(4,12.,completed=False))
        b=estimate_budget(4.,1200,samples)
        self.assertEqual(b.burn_kg,1.3)
        self.assertEqual(b.fuel_laps,1)
        self.assertEqual(len(b.sources),2)
        self.assertIsNone(estimate_budget(None,1200,samples))
        self.assertIsNone(estimate_budget(4.,1200,(samples[2],)).extra_laps)

    def test_planned_run_is_finite_and_return_is_not_repeated(self):
        p=PracticeStintPlanner()
        observe(p)
        self.assertEqual(p.task.phase,"measure")
        observe(p,fuel=8.7,number=2,seq=21,rows=(lap(1),))
        self.assertEqual(p.task.phase,"collect")
        self.assertIn("2 зачётных круга",p.task.text)
        observe(p,fuel=7.4,number=3,seq=31,rows=(lap(1),lap(2)))
        self.assertEqual(p.completed,2)
        observe(p,fuel=6.1,number=4,seq=41,rows=(lap(1),lap(2),lap(3)))
        self.assertEqual(p.task.phase,"review_box")
        task=p.task
        observe(p,fuel=5.9,number=4,seq=42,rows=(lap(1),lap(2),lap(3)))
        self.assertIs(p.task,task)
        observe(p,fuel=5.,number=4,seq=43,driver=3,pit=1)
        self.assertIsNone(p.task)
        observe(p,fuel=12.,number=4,seq=44,driver=0,pit=0)
        self.assertIsNone(p.token)
        observe(p,fuel=12.,number=5,seq=45,rows=(lap(1),lap(2),lap(3)))
        self.assertEqual(p.completed,0)
        self.assertNotEqual(p.token,task.token)

    def test_partial_completion_counts_but_not_as_fuel_sample_and_gap_preserves_return(self):
        p=PracticeStintPlanner()
        observe(p)
        rows=(lap(1,exclusions=("partial_start",)),lap(2),lap(3,exclusions=("partial_finish",)))
        observe(p,rows=rows,number=4,seq=41)
        self.assertEqual(p.completed,3)
        self.assertEqual(p.task.phase,"review_box")
        task=p.task
        p.invalidate()
        self.assertIsNone(p.task)
        self.assertTrue(p.return_required)
        observe(p,rows=rows,number=4,seq=42)
        self.assertIs(p.task,task)
        rewound=p.rewind(35.,rows[:2])
        self.assertEqual(rewound.token,p.token)
        self.assertEqual(rewound.completed,2)
        self.assertIsNone(rewound.task)
        self.assertFalse(rewound.return_required)

    def test_control_or_trial_cannot_demand_unfunded_laps(self):
        for stage in ("baseline","trial"):
            p=PracticeStintPlanner()
            observe(p,fuel=3.7,rows=(lap(1),),number=2,seq=21,
                    plan=SimpleNamespace(stage=stage,completed=0,garage_sequence=1))
            self.assertEqual(p.task.phase,"fuel_box")
            self.assertTrue(p.task.mandatory)
            self.assertIn("вернись в боксы",p.task.text)
            first=p.task
            observe(p,fuel=.3,number=2,seq=22,rows=(lap(1),))
            self.assertIs(p.task,first)
        p=PracticeStintPlanner()
        observe(p,fuel=20.,left=150,rows=(lap(1),),number=2,seq=21)
        self.assertEqual(p.task.phase,"time_box")
        observe(p,fuel=None,left=120,rows=(lap(1),),number=2,seq=22)
        self.assertIsNone(p.task)

    def test_mandatory_fuel_return_is_not_replaced_by_time_return(self):
        p=PracticeStintPlanner()
        rows=(lap(1),)
        observe(p,fuel=1.5,left=1200,rows=rows,number=2,seq=21)
        first=p.task
        self.assertEqual(first.phase,"fuel_box")
        # New fuel estimate no longer crosses the fuel threshold, but the
        # time estimate now requires the same return. Do not repeat it.
        observe(p,fuel=10.,left=100,rows=rows,number=2,seq=22)
        self.assertIs(p.task,first)
        other=PracticeStintPlanner()
        observe(other,fuel=10.,left=100,rows=rows,number=2,seq=21)
        self.assertEqual(other.task.phase,"time_box")
        observe(other,fuel=1.5,left=90,rows=rows,number=2,seq=22)
        self.assertEqual(other.task.phase,"fuel_box")

    def test_rewind_restores_only_prefix_and_game_boundary_independent_of_coverage(self):
        raw=list(stream(laps=3,neutral=True))
        core=LiveSetupCore()
        for packet,t in raw:
            if t<=16.:
                core.ingest(packet,t,OWNER)
        pre=core.collector.current
        self.assertEqual(pre["lap"],3)
        self.assertGreater(len(pre["bins"]),8)
        future_sequences={sample.sequence for sample in pre["bins"].values() if sample.game_seconds>=14.0}
        self.assertTrue(future_sequences)
        old_seq=core.seq
        owner=OWNER[:3]+(2,)
        core.rewind(owner,14.)
        self.assertIsNone(core.collector.current) # pending native resume
        for packet,t in raw:
            if 14.<=t<=20.5:
                core.ingest(packet,t+3.,owner)
        finished=[l for l in core.collector.laps if l.lap==3][-1]
        self.assertTrue(finished.game_completed)
        self.assertTrue(finished.game_valid)
        self.assertNotIn("partial_start",finished.exclusions)
        self.assertEqual(finished.coverage,1.)
        self.assertFalse(future_sequences.intersection(s.sequence for s in finished.samples))
        self.assertTrue(any(s.sequence<old_seq for s in finished.samples))
        self.assertTrue(any(s.sequence>old_seq for s in finished.samples))
        if core.advice:
            self.assertEqual(core.advice.owner,owner)

    def test_pause_without_game_progress_retains_prefix_and_native_checkpoint(self):
        raw=list(stream(laps=3,neutral=True))
        core=LiveSetupCore()
        for packet,t in raw:
            if t<=16.:
                core.ingest(packet,t,OWNER)
        before=core.collector.current
        self.assertGreater(len(before["bins"]),8)
        packet,t=next((p,t) for p,t in reversed(raw) if t<=16.)
        core.ingest(packet,t+30.,OWNER)
        self.assertIs(core.collector.current,before)
        self.assertTrue(core._checkpoints)
        owner=OWNER[:3]+(2,)
        core.rewind(owner,14.)
        for packet,t in raw:
            if 14.<=t<=20.5:
                core.ingest(packet,t+35.,owner)
        finished=[l for l in core.collector.laps if l.lap==3][-1]
        self.assertEqual(finished.coverage,1.)

    def test_same_return_has_stable_key_across_native_generation_only(self):
        from live_setup_advisor import LiveSetupAdvice
        task=LiveSetupAdvice(OWNER,None,3,20.,"observation",
            "practice_stint:12:42:review_box",(),(),"Вернись в боксы.",("practice_stint",))
        self.assertEqual(task.key,replace(task,owner=OWNER[:3]+(2,)).key)
        self.assertNotEqual(task.key,replace(task,owner=("other",*OWNER[1:])).key)
        self.assertNotEqual(task.key,replace(task,code="practice_stint:12:43:review_box").key)

    def test_far_or_late_resume_does_not_join_partial_lap(self):
        raw=list(stream(laps=3,neutral=True))
        core=LiveSetupCore()
        for packet,t in raw:
            if t<=16.:
                core.ingest(packet,t,OWNER)
        owner=OWNER[:3]+(2,)
        core.rewind(owner,14.)
        for packet,t in raw:
            if 16.<=t<=20.5:
                core.ingest(packet,t+3.,owner)
        finished=[l for l in core.collector.laps if l.lap==3][-1]
        self.assertTrue(finished.game_completed)
        self.assertIn("partial_start",finished.exclusions)
        self.assertFalse(finished.eligible)


if __name__=="__main__":
    unittest.main()
