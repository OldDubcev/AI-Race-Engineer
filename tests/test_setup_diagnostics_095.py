from dataclasses import replace
from pathlib import Path
import sys
import struct
import unittest
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from setup_diagnostics import observe_lap, diagnose_run, diagnose_recording
from setup_knowledge import CONTROLS
from setup_telemetry import FIELDS
from test_setup_corner_phases_095 import measured
from verified_facts import from_replay_observation, from_live_snapshot
from live_protocol_090 import decode_packet


def scenario(code):
    lap=measured()
    points=list(lap.samples)
    if code=="steering_response":
        points[1]=replace(points[1],speed_kph=152,brake=.05,throttle=.3,steer=.12,lateral_g=1.55)
        points[2]=replace(points[2],speed_kph=150,brake=.05,throttle=.3,steer=.30,lateral_g=1.45)
    elif code=="loaded_steering_reversal":
        points[2]=replace(points[2],steer=-.32)
    elif code=="exit_throttle_lift":
        points[4]=replace(points[4],throttle=.4,speed_kph=174)
    elif code=="brake_reapplication":
        points[3]=replace(points[3],brake=.5,throttle=.1)
    elif code=="vertical_load_change":
        points[1]=replace(points[1],vertical_g=1.)
        points[2]=replace(points[2],vertical_g=2.5)
    elif code=="tyre_surface_rear_left":
        points[2]=replace(points[2],tyre_surface_c=(110.,90.,95.,94.))
    elif code=="tyre_wear_front_right":
        points[2]=replace(points[2],tyre_wear_pct=(8.,8.,6.,14.),
                          damage_sequence=points[2].sequence-2)
    else:
        raise ValueError(code)
    return replace(lap,samples=tuple(points))


def series(base, count=3):
    result=[]
    for i in range(count):
        n=i*(base.end_sequence-base.start_sequence)
        def shift(p):
            return replace(p,sequence=p.sequence+n,control_sequence=p.control_sequence+n,
                g_sequence=p.g_sequence+n,motion_sequence=p.motion_sequence+n,
                damage_sequence=p.damage_sequence+n if p.damage_sequence is not None else None)
        result.append(replace(base,lap=base.lap+i,start_sequence=base.start_sequence+n,
                     end_sequence=base.end_sequence+n,samples=tuple(shift(p) for p in base.samples)))
    return result


