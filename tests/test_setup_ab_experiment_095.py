from dataclasses import replace
import unittest

from test_setup_run_evidence_095 import CTX, UID, OWNER, fixture
from setup_run_evidence import LapConditions, RunEvidenceCollector, LapEvidence
from setup_telemetry import FIELDS, configuration_id
from setup_ab_experiment import ExperimentContext, evaluate, recompute_owned

C=ExperimentContext("p","driver-confirmed revision A","balanced",True)


def trial(*, variant=False, n=5, delta=-450):
    values=(40,)*20
    if variant:
        values=(41,)+values[1:]
    start=1000 if variant else 10
    result=[]
    for i in range(n):
        seq=start+100*i
        wear=(5.+i,)*4
        conditions=LapConditions(values,7,(32,25,0,0),1000,wear,
            tuple(v+.5 for v in wear),15-i-.8,(seq,)*5,(seq+100,)*5,
            (31,32,24,25),(50,0))
        result.append(LapEvidence("fp","p",UID,0,seq,seq+100,
            10+i if variant else 2+i,80000+i*30+(delta if variant else 0),
            configuration_id(dict(zip(FIELDS,values))),CTX,0,16,15-i,3+i,
            max(wear),.99,(),(),conditions=conditions))
    return tuple(result)


def mutate(laps, **kw):
    return tuple(replace(l,conditions=replace(l.conditions,**kw)) for l in laps)


class ABTests(unittest.TestCase):
    def test_observed_result_and_tradeoff(self):
        a,b=trial(),trial(variant=True)
        r=evaluate(C,a,b)
        self.assertEqual(r.status,"descriptive")
        self.assertEqual(r.pace_status,"observed_faster")
        self.assertEqual(r.median_delta_ms,-450)
        self.assertEqual(r.changes,(("front_wing",40,41),))
        self.assertEqual(r.baseline_wear_pp,(.5,)*4)
        self.assertEqual(len(r.evidence_sources),10)
        b=tuple(replace(l,conditions=replace(l.conditions,wear_end=tuple(v+1 for v in l.conditions.wear_start))) for l in b)
        r=evaluate(C,a,b)
        self.assertEqual((r.status,r.wear_status),("tradeoff","worse"))
        self.assertEqual(evaluate(C,a,trial(variant=True,delta=450)).pace_status,"observed_slower")

    def test_noise_and_single_fast_lap(self):
        a,b=trial(),trial(variant=True,delta=-20)
        self.assertEqual(evaluate(C,a,b).pace_status,"inconclusive")
        b=(replace(b[0],lap_time_ms=75000),)+b[1:]
        self.assertEqual(evaluate(C,a,b).pace_status,"inconclusive")
        self.assertIsNone(evaluate(C,trial(n=3),trial(n=3,variant=True)).consistency_status)

    def test_conditions_and_trial_gates(self):
        a,b=trial(),trial(variant=True)
        self.assertEqual(evaluate(C,a[:2],b[:2]).status,"insufficient")
        self.assertEqual(evaluate(replace(C,conditions_confirmed=False),a,b).status,"insufficient")
        cases=[
            tuple(replace(l,fuel_start_kg=l.fuel_start_kg+2) for l in b),
            tuple(replace(l,compound=17) for l in b),
            tuple(replace(l,weather=1) for l in b),
            tuple(replace(l,conditions=None) for l in b),
            tuple(replace(l,exclusions=("flashback",)) for l in b),
            mutate(b,team_id=8),
            mutate(b,environment=(32,25,1,0)),
            mutate(b,temperature_range=(31,35,24,25)),
            mutate(b,auxiliary_setup=(55,0)),
            mutate(b,setup_values=(1,)*20),
            (b[0],b[2],b[1],*b[3:]),
        ]
        for case in cases:
            with self.subTest(case=case[0]):
                self.assertEqual(evaluate(C,a,case).status,"incomparable")
        with self.assertRaises(ValueError):
            evaluate(C,a,tuple(replace(l,profile_id="other") for l in b))

    def test_optional_metrics_and_cross_recording(self):
        a,b=trial(),trial(variant=True)
        b=mutate(b,wear_end=None,fuel_end=None)
        r=evaluate(C,a,b)
        self.assertIsNone(r.variant_wear_pp)
        self.assertIsNone(r.variant_fuel_kg)
        b=tuple(replace(l,recording_id="fp2") for l in b)
        self.assertEqual(evaluate(C,a,b).status,"insufficient")
        self.assertEqual(evaluate(replace(C,cross_session_confirmed=True),a,b).status,"descriptive")
        b=tuple(replace(l,context=CTX[:6]+(None,)+CTX[7:]) for l in b)
        self.assertEqual(evaluate(replace(C,cross_session_confirmed=True),a,b).status,"incomparable")

    def test_recomputable_owner_receipt(self):
        a,b=trial(),trial(variant=True)
        expected=evaluate(C,a,b)
        self.assertEqual(recompute_owned(expected.recipe,authorize=lambda p,r: p=="p" and r=="fp",
            read_laps=lambda p,r:a+b),expected)
        with self.assertRaises(PermissionError):
            recompute_owned(expected.recipe,authorize=lambda p,r:False,read_laps=lambda p,r:a+b)
        with self.assertRaises(ValueError):
            recompute_owned(expected.recipe,authorize=lambda p,r:True,read_laps=lambda p,r:a)
        calls=[]
        def revoke(p,r):
            calls.append(r)
            return len(calls)==1
        with self.assertRaises(PermissionError):
            recompute_owned(expected.recipe,authorize=revoke,read_laps=lambda p,r:a+b)

    def test_collector_observed_metadata(self):
        rows=fixture()
        updated=[]
        for row in rows:
            if row.packet_id==1:
                row=replace(row,environment=(32,25,0,0))
            if row.packet_id==10:
                f=row.facts[-1]
                row=replace(row,facts=row.facts+tuple(replace(f,channel="tyre_wear_"+w) for w in ("rl","rr","fl","fr")))
            # Existing fixture's Motion Ex packet becomes a team observation;
            # high-rate rotation is not needed for this metadata test.
            if row.packet_id==13:
                row=replace(row,packet_id=4,team_id=7,facts=())
            updated.append(row)
        c=RunEvidenceCollector(**OWNER)
        laps=c.feed(updated)
        self.assertTrue(laps[1].eligible)
        self.assertEqual(laps[1].conditions.environment,(32,25,0,0))
        self.assertEqual(laps[1].conditions.wear_start,(8.,)*4)
        self.assertEqual(laps[1].conditions.team_id,7)
        self.assertEqual(laps[1].conditions.setup_values,(40,)*20)


if __name__=="__main__":
    unittest.main()
