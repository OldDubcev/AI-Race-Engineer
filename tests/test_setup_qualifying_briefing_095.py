"""E: no fabricated qualifying estimate, stale/offline or other-weekend brief."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

from setup_qualifying_briefing import build_briefing,target_stage
from setup_intelligence import analyze_recording,compare_stints
from setup_telemetry import FIELDS
from weekend_engineering import WeekendView
from test_setup_ab_experiment_095 import trial
from test_setup_run_evidence_095 import CTX,UID


def view(lap=None,*,stage=5,schedule=(1,2,3,5,15)):
    lap=lap or trial()[0]
    c=lap.conditions
    key=(lap.profile_id,c.team_id)+tuple(lap.context[i] for i in (0,1,2,3,4,5,6,7,10))
    ctx={"session_type":stage,"schedule":schedule,"session_link":50,"weather":0,
         "network_game":0,"spectating":0,"steering_assist":0,"braking_assist":0}
    setup=dict(zip(FIELDS,c.setup_values))
    meta={"engine_braking_percent":c.auxiliary_setup[0],"ballast":c.auxiliary_setup[1]}
    return WeekendView(lap.profile_id,"qual",lap.player_index,1,ctx,key,"Q","standard",
                       None,"restriction_risk",(),setup,meta)


def report(laps=None):
    return analyze_recording(laps or trial()+trial(variant=True),profile_id="p",recording_id="fp")


class BriefingTests(unittest.TestCase):
    def test_prequal_standard_and_sprint_gates(self):
        self.assertEqual(target_stage(view(stage=3)),5)
        self.assertEqual(target_stage(view()),5)
        self.assertIsNone(target_stage(view(stage=2)))
        self.assertIsNone(target_stage(view(stage=6,schedule=(1,2,3,5,6,7,15))))
        sprint=(1,10,11,12,16,5,15)
        self.assertEqual(target_stage(view(stage=1,schedule=sprint)),10)
        self.assertEqual(target_stage(view(stage=10,schedule=sprint)),10)
        self.assertEqual(target_stage(view(stage=5,schedule=sprint)),5)
        self.assertIsNone(target_stage(view(stage=16,schedule=sprint)))
        self.assertIsNone(target_stage(view(stage=1,schedule=(1,10,10,15))))
        self.assertIsNone(target_stage(replace(view(),key=None)))
        self.assertIsNone(target_stage(replace(view(),context={**view().context,"network_game":1})))

    def test_matched_current_setup_and_explicit_experiment(self):
        r=report()
        a=build_briefing(view(),(r,))
        self.assertEqual(a.status,"evidence")
        self.assertIn("1 серий, 5 кругов",a.text)
        self.assertIn("эксперимент не выбран",a.text)
        experiment=compare_stints(r,0,1,count=3,car_revision="R1",objective="pace",confirmed=True)
        unconfirmed=build_briefing(view(),(r,),experiment=experiment)
        self.assertIn("подтвердите",unconfirmed.text)
        self.assertNotIn("преимущество наблюдалось",unconfirmed.text)
        confirmed=build_briefing(view(),(r,),experiment=experiment,revision_confirmed=True)
        self.assertIn("серии A",confirmed.text)
        self.assertIn("серии B",confirmed.text)
        self.assertIn("−0.450",confirmed.text.replace("-", "−"))
        self.assertIn("не команда менять сетап",confirmed.text)
        self.assertIn("Parc Fermé",confirmed.text)
        variant=build_briefing(view(trial(variant=True)[0]),(r,),experiment=experiment,revision_confirmed=True)
        self.assertIn("соответствуют серии B",variant.text)

    def test_wrong_owner_weekend_setup_aux_assists_or_future_rejected(self):
        r=report()
        v=view()
        wrong=(replace(v,key=("other",)+v.key[1:]),replace(v,profile_id="other"),
               replace(v,key=v.key[:-1]+(99,)),replace(v,setup={**v.setup,"front_wing":99}),
               replace(v,setup_metadata={**v.setup_metadata,"ballast":5}),
               replace(v,context={**v.context,"steering_assist":1}))
        for item in wrong:
            self.assertEqual(build_briefing(item,(r,)).status,"insufficient")
        # Practice from a later occurrence cannot backfill a sprint qualification.
        self.assertEqual(build_briefing(view(stage=10,schedule=(1,10,16,2,5,15)),(r,)).status,"insufficient")
        self.assertEqual(build_briefing(v,(),experiment=compare_stints(r,0,1,count=3,car_revision="R1",objective="pace",confirmed=True),
                         revision_confirmed=True).status,"insufficient")

    def test_unavailable_and_inconclusive(self):
        v=view()
        for item in (None,replace(v,setup=None),replace(v,key=None)):
            self.assertEqual(build_briefing(item,(report(),)).status,"unavailable")
        self.assertEqual(build_briefing(v,(report(),),simulation=True).status,"unavailable")
        r=report(trial()+trial(variant=True,delta=-20))
        ex=compare_stints(r,0,1,count=3,car_revision="R1",objective="pace",confirmed=True)
        b=build_briefing(v,(r,),experiment=ex,revision_confirmed=True)
        self.assertIn("Однозначного выбора",b.text)
        self.assertNotIn("преимущество наблюдалось",b.text)
        self.assertIn("Погода отличается",build_briefing(replace(v,context={**v.context,"weather":1}),(r,)).text)

    def test_host_live_generation_and_record_revocation(self):
        from ui.setup_lab_screen import SetupLabHost
        host=SetupLabHost.__new__(SetupLabHost)
        host.closed=False
        host.profile="p"
        host.store=SimpleNamespace(active=lambda:SimpleNamespace(profile_id="p"))
        snap=object()
        provider=[(object(),snap,time.monotonic(),False)]
        host.live_provider=lambda:provider[0]
        r=report()
        sources={"fp":(("fp","p",Path("fp.sqlite"),UID,2026,0),r)}
        host.verified_experiment_sources=lambda:sources
        current=view()
        with patch("ui.setup_lab_screen.from_live_weekend",return_value=current) as live:
            brief,token=host.qualifying_briefing()
            self.assertEqual(brief.status,"evidence")
            self.assertEqual(host.briefing_inputs()[2],token)
            live.return_value=replace(current,generation=2)
            self.assertNotEqual(host.briefing_inputs()[2],token)
            live.return_value=current
            sources.clear()
            self.assertNotEqual(host.briefing_inputs()[2],token)
            provider[0]=(provider[0][0],snap,time.monotonic(),True)
            self.assertIsNone(host.briefing_inputs()[2])
            provider[0]=(provider[0][0],snap,time.monotonic()-2,False)
            self.assertIsNone(host.briefing_inputs()[2])


if __name__=="__main__":
    unittest.main()
