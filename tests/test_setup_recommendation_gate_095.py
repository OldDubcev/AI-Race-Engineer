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


def evidence(code="exit_throttle_lift"):
    lap=scenario(code)
    laps=[]
    for l in trial(n=3):
        n=l.start_sequence-lap.start_sequence
        samples=tuple(replace(p,sequence=p.sequence+n,control_sequence=p.control_sequence+n,
            g_sequence=p.g_sequence+n,motion_sequence=p.motion_sequence+n,
            damage_sequence=p.damage_sequence+n if p.damage_sequence is not None else None)
            for p in lap.samples)
        laps.append(replace(l,samples=samples))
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

    def test_inspection_not_direction(self):
        stint=evidence("brake_reapplication")
        self.assertIsNone(candidate_from_stint(stint,0,"brake_pressure"))
        self.assertIsNone(candidate_from_stint(stint,0,"front_wing"))


if __name__=="__main__":
    unittest.main()
