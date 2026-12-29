from dataclasses import replace
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from setup_recommendation_gate import (candidate_from_stint, GarageConfirmation,
                                       prepare, still_valid)
from setup_intelligence import analyze_recording
from setup_telemetry import FIELDS
from test_setup_diagnostics_095 import scenario
from test_setup_ab_experiment_095 import trial
from setup_wheel_rotation import RotationDetector, WheelFrame


def evidence(code="exit_throttle_lift", *, corroborated=True, near=False,
             other_zone=False, count=3):
    lap=scenario(code)
    laps=[]
    for i,l in enumerate(trial(n=3)):
        seq=l.start_sequence
        samples=tuple(replace(p,sequence=seq+10+j*10,control_sequence=seq+8+j*10,
            g_sequence=seq+9+j*10,motion_sequence=seq+7+j*10,
            damage_sequence=seq+6+j*10 if p.damage_sequence is not None else None)
            for j,p in enumerate(lap.samples))
        events=[]
        if code=="exit_throttle_lift" and corroborated and i<count:
            detector=RotationDetector()
            for j,ratio in enumerate((1.,1.,1.7,1.7,1.7,1.)):
                d=(645 if other_zone else 145)+j*2.5
                events.extend(detector.feed(WheelFrame(2.4+j*.05,seq+41+j,seq+40,seq+38,
                    d,175,.8,0,.12,(100*ratio,100,100,100))))
            assert any(e.code=="rear_rotation_excess" for e in events)
        bins=tuple((j,"near" if near and j==3 else state) for j,state in lap.traffic_bins)
        laps.append(replace(l,samples=samples,rotation_episodes=tuple(events),traffic_bins=bins))
    return analyze_recording(laps,profile_id="p",recording_id="fp").stints[0]


def live(c,**kw):
    values=dict(zip(FIELDS,(40,)*20))
    ctx=dict(zip(("packet_format","game_build","formula","game_mode","rule_set","equal_car",
                  "season_link","weekend_link","circuit_id"),c.weekend_key[2:]))
    ctx.update(session_uid="1111222233334444",player_index=0,session_type=3,
               session_link=5,spectating=0,network_game=0,parc_ferme_rules=1,
               schedule=(1,2,3,5,15),weather=c.weather,
               steering_assist=c.assists[0],braking_assist=c.assists[1])
    data=dict(weekend=ctx,player_team=c.weekend_key[1],setup=values,
              setup_metadata=dict(session_uid=ctx["session_uid"],player_index=0,
                                  engine_braking_percent=50,ballast=0),
              speed=0,driver_status=0,track=32,air=25)
    data.update(kw)
    return SimpleNamespace(status="LIVE",session_uid=ctx["session_uid"],player_car_index=0,
        generation=4,data=data,data_ages={k:0.05 for k in data})


