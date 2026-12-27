"""Automatic LIVE setup effect: packet stream, measured pairing and invalidation."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

from live_setup_advisor import LiveSetupCore
from live_setup_evaluation import LiveEvaluationTracker, evaluate_live, latest_baseline
from setup_ab_experiment import ExperimentContext, evaluate
from setup_telemetry import FIELDS, configuration_id
from test_setup_live_advisor_095 import stream, OWNER
from test_setup_ab_experiment_095 import trial
from test_setup_recommendation_gate_095 import evidence


def as_live(laps):
    return tuple(replace(l,source="LIVE_RAW") for l in laps)


def raw_variant(*,delta=-500,diff=55):
    """Continue the exact same owned session after actual setup change.
    
    Synthetic separate garage stint with matched fuel and tyre conditions,
    no archives, no driver attestation, no button.
    """
    for packet,t in stream():
        b=bytearray(packet)
        struct.pack_into("<fII",b,15,t+31.,int(t*2)+64,int(t*2)+64)
        if b[6]==5:
            b[31]=diff
        if b[6]==2:
            b[62]+=5
            struct.pack_into("<I",b,29,80000+delta)
        yield bytes(b),t+31.


def targeted_series():
    a=as_live(evidence().laps)
    values=list(a[0].conditions.setup_values)
    values[2]=35
    config=configuration_id(dict(zip(FIELDS,values)))
    b=[]
    for l in a:
        amount=1000
        samples=tuple(replace(s,sequence=s.sequence+amount,control_sequence=s.control_sequence+amount,
            g_sequence=s.g_sequence+amount,motion_sequence=s.motion_sequence+amount,
            damage_sequence=s.damage_sequence+amount if s.damage_sequence is not None else None,
            throttle=.9 if s.bin_index==4 else s.throttle,
            speed_kph=195 if s.bin_index==4 else s.speed_kph) for s in l.samples)
        cond=replace(l.conditions,setup_values=tuple(values),
                     start_sources=tuple(x+amount for x in l.conditions.start_sources),
                     end_sources=tuple(x+amount for x in l.conditions.end_sources))
        b.append(replace(l,setup_id=config,lap=l.lap+5,start_sequence=l.start_sequence+amount,
                         end_sequence=l.end_sequence+amount,samples=samples,conditions=cond,
                         rotation_episodes=(),exclusions=("traffic_near",),
                         traffic_bins=tuple((i,"near" if i==12 else state) for i,state in l.traffic_bins)))
    return a,tuple(b)


class LiveEffectTests(unittest.TestCase):
    def test_auto_evaluation_real_decoder_without_archive_or_button(self):
        core=LiveSetupCore()
        for packet,t in stream():
            core.ingest(packet,t,OWNER)
        self.assertIsNone(core.state().effect)
        for packet,t in raw_variant():
            core.ingest(packet,t,OWNER)
            if packet[6]==5 and t==31.:
                self.assertEqual(core.state().effect.status,"collecting")
                self.assertEqual(core.state().effect.baseline_laps,(2,3,4))
                self.assertIsNone(core.advice)
        state=core.state()
        self.assertEqual(state.effect.status,"observed",state.effect)
        self.assertEqual(state.effect.changes,(("on_throttle_diff",60,55),))
        self.assertEqual(state.effect.variant_laps,(7,8,9))
        self.assertEqual(state.effect.delta_ms,-500)
        self.assertEqual(state.advice.kind,"result")
        self.assertIn("полсекунды",state.advice.text)
        self.assertEqual(state.advice.support,(7,8,9))
        core.reset(OWNER[:3]+(2,),invalidate=True)
        self.assertIsNone(core.state())

    def test_rewind_after_setup_edit_preserves_baseline_but_not_old_result(self):
        core=LiveSetupCore()
        for packet,t in stream():
            core.ingest(packet,t,OWNER)
        for packet,t in raw_variant():
            core.ingest(packet,t,OWNER)
        previous=core.state()
        self.assertEqual(previous.effect.status,"observed")
        core.rewind(OWNER[:3]+(2,),52.)
        self.assertEqual(core.setup_id,previous.setup_id)
        self.assertGreater(core.completed,0)
        self.assertLess(core.completed,previous.completed)
        self.assertIsNone(core.advice)
        self.assertEqual(core.evaluation.effect.status,"collecting")
        self.assertEqual(core.evaluation.effect.baseline_laps,(2,3,4))
        self.assertIsNone(core.evaluation.effect.delta_ms)

    def test_traffic_elsewhere_does_not_hide_local_followup(self):
        a,b=targeted_series()
        r=evaluate_live(a,b,setup_id=b[0].setup_id,change_sequence=500,region=(150,250))
        self.assertEqual(r.status,"observed",r)
        self.assertEqual(r.local_counts,(3,0))
        self.assertIsNone(r.pace_status)
        self.assertIn("сбросов газа стало меньше",r.radio_text)
        # Removing the throttle sample, rather than observing a different
        # response, must never certify improvement.
        for x in (tuple(replace(l,samples=tuple(s for s in l.samples if s.bin_index!=4)) for l in b),
                  tuple(replace(l,traffic_bins=tuple((i,"unknown" if i==4 else state)
                               for i,state in l.traffic_bins)) for l in b),
                  tuple(replace(l,samples=tuple(replace(s,speed_kph=140) if s.bin_index==3 else s
                               for s in l.samples)) for l in b)):
            self.assertEqual(evaluate_live(a,x,setup_id=x[0].setup_id,change_sequence=500,
                                           region=(150,250)).status,"incomparable")

    def test_no_causal_claim_from_mismatched_conditions(self):
        a,b=as_live(trial(n=3)),as_live(trial(variant=True,n=3))
        for variant in (tuple(replace(l,fuel_start_kg=l.fuel_start_kg+5) for l in b),
                        tuple(replace(l,compound=17) for l in b),
                        tuple(replace(l,source="REPLAY") for l in b),
                        tuple(replace(l,session_uid="other") for l in b),
                        tuple(replace(l,conditions=None) for l in b),
                        tuple(replace(l,exclusions=("damage_or_unknown",)) for l in b),
                        tuple(replace(l,profile_id="other") for l in b)):
            self.assertEqual(evaluate_live(a,variant,setup_id=b[0].setup_id,
                                           change_sequence=500).status,"incomparable")
        self.assertEqual(evaluate_live(a,b,setup_id=b[0].setup_id,change_sequence=2000).status,"incomparable")
        # The archive gate cannot be bypassed with LIVE evidence.
        self.assertEqual(evaluate(ExperimentContext("p","R1","pace",True),a,b).status,"incomparable")

    def test_scope_multiple_changes_revert_no_baseline_and_expiry(self):
        a,b=as_live(trial(n=3)),as_live(trial(variant=True,n=3))
        tracker=LiveEvaluationTracker()
        tracker.change(a[0].setup_id,b[0].setup_id,a,5,500,100.)
        self.assertEqual(tracker.effect.status,"collecting")
        tracker.change(b[0].setup_id,"intermediate",a,5,501,100.1)
        self.assertEqual(tracker.baseline,a)
        self.assertEqual(tracker.effect.setup_id,"intermediate")
        tracker.change("intermediate",a[0].setup_id,a,5,502,100.2)
        self.assertIsNone(tracker.effect)
        tracker.change(a[0].setup_id,b[0].setup_id,a[:2],5,503,100.3)
        self.assertEqual(tracker.effect.status,"no_baseline")
        tracker.change(a[0].setup_id,b[0].setup_id,a,5,504,101.)
        tracker.expire(1001.)
        self.assertEqual(tracker.effect.status,"incomparable")

    def test_noise_and_wear_tradeoff(self):
        a=as_live(trial(n=3))
        b=as_live(trial(variant=True,n=3,delta=-20))
        self.assertEqual(evaluate_live(a,b,setup_id=b[0].setup_id,
                                      change_sequence=500).pace_status,"inconclusive")
        b=as_live(trial(variant=True,n=3,delta=-450))
        b=tuple(replace(l,conditions=replace(l.conditions,wear_end=tuple(v+1 for v in l.conditions.wear_start))) for l in b)
        r=evaluate_live(a,b,setup_id=b[0].setup_id,change_sequence=500)
        self.assertEqual((r.pace_status,r.wear_status),("observed_faster","worse"))
        self.assertIn("износ некоторых шин вырос",r.radio_text)


if __name__=="__main__":
    unittest.main()