class SetupDiagnostics095Tests(unittest.TestCase):
    def test_all_twenty_controls_and_no_numeric_limits(self):
        self.assertEqual(set(CONTROLS),set(FIELDS))
        self.assertTrue(all(c.influence and c.tradeoff for c in CONTROLS.values()))
        self.assertNotIn("engine_braking",CONTROLS)

    def test_seven_measured_symptom_types_with_repeated_hypotheses(self):
        for code in ("steering_response","loaded_steering_reversal","exit_throttle_lift",
                     "brake_reapplication","vertical_load_change","tyre_surface_rear_left",
                     "tyre_wear_front_right"):
            with self.subTest(code=code):
                lap=scenario(code)
                obs=next(s for s in observe_lap(lap) if s.code==code)
                self.assertTrue(obs.metrics)
                self.assertTrue(obs.sequences)
                report=diagnose_run(series(lap))
                item=next(d for d in report.diagnoses if d.code==code)
                self.assertEqual(item.status,"hypothesis_only")
                self.assertEqual(len(item.evidence),3)
                self.assertTrue(item.alternatives)
                self.assertTrue(1<=len(item.possible_tests)<=2)
                self.assertTrue(all(t.parameter in CONTROLS and t.tradeoff
                                 for t in item.possible_tests))

    def test_no_invented_symptom_on_normal_or_missing_data(self):
        self.assertEqual(observe_lap(measured()),())
        lap=scenario("tyre_surface_rear_left")
        samples=list(lap.samples)
        samples[2]=replace(samples[2],tyre_surface_c=None)
        self.assertEqual(observe_lap(replace(lap,samples=tuple(samples))),())
        lap=scenario("vertical_load_change")
        points=list(lap.samples)
        points[2]=replace(points[2],g_sequence=lap.end_sequence+1)
        self.assertFalse(any(s.code=="vertical_load_change" for s in observe_lap(replace(lap,samples=tuple(points)))))

    def test_lift_into_following_opposite_turn_not_exit_traction(self):
        # Synthetic two-corner combination reproduces the phase ambiguity
        # found in the private FP1; it is not a raw user-recording fixture.
        lap=measured()
        values=((155,.30,0.,-.42,-1.5),(160,1.,0.,-.43,-1.4),
                (178,1.,0.,.01,.05),(161,0.,.02,.38,1.3),
                (147,1.,0.,.43,1.4),(179,1.,0.,.01,.05))
        samples=tuple(replace(p,speed_kph=v[0],throttle=v[1],brake=v[2],steer=v[3],lateral_g=v[4])
                      for p,v in zip(lap.samples,values))
        result=observe_lap(replace(lap,samples=samples))
        self.assertFalse(any(e.code=="exit_throttle_lift" and e.bin_index==3 for e in result))
        # A genuine isolated same-corner exit-lift remains detectable.
        self.assertTrue(any(e.code=="exit_throttle_lift" for e in observe_lap(scenario("exit_throttle_lift"))))

    def test_no_advice_for_single_lap_traffic_race_wet_or_changed_setup(self):
        laps=series(scenario("exit_throttle_lift"))
        self.assertEqual(diagnose_run(laps[:2]).diagnoses,())
        race=[replace(l,exclusions=("practice_context_unknown","traffic_or_unknown")) for l in laps]
        self.assertTrue(observe_lap(race[0])[0].excluded_reasons)
        self.assertEqual(diagnose_run(race).status,"insufficient_comparable_laps")
        wet=[replace(l,weather=4) for l in laps]
        self.assertEqual(diagnose_run(wet).status,"weather_unvalidated")
        with self.assertRaises(ValueError):
            diagnose_run([*laps[:2],replace(laps[2],setup_id="changed")])
        with self.assertRaises(ValueError):
            diagnose_run([*laps[:2],replace(laps[2],profile_id="other")])

    def test_recording_splits_setup_changes_even_if_laps_are_consecutive(self):
        laps=series(scenario("exit_throttle_lift"),count=6)
        laps=[*laps[:3],*(replace(l,setup_id="changed") for l in laps[3:])]
        reports=diagnose_recording(laps)
        self.assertEqual(len(reports),2)
        self.assertTrue(all(len(r.diagnoses)==1 for r in reports))
        self.assertEqual(diagnose_recording([replace(l,exclusions=("race",)) for l in laps]),())
        with self.assertRaises(ValueError):
            diagnose_recording([*laps[:5],replace(laps[5],profile_id="other")])

    def test_adjacent_thermal_bins_bounded_to_one_region(self):
        lap=measured()
        points=tuple(replace(p,tyre_surface_c=(110.,90.,95.,94.)) for p in lap.samples)
        report=diagnose_run(series(replace(lap,samples=points)))
        thermal=[d for d in report.diagnoses if d.code=="tyre_surface_rear_left"]
        self.assertEqual(len(thermal),1)
        self.assertEqual((thermal[0].first_bin,thermal[0].last_bin),(0,5))
        self.assertEqual(thermal[0].possible_tests[0].direction,"inspect")

    def test_many_tyre_regions_do_not_hide_braking_family(self):
        lap=scenario("brake_reapplication")
        original=lap.samples
        points=[]
        for i in range(24):
            p=original[0]
            points.append(replace(p,bin_index=i,distance_m=i*50.,game_seconds=i*.8,
                sequence=lap.start_sequence+5+i,control_sequence=lap.start_sequence+3+i,
                g_sequence=lap.start_sequence+4+i,motion_sequence=lap.start_sequence+2+i,
                steer=.01,lateral_g=.05,brake=0,throttle=.8,
                tyre_surface_c=(110.,90.,95.,94.) if i%2==0 else None))
        for i,p in enumerate(original,24):
            points.append(replace(p,bin_index=i,distance_m=i*50.,game_seconds=i*.8,
                sequence=lap.start_sequence+5+i,control_sequence=lap.start_sequence+3+i,
                g_sequence=lap.start_sequence+4+i,motion_sequence=lap.start_sequence+2+i))
        report=diagnose_run(series(replace(lap,samples=tuple(points))))
        self.assertEqual(len(report.diagnoses),8)
        self.assertGreater(report.additional_regions,0)
        self.assertIn("brake_reapplication",{d.code for d in report.diagnoses})

    def test_exact_car_telemetry_player_wheel_slot(self):
        raw=bytearray(1448)
        raw[:2]=b"\xea\x07"
        raw[5:7]=bytes((1,6))
        raw[7:15]=b"12345678"
        struct.pack_into("<f",raw,15,1.)
        raw[27]=23
        off=29+23*59
        raw[off+30:off+34]=bytes((81,82,83,84))
        raw[off+34:off+38]=bytes((91,92,93,94))
        data=decode_packet(bytes(raw))[3]
        f=from_replay_observation(data,session_key="s",profile_key="p",game_seconds=1,
                                  recording_id="r",sequence=2)
        facts={x.channel:x.value for x in f}
        self.assertEqual(facts["tyre_surface_temp_rr"],82)
        self.assertEqual(facts["tyre_inner_temp_fr"],94)

    def test_wheel_facts_order_and_freshness(self):
        data={"surface":[81,82,83,84],"inner":[91,92,93,94],"wear":[1,2,3,4]}
        values=from_replay_observation(data,session_key="s",profile_key="p",
                         game_seconds=1,recording_id="r",sequence=1)
        facts={f.channel:f for f in values}
        self.assertEqual(facts["tyre_surface_temp_rl"].value,81)
        self.assertEqual(facts["tyre_surface_temp_fr"].value,84)
        self.assertEqual(facts["tyre_inner_temp_rr"].unit,"C")
        self.assertEqual(facts["tyre_wear_fl"].value,3)
        self.assertEqual(facts["tyre_wear_fr"].unit,"percent")
        snap=SimpleNamespace(status="LIVE",data=data,data_ages={"surface":.1,"inner":2.,"wear":.1})
        live=from_live_snapshot(snap,session_key="s",profile_key="p",observed_at=1,now=1)
        self.assertNotIn("tyre_inner_temp_rr",{f.channel for f in live})
        missing=from_replay_observation({"surface":[0,2000,None,84]},session_key="s",profile_key="p",
                         game_seconds=1,recording_id="r",sequence=1)
        self.assertEqual([f.channel for f in missing],["tyre_surface_temp_fr"])


if __name__=="__main__":
    unittest.main()