class RecommendationGateTests(unittest.TestCase):
    def setUp(self):
        stint=evidence()
        self.c=candidate_from_stint(stint,0,"on_throttle_diff")
        self.assertIsNotNone(self.c)
        self.snap=live(self.c)
        self.confirm=GarageConfirmation("p",self.snap.session_uid,0,4,self.c.setup_id,
                  "on_throttle_diff","10","100","5","R1",True,True,100.)
        self.kw=dict(profile_id="p",received_at=100.,now=100.1,simulation=False,
                     source_verified=lambda c:True)

    def test_one_step_and_revalidation(self):
        p=prepare(self.c,self.confirm,self.snap,**self.kw)
        self.assertEqual((p.before,p.after),(40,35))
        self.assertTrue(still_valid(p,self.snap,**self.kw))
        self.assertFalse(still_valid(p,live(self.c,speed=4),**self.kw))
        self.assertFalse(still_valid(p,self.snap,**dict(self.kw,received_at=116.,now=116.)))
        self.assertFalse(still_valid(p,self.snap,**dict(self.kw,source_verified=lambda c:False)))

    def test_catalog_exact_context_and_unqualified_default(self):
        from setup_recommendation_gate import (MenuCapability, MENU_CONTEXT, prepare_catalog,
                                               VERIFIED_MENU_CATALOG)
        self.assertEqual(VERIFIED_MENU_CATALOG,())
        self.snap.data["weekend"]["parc_ferme_rules"]=0
        ctx=tuple(self.snap.data["weekend"][k] for k in MENU_CONTEXT)
        entry=MenuCapability(ctx,self.c.weekend_key[1],"R1",self.c.parameter,"10","100","5",
            "owner_garage_qa","synthetic test only","2026-12-29",True,True)
        kw=dict(self.kw,car_revision="R1")
        self.assertIsNone(prepare_catalog(self.c,self.snap,**kw))
        result=prepare_catalog(self.c,self.snap,**kw,catalog=(entry,))
        self.assertEqual((result.before,result.after),(40,35))
        for invalid in (replace(entry,wire_mapping_verified=False),replace(entry,garage_editable=False),
                        replace(entry,car_revision="other"),replace(entry,step="7"),replace(entry,source_ref=""),
                        replace(entry,minimum="40"),replace(entry,team_id=999)):
            self.assertIsNone(prepare_catalog(self.c,self.snap,**kw,catalog=(invalid,)))
        self.assertIsNone(prepare_catalog(self.c,self.snap,**kw,catalog=(entry,entry)))
        self.snap.data["weekend"]["parc_ferme_rules"]=1
        self.assertIsNone(prepare_catalog(self.c,self.snap,**kw,catalog=(entry,)))

    def test_all_20_synthetic_menu_grids_bounds_and_signed_values(self):
        from setup_recommendation_gate import _step,wire_value
        for parameter in FIELDS:
            with self.subTest(parameter=parameter):
                if parameter.endswith(("_camber","_toe")):
                    lo,hi,step,x="-5","5",".1",-2.
                elif parameter.endswith("_pressure") and parameter!="brake_pressure":
                    lo,hi,step,x="20","30",".1",23.
                else:
                    lo,hi,step,x="0","100","1",50
                c=replace(self.confirm,parameter=parameter,minimum=lo,maximum=hi,step=step)
                for direction in ("increase","decrease"):
                    pair=_step(x,c,direction)
                    self.assertIsNotNone(pair)
                    self.assertTrue(all(wire_value(parameter,v) for v in pair))
                self.assertIsNone(_step(float(lo),c,"decrease"))
                self.assertIsNone(_step(float(hi),c,"increase"))
                self.assertIsNone(_step(x+.013,c,"increase"))

    def test_permission_not_inferred_from_udp(self):
        for confirm in (replace(self.confirm,menu_available=False),
                        replace(self.confirm,comparable_conditions=False),
                        replace(self.confirm,generation=3),
                        replace(self.confirm,step="7"),
                        replace(self.confirm,minimum="40"),
                        replace(self.confirm,car_revision="")):
            self.assertIsNone(prepare(self.c,confirm,self.snap,**self.kw))
        self.assertIsNone(prepare(self.c,self.confirm,self.snap,**dict(self.kw,simulation=True)))
        self.assertIsNone(prepare(self.c,self.confirm,self.snap,**dict(self.kw,profile_id="other")))
        self.assertIsNone(prepare(self.c,self.confirm,self.snap,**dict(self.kw,now=101.)))
        self.assertIsNone(prepare(self.c,self.confirm,live(self.c,driver_status=4),**self.kw))
        self.assertIsNone(prepare(self.c,self.confirm,live(self.c,track=36),**self.kw))
        snap=live(self.c)
        snap.data["weekend"]["session_type"]=5
        self.assertIsNone(prepare(self.c,self.confirm,snap,**self.kw))
        snap=live(self.c)
        snap.data["setup"]["front_wing"]=41
        self.assertIsNone(prepare(self.c,self.confirm,snap,**self.kw))
        snap=live(self.c)
        snap.data_ages["speed"]=.6
        self.assertIsNone(prepare(self.c,self.confirm,snap,**self.kw))

    def test_only_independent_same_region_signal_authorizes_direction(self):
        self.assertIn("exit_throttle_lift",self.c.evidence_codes)
        self.assertIn("rear_rotation_excess_rl",self.c.evidence_codes)
        for kwargs in ({"corroborated":False},{"near":True},{"other_zone":True},{"count":2}):
            with self.subTest(kwargs=kwargs):
                stint=evidence(**kwargs)
                self.assertTrue(stint.report.diagnoses)
                self.assertFalse(any(candidate_from_stint(stint,i,"on_throttle_diff")
                    for i in range(len(stint.report.diagnoses))))
        for code in ("steering_response","loaded_steering_reversal"):
            stint=evidence(code)
            self.assertTrue(stint.report.diagnoses)
            self.assertTrue(all(h.direction=="inspect" for d in stint.report.diagnoses
                                for h in d.possible_tests))

    def test_gate_recomputes_and_rejects_removed_corroboration(self):
        original=evidence()
        counterfeit=replace(original,laps=tuple(replace(l,rotation_episodes=()) for l in original.laps))
        self.assertIsNone(candidate_from_stint(counterfeit,0,"on_throttle_diff"))
        counterfeit=replace(original,laps=tuple(replace(l,traffic_bins=()) for l in original.laps))
        self.assertIsNone(candidate_from_stint(counterfeit,0,"on_throttle_diff"))
        self.assertIsNone(prepare(replace(self.c,evidence_codes=()),self.confirm,self.snap,**self.kw))

    def test_radio_trial_explains_observed_signals_and_retains_evidence(self):
        from setup_recommendation_gate import trial_radio_payload
        p=prepare(self.c,self.confirm,self.snap,**self.kw)
        text,codes=trial_radio_payload(p)
        self.assertIn("сброс газа",text)
        self.assertIn("тридцать пять процентов",text)
        self.assertIn("exit_throttle_lift",codes)
        self.assertIn("rear_rotation_excess_rl",codes)
        self.assertIsNone(trial_radio_payload(replace(p,candidate=replace(self.c,evidence_codes=()))))
        self.assertIsNone(prepare(self.c,replace(self.confirm,step=".5"),self.snap,**self.kw))

    def test_inspection_not_direction(self):
        stint=evidence("brake_reapplication")
        self.assertIsNone(candidate_from_stint(stint,0,"brake_pressure"))
        self.assertIsNone(candidate_from_stint(stint,0,"front_wing"))


if __name__=="__main__":
    unittest.main()
