"""Post-Candidate 39: separate exploratory evidence from effect authority."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from test_setup_engineering_block_b_095 import collect, REGION
from setup_diagnostics import (diagnostic_baseline, practice_hypotheses,
    PRACTICE_SIGNALS)
from setup_diagnostics import RULES, Symptom, RegionObservation
from setup_corner_phases import matched_run
from setup_telemetry import FIELDS


def worn(laps, rates=(1.2,1.2,3.8,2.4)):
    """Measured monotonic wear progression, no fabricated setup change."""
    start=(1.,)*4
    result=[]
    for l in laps:
        end=tuple(a+d for a,d in zip(start,rates))
        r=replace(l.resources,start=replace(l.resources.start,wear_max=max(start),wear_wheels=start),
            end=replace(l.resources.end,wear_max=max(end),wear_wheels=end),wear_delta_pp=rates)
        result.append(replace(l,resources=r,wear_start_percent=max(start),
            conditions=replace(l.conditions,wear_start=start,wear_end=end)))
        start=end
    return tuple(result)


class PracticeBlockA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ls,cls.core=collect()
        cls.laps=tuple(ls[-3:])

    def test_wear_progression_does_not_invalidate_diagnosis_or_relax_ab(self):
        laps=worn(self.laps)
        self.assertFalse(matched_run(laps,live_observation=True,local_traffic=True))
        self.assertEqual(diagnostic_baseline(laps),laps)
        result={h.parameter:h for h in practice_hypotheses(laps)}
        h=result["front_left_pressure"]
        self.assertEqual(h.status,"experimental")
        self.assertIsNone(h.direction)
        self.assertEqual(h.region_m,())
        self.assertEqual(h.primary_metric,"wear_delta_pp_per_lap")
        self.assertEqual(len(h.source_ranges),3)
        self.assertEqual(len(h.resource_sequences),3)
        self.assertIn("front_camber",result)
        self.assertNotIn("front_right_pressure",result)

    def test_traffic_reduces_wear_question_to_baseline_not_edit(self):
        laps=worn(self.laps)
        from setup_traffic import TRAFFIC_EXCLUSIONS
        reason=next(iter(TRAFFIC_EXCLUSIONS))
        laps=tuple(replace(l,exclusions=(reason,)) for l in laps)
        h=next(h for h in practice_hypotheses(laps) if h.parameter=="front_left_pressure")
        self.assertEqual(h.status,"needs_controlled_baseline")
        self.assertIsNone(h.direction)

    def test_invalid_stint_never_creates_questions(self):
        a,b,c=worn(self.laps)
        invalid=(replace(b,profile_id="another"),replace(b,setup_id="other"),
                 replace(b,weather=3),replace(b,resources=None),
                 replace(b,resources=replace(b.resources,changes=("fuel",))),
                 replace(b,resources=replace(b.resources,changes=("wheels",))),
                 replace(b,resources=replace(b.resources,start=replace(b.resources.start,fuel=30))),
                 replace(b,resources=replace(b.resources,coverage=())),
                 replace(b,exclusions=("invalid_or_unknown",)),
                 replace(b,lap=b.lap+3))
        for bad in invalid:
            with self.subTest(bad=bad.exclusions):
                self.assertEqual(practice_hypotheses((a,bad,c)),())

    def test_all_twenty_have_routed_question_and_reject_unmatched_rows(self):
        # Isolate rule routing with synthetic symptom/region observations.
        # The existing wire-level Block B fixtures separately exercise
        # physical channels, all 20 metrics and the effect gate.
        self.assertEqual(set(PRACTICE_SIGNALS),set(FIELDS))
        for p in FIELDS:
            with self.subTest(p=p):
                rule=RULES[p]
                index=REGION[p]
                code=PRACTICE_SIGNALS[p][0]
                if code.endswith("_"): code+="rl"
                speed=200 if p.endswith("_wing") else 140
                signature=(float(index*50-50),float(index*50),speed,speed,.1,.2,.05,.05,.05,.05,0.,0.,5.,0.,(0,4))
                obs=lambda l: Symptom(code,l.lap,index,index*50,speed,(),(l.start_sequence,),(),traffic_state="clear")
                def regional(l,parameter,i,**kw):
                    if parameter!=p: return None
                    return RegionObservation(p,l.lap,i,i*50,rule.phase[0],1,
                        (("relative_load_loss",.4),("relative_travel_change",.4)),
                        (l.start_sequence,),signature,.5,.1)
                with patch("setup_diagnostics.observe_lap",side_effect=lambda l:(obs(l),)), \
                     patch("setup_diagnostics.region_observation",side_effect=regional), \
                     patch("setup_diagnostics.engineering_trials",return_value=()):
                    h=next(h for h in practice_hypotheses(self.laps) if h.parameter==p)
                    self.assertEqual(h.status,"experimental")
                    self.assertIsNone(h.direction)
                    self.assertEqual(h.signal,code)
                with patch("setup_diagnostics.observe_lap",side_effect=lambda l:(replace(obs(l),traffic_state="near"),)), \
                     patch("setup_diagnostics.region_observation",side_effect=regional), \
                     patch("setup_diagnostics.engineering_trials",return_value=()):
                    self.assertFalse(any(h.parameter==p for h in practice_hypotheses(self.laps)))
                def mismatched(l,parameter,i,**kw):
                    row=regional(l,parameter,i,**kw)
                    if row and l is self.laps[-1]:
                        return replace(row,signature=(*row.signature[:-1],("different_mode",)))
                    return row
                with patch("setup_diagnostics.observe_lap",side_effect=lambda l:(obs(l),)), \
                     patch("setup_diagnostics.region_observation",side_effect=mismatched), \
                     patch("setup_diagnostics.engineering_trials",return_value=()):
                    self.assertFalse(any(h.parameter==p for h in practice_hypotheses(self.laps)))

    def test_balance_probe_two_recurrences_requires_third_measured_clear_pass(self):
        from setup_diagnostics import observe_lap, _practice_regional
        from test_setup_engineering_block_b_095 import stream
        def reference_stream(*args,**kwargs):
            for raw,t in stream(*args,**kwargs):
                b=bytearray(raw)
                if b[6]==1:
                    b[2]=25  # supported reference menu build, synthetic fixture
                yield bytes(b),t
        with patch("test_setup_engineering_block_b_095.stream",side_effect=reference_stream):
            ls,core=collect(direct=True)
        laps=worn(ls[-3:])
        parameter="front_anti_roll_bar"
        third=laps[-1].lap
        second=laps[-2].lap
        def masked(l,skip):
            return tuple(s for s in observe_lap(l) if not
                         (l.lap in skip and s.code=="steering_response"))
        with patch("setup_diagnostics.observe_lap",side_effect=lambda l:masked(l,{third})):
            h=next(h for h in practice_hypotheses(laps) if h.parameter==parameter)
            self.assertEqual(h.status,"experimental")
            self.assertIsNone(h.direction)
            self.assertEqual(len(h.observations),3)
            self.assertEqual(h.symptom_laps,tuple(l.lap for l in laps[:2]))
            self.assertIn("двух из трёх",h.rationale)
            # A review carries the actual threshold-crossing flags, distinct
            # from the measured baseline; model may not invent recurrence.
            from live_setup_evaluation import PracticeCycleTracker
            from local_engineer_ai import practice_question_context, practice_schema, parse_practice
            tracker=PracticeCycleTracker()
            self.assertTrue(tracker._start_review(laps,(h,),core.owner,
                core.context,core.last_at,"balance"))
            q=practice_question_context(tracker.pending)["practice_hypotheses"]
            self.assertEqual([e["symptom_observed"] for e in q[0]["evidence"]],[True,True,False])
            practice_schema(q)
            self.assertIn("probe",q[0]["actions"])
            decision=parse_practice('{"review":"P0_decrease_A0","lead":0}',q)
            self.assertTrue(tracker.resolve_review(tracker.pending,decision,core.last_at))
            self.assertEqual(tracker.plan.stage,"box")
            self.assertEqual(tracker.plan.hypothesis.parameter,parameter)
            self.assertEqual(tracker.plan.probe.candidate.direction,"decrease")
            bad=dict(q[0],evidence=tuple(dict(e,symptom_observed=i==0)
                     for i,e in enumerate(q[0]["evidence"])))
            with self.assertRaises(ValueError):
                practice_schema((bad,))
            # The missing symptom is NOT permission to ignore a missing or
            # traffic-affected third measurement of the same region.
            z=replace(laps[-1],traffic_bins=tuple((i,"near") for i,_ in laps[-1].traffic_bins))
            self.assertFalse(any(p==parameter for p,*_ in _practice_regional((*laps[:2],z))))
            z=replace(laps[-1],samples=tuple(s for s in laps[-1].samples
                       if s.bin_index!=h.region_m[0]//50))
            self.assertFalse(any(p==parameter for p,*_ in _practice_regional((*laps[:2],z))))
        with patch("setup_diagnostics.observe_lap",side_effect=lambda l:masked(l,{second,third})):
            self.assertFalse(any(p==parameter for p,*_ in _practice_regional(laps)))

    def test_direction_is_only_from_existing_strict_trials(self):
        ls,core=collect(direct=True)
        result=practice_hypotheses(ls[-3:])
        h=next(h for h in result if h.parameter=="front_anti_roll_bar")
        self.assertEqual(h.status,"directional")
        self.assertEqual(h.direction,"decrease")
        # No direction after high wear, even with same local signals.
        result=practice_hypotheses(worn(ls[-3:]))
        self.assertTrue(all(h.direction is None for h in result))
        self.assertIn("front_anti_roll_bar",{h.parameter for h in result})
        self.assertTrue(any(h.parameter=="front_anti_roll_bar" for h in core.state().experiment_questions))
        core.reset(core.owner,invalidate=True)
        self.assertEqual(core.experiment_questions,())
