from pathlib import Path
import sys
import unittest
from dataclasses import replace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from setup_wheel_rotation import WheelFrame, RotationDetector
from setup_diagnostics import observe_lap, diagnose_run
from test_setup_diagnostics_095 import series
from test_setup_corner_phases_095 import measured
from test_setup_run_evidence_095 import fixture, OWNER
from setup_run_evidence import RunEvidenceCollector
from verified_facts import VerifiedFact


def frames(mode="brake"):
    # same arbitrary wire units, not m/s; cadence 25 Hz
    values=[(40.,40.,40.,40.)]*2
    values+= [(40.,40.,10.,40.)]*4 if mode=="brake" else [(56.,40.,40.,40.)]*4
    values+=[(40.,40.,40.,40.)]
    return [WheelFrame(i*.04,10+i*3,8+i*3,9+i*3,100+i*2,120.,
            .05 if mode=="brake" else .8,.8 if mode=="brake" else .02,.2,v)
            for i,v in enumerate(values)]


def detect(rows):
    detector=RotationDetector()
    return tuple(e for f in rows for e in detector.feed(f))


class Rotation095Tests(unittest.TestCase):
    def test_normal_anomaly_recovery_braking_and_acceleration(self):
        for mode,code,wheel,ratio in (("brake","wheel_rotation_drop","fl",.25),
                                  ("throttle","rear_rotation_excess","rl",1.4)):
            with self.subTest(mode=mode):
                event,=detect(frames(mode))
                self.assertEqual((event.code,event.wheel),(code,wheel))
                self.assertEqual(event.samples,4)
                self.assertAlmostEqual(event.extreme_ratio,ratio)
                self.assertAlmostEqual(event.duration_s,.12)
                self.assertTrue(event.source_sequences)

    def test_high_rate_absolute_relative_braking_with_abs_and_surface_guard(self):
        from setup_wheel_rotation import BrakeRotationDetector
        raw=[replace(f,steer=.02,brake=0. if i<2 or i==6 else .8) for i,f in enumerate(frames())]
        def run(abs_enabled=0,surface=(0,0,0,0),forces=(100.,)*4,rows=raw):
            detector=BrakeRotationDetector()
            return tuple(e for f in rows for e in detector.feed(f,abs_enabled=abs_enabled,
                surface=surface,forces=forces,status_sequence=f.sequence-1,motion_sequence=f.sequence))
        event,=run()
        self.assertEqual((event.code,event.wheel),("brake_axle_drop","fl"))
        self.assertEqual(run(abs_enabled=1),())
        self.assertEqual(run(surface=(0,0,1,0)),())
        self.assertEqual(run(forces=(100.,100.,0.,100.)),())
        self.assertEqual(run(rows=raw[:-1]),())

    def test_normal_baseline_before_brake_and_recovery_after_release(self):
        raw=frames("brake")
        raw=[replace(f,brake=0.) if i<2 or i==len(raw)-1 else f for i,f in enumerate(raw)]
        event,=detect(raw)
        self.assertEqual(event.code,"wheel_rotation_drop")

    def test_no_short_unrecovered_gap_or_duplicate_events(self):
        raw=frames()
        self.assertEqual(detect(raw[:-1]),())
        self.assertEqual(detect(raw[:3]+[replace(raw[3],wheel_speed_wire=(40.,40.,40.,40.))]),())
        self.assertEqual(detect([*raw[:3],*(replace(f,game_seconds=f.game_seconds+1)
                                          for f in raw[3:])]),())
        self.assertEqual(detect([replace(f,game_seconds=.1) for f in raw]),())
        self.assertEqual(detect([replace(f,wheel_speed_wire=(0.,0.,0.,0.)) for f in raw]),())
        self.assertEqual(detect([replace(f,brake=.05) for f in raw]),())

    def test_reset_across_flashback_and_no_wheel_value_invention(self):
        raw=frames()
        detector=RotationDetector()
        for f in raw[:4]:
            detector.feed(f)
        detector.reset()
        self.assertEqual(tuple(e for f in raw[4:] for e in detector.feed(f)),())
        self.assertEqual(detect([*raw[:4],replace(raw[4],wheel_speed_wire=(None,40,40,40)),*raw[5:]]),())

    def test_collector_integrates_raw_motion_between_distance_bins(self):
        rows=fixture()
        expanded=[]
        def add(row):
            seq=len(expanded)+1
            expanded.append(replace(row,sequence=seq,facts=tuple(
                replace(f,provenance=f"clean-raw:fp:{seq}") for f in row.facts)))
        def derived(row,kind,clock,values):
            facts=tuple(VerifiedFact(k,float(v),"wire","REPLAY",row.session_uid,
                   row.profile_id,clock,0.,"placeholder") for k,v in values.items())
            return replace(row,packet_id=kind,game_seconds=clock,facts=facts)
        for row in rows:
            add(row)
            if row.packet_id==2 and row.game_seconds==5.0:
                old={f.channel:f.value for f in row.facts}
                for i,f in enumerate(frames("throttle")):
                    t=row.game_seconds+.01+i*.04
                    add(derived(row,6,t,{"speed":120,"throttle":.8,"brake":0,"steer":.2}))
                    add(derived(row,2,t,{**old,"lap_distance":old["lap_distance"]+i*2}))
                    add(derived(row,13,t,dict(zip(("wheel_speed_rl","wheel_speed_rr","wheel_speed_fl","wheel_speed_fr"),f.wheel_speed_wire))))
        collector=RunEvidenceCollector(**OWNER)
        lap=collector.feed(expanded)[1]
        episode,=lap.rotation_episodes
        self.assertEqual((episode.code,episode.wheel),("rear_rotation_excess","rl"))
        self.assertTrue(any(s.code=="rear_rotation_excess_rl" for s in observe_lap(lap)))

    def test_repeated_episode_hypothesis_not_absolute_lockup(self):
        lap=measured()
        e,=detect(frames())
        # Bind synthetic episode refs to the actual lap's source sequence range.
        offset=lap.start_sequence+3
        e=replace(e,start_sequence=e.start_sequence+offset,end_sequence=e.end_sequence+offset,
                 source_sequences=tuple(n+offset for n in e.source_sequences))
        lap=replace(lap,rotation_episodes=(e,))
        self.assertTrue(any(s.code=="wheel_rotation_drop_fl" for s in observe_lap(lap)))
        laps=series(lap)
        # Adjust episode raw sequence references along with each new synthetic lap.
        laps=[replace(l,rotation_episodes=(replace(e,
                   start_sequence=e.start_sequence+l.start_sequence-lap.start_sequence,
                   end_sequence=e.end_sequence+l.start_sequence-lap.start_sequence,
                   source_sequences=tuple(n+l.start_sequence-lap.start_sequence for n in e.source_sequences)),))
                   for l in laps]
        result=diagnose_run(laps)
        d=next(d for d in result.diagnoses if d.code=="wheel_rotation_drop_fl")
        self.assertIn("Возможна",d.interpretation)
        self.assertTrue(all(t.direction=="inspect" for t in d.possible_tests))
        self.assertEqual(diagnose_run([replace(l,exclusions=("race",)) for l in laps]).diagnoses,())


if __name__=="__main__":
    unittest.main()
