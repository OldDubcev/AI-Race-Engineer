"""D: measured localization, driver task, garage lifecycle and memory."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import struct
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"app"),str(ROOT/"ci")]
from setup_corner_phases import locate,related
from weekend_intelligence import selected_invitation,box_invitation,check_exit,DriverCheck,local_pace_gap
from production_live_090 import directed_practice
from live_setup_advisor import LiveSetupCore,decision_for,_deep_advice
from local_engineer_ai import engineering_reviews,Selection
from setup_recommendation_gate import menu_anchor,qualify_menu
from setup_telemetry import FIELDS
from weekend_intelligence import WeekendMemory
from test_setup_engineering_block_b_095 import collect
from test_setup_live_advisor_095 import OWNER,stream
from test_setup_recommendation_gate_095 import live
from test_setup_live_effect_095 import targeted_series,raw_variant
from setup_lab_model import practice_display


class RaceEngineerD(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.laps,cls.core=collect(direct="front_suspension")
        cls.state=cls.core.state()
        d=decision_for(cls.state)
        reviews=engineering_reviews(d.context["analysis_hypotheses"])
        cls.reviewed=_deep_advice(cls.state,Selection(assisted=True,
            analysis=next(r for r in reviews.values() if r.status=="directional_trial")),d)

    def snapshot(self):
        a=self.reviewed.selected_trial
        c=a.candidate
        snap=live(c,setup=dict(zip(FIELDS,self.laps[-1].conditions.setup_values)),
                  track=c.temperatures[0],air=c.temperatures[2])
        snap.session_uid=OWNER[1];snap.generation=OWNER[3]
        snap.data["weekend"].update(session_uid=OWNER[1],session_link=c.session_link,
                                      session_type=self.laps[-1].context[9])
        snap.data["setup_metadata"].update(session_uid=OWNER[1],
                    engine_braking_percent=c.auxiliary_setup[0],ballast=c.auxiliary_setup[1])
        return snap

    def test_measured_numbered_landmark_and_unknown_layout(self):
        ctx=dict(packet_format=2026,circuit_id=9,game_build=(25,1,27))
        where=locate(ctx,4378,(600,650),"turn_exit",1)
        self.assertIn("Поворот 1",where.text)
        self.assertIn("выход из поворота",where.text)
        self.assertEqual(locate(ctx,4378,(2350,2450),"cornering",2).corner,"6–7")
        for c,l,s,region in ((dict(ctx,game_build=(25,1,28)),4378,1,(600,650)),
                             (dict(ctx,circuit_id=10),4378,1,(600,650)),
                             (ctx,4380,1,(600,650)),(ctx,4378,2,(600,650)),
                             (ctx,4378,1,(700,800)),(ctx,4378,None,(600,650))):
            loc=locate(c,l,region,"turn_exit",s)
            self.assertIsNone(loc.corner)
            self.assertNotIn("метров",loc.text)
            self.assertEqual(loc.region,region)
        self.assertTrue(related((600,650),(650,700)))
        self.assertFalse(related((600,650),(800,850)))

    def test_ai_selected_experiment_box_then_exact_garage_value(self):
        snap=self.snapshot();state=self.reviewed
        now=state.updated_at
        param=state.selected_trial.parameter
        self.assertEqual(selected_invitation(state).parameter,param)
        kw=dict(received_at=now,now=now)
        anchor=menu_anchor(snap,profile_id=OWNER[0],simulation=False,**kw)
        scope=qualify_menu(snap,anchor=anchor,revision="synthetic",confirmed=True,
                           rows={param:("0","100","1")},profile_id=OWNER[0],simulation=False,**kw)
        self.assertIsNotNone(scope)
        # On track: actionable conditional directions, never an unverified value.
        snap.data.update(speed=180,driver_status=1,pit_status=0,fuel=state.stint_budget.fuel_kg)
        snap.data_ages.update(pit_status=.05,fuel=.05)
        result=directed_practice(state,snap,scope,OWNER[0],now)
        self.assertIn(":box:",result.ai_advice.code)
        self.assertIn("вернись в боксы",result.ai_advice.text)
        self.assertIn("три сопоставимых круга",result.ai_advice.text.lower())
        self.assertNotIn(":garage:",result.ai_advice.code)
        for status in ("pending","inspect","insufficient"):
            pending=replace(state,analysis_disposition=status,selected_trial=None,ai_advice=None)
            self.assertIsNone(directed_practice(pending,snap,scope,OWNER[0],now).ai_advice)
        self.assertIsNone(directed_practice(state,snap,scope,OWNER[0],now+200).ai_advice)
        snap.data.update(speed=0,driver_status=0)
        unknown=directed_practice(state,snap,None,OWNER[0],now)
        self.assertIn(":garage:debrief:",unknown.ai_advice.code)
        self.assertIn("не подтверждён",unknown.ai_advice.text)
        numeric=directed_practice(state,snap,scope,OWNER[0],now)
        self.assertIn(":garage:"+param+":",numeric.ai_advice.code)
        self.assertIn("было",numeric.ai_advice.text)
        self.assertLessEqual(len(numeric.ai_advice.text),400)
        self.assertNotIn("вернись",numeric.ai_advice.text)

    def test_resource_priority_does_not_allow_stale_or_unfunded_trial(self):
        snap=self.snapshot(); state=self.reviewed; now=state.updated_at
        self.assertTrue(state.stint_return_required)
        p=state.selected_trial.parameter
        anchor=menu_anchor(snap,profile_id=OWNER[0],simulation=False,received_at=now,now=now)
        scope=qualify_menu(snap,anchor=anchor,revision="synthetic",confirmed=True,
                           rows={p:("0","100","1")},profile_id=OWNER[0],simulation=False,
                           received_at=now,now=now)
        snap.data.update(speed=180,driver_status=1,pit_status=0,fuel=1.0)
        snap.data_ages.update(pit_status=.05,fuel=.05)
        mandatory=replace(state,stint_task=replace(state.stint_task,phase="fuel_box"))
        result=directed_practice(mandatory,snap,scope,OWNER[0],now)
        self.assertIn("practice_resource_box",result.advice.evidence)
        self.assertIsNone(result.ai_advice)
        self.assertFalse(result.selected_trial)
        snap.data_ages["fuel"]=1.0
        stale=directed_practice(mandatory,snap,scope,OWNER[0],now)
        self.assertIsNone(stale.ai_advice)
        self.assertIsNone(stale.advice)
        self.assertFalse(stale.selected_trial)

    def test_legacy_directional_edit_requires_repeatable_fuel_and_time(self):
        state=self.reviewed; now=state.updated_at; a=state.selected_trial
        snap=self.snapshot(); param=a.parameter
        anchor=menu_anchor(snap,profile_id=OWNER[0],simulation=False,received_at=now,now=now)
        scope=qualify_menu(snap,anchor=anchor,revision="synthetic",confirmed=True,
                           rows={param:("0","100","1")},profile_id=OWNER[0],simulation=False,
                           received_at=now,now=now)
        numeric=directed_practice(state,snap,scope,OWNER[0],now).ai_advice
        self.assertIn("На первом зачётном круге",numeric.text)
        self.assertIn("учти топливо на выезд",numeric.text)
        self.assertIn("Только один параметр",numeric.text)
        for candidate,left in ((replace(a.candidate,repeatable_fuel_kg=None),2000),
                               (a.candidate,60)):
            bad=replace(a,candidate=candidate)
            staged=replace(state,selected_trial=bad,ai_advice=numeric,trial_options=(bad,))
            snap.data["weekend"]["time_left_s"]=left
            result=directed_practice(staged,snap,scope,OWNER[0],now)
            self.assertFalse(result.ai_advice and ":garage:"+param+":" in result.ai_advice.code)

    def test_inlap_preserves_exact_decision_until_garage(self):
        _,core=collect(direct="front_suspension")
        before=core.state()
        self.assertTrue(before.trial_options)
        l=core.collector.laps[-1]
        core.collector.laps.append(replace(l,lap=l.lap+1,exclusions=("pit_or_non_flying","setup_missing_or_changed"),
                                          setup_id=None,start_sequence=l.end_sequence,end_sequence=l.end_sequence+10))
        core._completed_lap(before.updated_at+15)
        self.assertEqual(core.trial_options,before.trial_options)
        self.assertEqual(core.advice,before.advice)
        self.assertEqual(decision_for(core.state()).token,decision_for(before).token)

    def test_driver_check_requires_two_actual_clear_opportunities(self):
        a,b=targeted_series()
        check=DriverCheck(b[0].setup_id,(200,250),a[-1].lap,a[-1].end_sequence,4,(2,3))
        result=check_exit(check,b)
        self.assertIsNotNone(result)
        self.assertIn("0 из двух",result[0])
        bad=tuple(replace(l,traffic_bins=tuple((i,"near" if i==4 else v) for i,v in l.traffic_bins)) for l in b)
        self.assertIsNone(check_exit(check,bad))
        self.assertIsNone(check_exit(check,b[:1]))
        missing=tuple(replace(l,samples=tuple(s for s in l.samples if s.bin_index!=4)) for l in b)
        self.assertIsNone(check_exit(check,missing))

    def test_local_pace_is_measured_not_whole_lap_guess(self):
        a,b=self.laps[-2:]
        shifted=tuple(replace(p,game_seconds=p.game_seconds+(.3 if p.bin_index>=5 else 0)) for p in b.samples)
        result=local_pace_gap((a,replace(b,samples=shifted)))
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result[0],.3,places=4)
        from weekend_intelligence import local_pace_interval
        region=result[1];first=region[0]//50;last=region[1]//50-1
        interval=local_pace_interval(region,(result[-2],result[-1]))
        self.assertEqual(interval,(min(p.distance_m for l in result[-2:] for p in l.samples if p.bin_index==first),
                                   max(p.distance_m for l in result[-2:] for p in l.samples if p.bin_index==last)))
        self.assertLess(interval[1],region[1])
        self.assertIsNone(local_pace_gap((a,b)))
        near=replace(b,samples=shifted,traffic_bins=tuple((i,"near") for i,v in b.traffic_bins))
        self.assertIsNone(local_pace_gap((a,near)))
        descriptive=local_pace_gap((a,near),descriptive=True)
        self.assertIsNotNone(descriptive)
        self.assertAlmostEqual(descriptive[0],.3,places=4)
        self.assertIsNone(local_pace_gap((a,replace(near,setup_id="different")),descriptive=True))

    def test_memory_only_retained_source_and_same_weekend(self):
        m=WeekendMemory()
        ctx=dict(packet_format=2026,game_build=(25,1,27),formula=13,game_mode=7,rule_set=12,
                 equal_car=0,season_link=11,weekend_link=12,circuit_id=9,session_link=13,
                 spectating=0,session_type=1)
        m.bind("p",ctx,480)
        m.remember("u",ctx,"a","steering_response",(600,650),(2,3,4),source_end=100)
        m.remember("u",ctx,"a","exit_throttle_lift",(600,650),(3,4,5),source_end=200)
        m.rewind("u",13,{100})
        self.assertEqual([n.code for n in m.notes],["steering_response"])
        fp2=dict(ctx,session_link=14,session_type=2)
        m.bind("p",fp2,480)
        self.assertEqual(len(m.previous("next",fp2)),1)
        m.bind("p",dict(fp2,weekend_link=99),480)
        self.assertFalse(m.notes)

    def test_rewind_after_result_keeps_surviving_effect(self):
        core=LiveSetupCore()
        for packet,t in stream():
            core.ingest(packet,t,OWNER)
        for packet,t in raw_variant():
            core.ingest(packet,t,OWNER)
        effect=core.state().effect
        self.assertEqual(effect.status,"observed")
        core.rewind(OWNER[:3]+(2,),core.last_game+.1)
        self.assertEqual(core.evaluation.effect,effect)
        self.assertIsNone(core.advice)

    def test_final_practice_briefing_without_archive_button(self):
        core=LiveSetupCore()
        for raw,t in stream(stage=3,laps=4,neutral=True):
            packet=bytearray(raw)
            if packet[6]==1:
                struct.pack_into("<H",packet,38,120)
            core.ingest(bytes(packet),t,OWNER)
        state=core.state()
        self.assertTrue(state.briefing)
        self.assertIn("Перед квалификацией",state.briefing)
        self.assertIn(state.briefing,practice_display(state)[2])
        self.assertTrue(core.briefing_sent)
        self.assertIn("не подтверждено",state.briefing)


if __name__=="__main__":
    unittest.main()
