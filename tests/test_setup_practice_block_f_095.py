"""F: pilot-facing location and semantic radio regression."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from engineer_conversation import normalize_radio_speech
from live_setup_advisor import (LiveSetupAdvice, LiveSetupCore, _driver_identity,
                                _driver_rank, _check_already_requested)
from local_engineer_ai import CHECK_TEXT
from setup_corner_phases import TrackLocation, TrackObservation, locate, locate_laps
from setup_run_evidence import SensorBlock
from setup_traffic import CLEAR, UNKNOWN
from test_setup_corner_phases_095 import measured
from test_setup_diagnostics_095 import series
from test_setup_track_intelligence_095 import context


def bahrain():
    # Measured compatible timing geometry from Candidate 39 FP3.
    # No original packet, participant data or driving measurements are included.
    return context(3, length=5408, splits=(1799.47265625,4001.11181640625))


def observations(pairs, laps=(1,2)):
    return tuple(TrackObservation(lap,x,140.,.3,.9,.1,.7,s)
                 for lap in laps for x,s in pairs)


class PracticeBlockF095Tests(unittest.TestCase):
    def test_sector_boundary_requires_actual_support_and_compatible_layout(self):
        ctx=bahrain()
        r=(1750,1850)
        obs=observations(((1770,1),(1820,2)))
        loc=locate(ctx,5408,r,"cornering",None,observations=obs,sector_span=(1,2))
        self.assertEqual(loc.corner,"5")
        self.assertEqual(loc.sector_span,(1,2))
        self.assertIn("Район поворота 5, граница секторов 1 и 2",loc.text)
        self.assertEqual(dict(loc.measured)["laps"],2)
        for missing in ((),observations(((1770,1),)),observations(((1770,2),(1820,1)))):
            negative=locate(ctx,5408,r,"cornering",None,observations=missing,sector_span=(1,2))
            self.assertFalse(negative.identified)
            self.assertIn("номер поворота не подтверждён",negative.text)
        wrong=locate({**ctx,"game_build":(26,1,0)},5408,r,"cornering",None,
                     "левый",observations=obs,sector_span=(1,2))
        self.assertFalse(wrong.identified)
        self.assertNotIn("левый",wrong.text.lower())

    def test_sector_from_owned_timing_and_conflicting_measurement(self):
        ctx=bahrain(); base=measured()
        key=list(base.context); key[0]=2026;key[1]=(25,1,27);key[10]=3
        def bound(lap, conflict=False):
            samples=[]
            for i,x in enumerate((1720,1770,1820,1870,1920,1970)):
                p=lap.samples[i]
                samples.append(replace(p,distance_m=x,bin_index=int(x//50),
                    sensor_blocks=(SensorBlock(2,p.sequence,p.game_seconds,(("sector",2.),)),)
                    if conflict else ()))
            return replace(lap,context=tuple(key),track_length_m=5408,
                           sector_starts_m=ctx["sector_starts_m"],samples=tuple(samples))
        laps=[bound(l) for l in series(base,2)]
        loc=locate_laps(ctx,5408,(1750,1850),"cornering",None,laps)
        self.assertEqual((loc.corner,loc.sector_span),("5",(1,2)))
        bad=locate_laps(ctx,5408,(1750,1850),"cornering",None,[laps[0],bound(series(base,2)[1],True)])
        self.assertFalse(bad.identified)

    def test_bahrain_recorded_radio_window_anchors_exit_without_guessing(self):
        ctx=bahrain()
        obs=observations(((2755,2),(2805,2),(2855,2),(2905,2)))
        loc=locate(ctx,5408,(2750,2950),"exit_acceleration",2,observations=obs)
        self.assertEqual(loc.segment,"Выход из поворота 10 и разгон после него")
        self.assertIn("сектор 2",loc.text)
        # Neither nearest-turn assignment nor single-lap interpolation.
        for data in ((),observations(((2805,2),(2855,2))),observations(((2755,2),(2805,2)),laps=(1,))):
            unknown=locate(ctx,5408,(2750,2950),"exit_acceleration",2,"левый",observations=data)
            self.assertFalse(unknown.identified)
            self.assertNotIn("левый",unknown.text.lower())
        loc=locate(ctx,5408,(3350,3550),"approach_braking",2)
        self.assertEqual(loc.corner,"11")
        self.assertIn("Торможение перед поворотом 4",locate(ctx,5408,(1350,1400),"approach_braking",1).text)

    def test_game_wrapped_start_finish_and_fallback(self):
        ctx=context(31); length=ctx["track_length_m"]
        self.assertEqual(locate(ctx,length,(100,150),"cornering",1).segment,
                         "Между поворотами 17 и 1")
        # Las Vegas wraps its final numbered span over the timing line.
        # All real game gaps should remain addressable, not reject the map.
        from setup_corner_phases import TRACK_CATALOGUE
        for circuit,p in TRACK_CATALOGUE.items():
            if p[5]!="game":continue
            ctx=context(circuit)
            for left,right in zip(p[6],p[6][1:]):
                if left[2]>left[1] and right[1]-left[2]>100:
                    a=int(left[2]+10); b=a+20
                    sector=1 if a<p[3] else 2 if a<p[4] else 3
                    if b< (p[3] if sector==1 else p[4] if sector==2 else p[1]):
                        loc=locate(ctx,p[1],(a,b),"cornering",sector)
                        self.assertTrue(loc.identified,(circuit,left,right,loc))
        loc=TrackLocation((100,150),1,"cornering",direction="правый")
        self.assertIn("номер поворота не подтверждён",loc.text)
        self.assertNotIn("правый",loc.text.lower())
        self.assertNotIn("метр",loc.text)

    def test_semantic_dedup_refinement_and_other_corner(self):
        core=LiveSetupCore()
        core.collector=SimpleNamespace(laps=[SimpleNamespace(end_sequence=90)])
        def mark(region,corner,rank):
            loc=TrackLocation(region,2,"turn_exit",corner=corner)
            return _driver_identity("setup",(), "exit_throttle_lift",region,loc,rank)
        k,s=mark((2750,2800),"10",0)
        core._remember_observation(k,s)
        self.assertTrue(core._already_seen(*mark((2800,2850),"10",0)))
        self.assertTrue(core._already_seen(*mark((3100,3150),"10",0)))
        self.assertFalse(core._already_seen(*mark((2750,2800),"10",1)))
        core._remember_observation(*mark((2750,2800),"10",1))
        self.assertTrue(core._already_seen(*mark((2750,2800),"10",0)))
        self.assertFalse(core._already_seen(*mark((2750,2800),"10",2)))
        core._remember_observation(*mark((2750,2800),"10",2))
        self.assertTrue(core._already_seen(*mark((2750,2800),"10",2)))
        self.assertFalse(core._already_seen(*mark((3400,3450),"11",0)))
        self.assertFalse(core._already_seen(*mark((2800,2850),"11",0)))
        advice=LiveSetupAdvice(("o",),"setup",3,1.,"observation","progress:2:driving_exit_throttle_lift",
            (2750,2800),(1,2),"Повтори выход.",(),measured_events=((1,1.,1.,(),CLEAR),),
            location=TrackLocation((2750,2800),2,"turn_exit",corner="10"))
        refreshed=replace(advice,code="progress:3:driving_exit_throttle_lift",region_m=(2800,2850))
        self.assertEqual(advice.key,refreshed.key)
        self.assertNotEqual(advice.key,replace(advice,code="exit_throttle_lift").key)
        self.assertEqual(_driver_rank(replace(advice,measured_events=((1,1.,1.,(),UNKNOWN),))),0)

    def test_material_metric_changes_not_display_rounding_or_new_lap(self):
        core=LiveSetupCore()
        core.collector=SimpleNamespace(laps=[SimpleNamespace(end_sequence=90)])
        k=("setup",(),"fuel",())
        core._remember_observation(k,("metric","fuel",1.31))
        self.assertTrue(core._already_seen(k,("metric","fuel",1.34)))
        self.assertFalse(core._already_seen(k,("metric","fuel",1.43)))
        p=("setup",(),"pace",())
        core._remember_observation(p,("metric","pace",False,92.86,.27))
        self.assertTrue(core._already_seen(p,("metric","pace",False,92.9,.31)))
        self.assertFalse(core._already_seen(p,("metric","pace",True,92.86,.27)))
        self.assertFalse(core._already_seen(p,("metric","pace",False,93.13,.27)))

    def test_action_not_repeat_and_speech_case_and_units(self):
        advice=SimpleNamespace(text="Повтори траекторию и скорость входа.")
        self.assertTrue(_check_already_requested(advice,"repeat_line"))
        self.assertFalse(_check_already_requested(advice,"smooth_steering"))
        self.assertFalse(_check_already_requested(SimpleNamespace(text="Средний износ — 2.2 процента за круг."),"observe_wear"))
        self.assertTrue(_check_already_requested(SimpleNamespace(text=CHECK_TEXT["observe_wear"]),"observe_wear"))
        self.assertNotIn("следующей серии",str(CHECK_TEXT))
        cases=[
            ("Связка поворотов 6–8, граница секторов 1 и 2.","с шестого по восьмой, граница секторов первого и второго"),
            ("Между поворотами 1 и 3. Перед поворотом 3.","между первым и третьим поворотами. перед третьим поворотом"),
            ("В FP3, Q1: 130R, Лесмо-1.","в третьей практике, первая часть квалификации: сто тридцать эр, лесмо первый"),
            ("На 1.25 секунды.","на одну целую двадцать пять сотых секунды"),
            ("+10%, 1500 метров.","плюс десять процентов, одна тысяча пятьсот метров"),
        ]
        for raw,expected in cases:
            with self.subTest(raw=raw):
                spoken=normalize_radio_speech(raw)
                self.assertIn(expected,spoken.lower())
                self.assertIsNone(re.search(r"\d",spoken))
                self.assertEqual(spoken,normalize_radio_speech(spoken))


if __name__=="__main__":
    unittest.main()
