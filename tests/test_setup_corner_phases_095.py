from pathlib import Path
import sys
import unittest
from dataclasses import replace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from setup_run_evidence import DistanceSample, RunEvidenceCollector
from setup_corner_phases import classify_lap_phases, repeated_phases
from test_setup_run_evidence_095 import fixture, OWNER
from verified_facts import VerifiedFact


def measured():
    c=RunEvidenceCollector(**OWNER)
    lap=c.feed(fixture())[1]
    controls=(
        # speed, throttle, brake, steer, lateral g
        (220,.2,.8,.01,.1),   # measured approach brake
        (180,.1,.5,.18,1.2),  # entry
        (155,.3,0,.32,1.5),   # cornering
        (175,.8,0,.12,.9),    # exit
        (200,.9,0,.02,.1),    # accelerate out
        (225,1,0,.01,.05),   # straight
    )
    points=tuple(DistanceSample(i,lap.start_sequence+5+i, speed, throttle, brake,
             steer,(.1,.2), i*50., i*.8,lap.start_sequence+3+i,
             lat,0.,lap.start_sequence+4+i,lap.start_sequence+2+i)
             for i,(speed,throttle,brake,steer,lat) in enumerate(controls))
    return replace(lap,samples=points)


class CornerPhases095Tests(unittest.TestCase):
    def test_measured_phases_and_provenance(self):
        lap=measured()
        result=classify_lap_phases(lap)
        self.assertEqual(result.measured_bins,6)
        self.assertEqual(result.unclassified_bins,1)
        self.assertEqual(len(result.windows),1)
        self.assertEqual([p.phase for p in result.windows[0].points],
             ["approach_braking","turn_entry","cornering","turn_exit","exit_acceleration"])
        point=result.windows[0].points[2]
        self.assertEqual(point.control_sequence,lap.samples[2].control_sequence)
        self.assertEqual(point.g_sequence,lap.samples[2].g_sequence)
        self.assertEqual(point.rear_slip_wire,(.1,.2))

    def test_missing_g_or_future_source_splits_and_stays_unknown(self):
        lap=measured()
        for change in (dict(lateral_g=None),dict(g_sequence=lap.end_sequence+1)):
            points=list(lap.samples)
            points[2]=replace(points[2],**change)
            result=classify_lap_phases(replace(lap,samples=tuple(points)))
            self.assertEqual(result.measured_bins,5)
            self.assertEqual(result.windows,())

    def test_no_bridging_missing_bin_or_game_time_gap(self):
        lap=measured()
        for samples in ((lap.samples[0],lap.samples[1],*lap.samples[3:]),
                        tuple(replace(s,game_seconds=s.game_seconds+12) if i>=2 else s
                              for i,s in enumerate(lap.samples))):
            result=classify_lap_phases(replace(lap,samples=samples))
            self.assertTrue(all(all(p.bin_index!=1 for p in w.points) for w in result.windows))

    def test_opposite_steering_is_not_single_corner(self):
        lap=measured()
        points=list(lap.samples)
        points[2]=replace(points[2],steer=-.32)
        points[3]=replace(points[3],steer=-.12)
        result=classify_lap_phases(replace(lap,samples=tuple(points)))
        self.assertEqual(len(result.windows),1)
        self.assertEqual(result.windows[0].first_bin,2)

    def test_excluded_race_evidence_never_becomes_eligible(self):
        result=classify_lap_phases(replace(measured(),exclusions=("practice_context_unknown","traffic_or_unknown")))
        self.assertTrue(result.windows)
        self.assertFalse(result.prefilter_pass)
        self.assertEqual(result.excluded_reasons,("practice_context_unknown","traffic_or_unknown"))

    def test_steering_only_and_low_speed_not_corner(self):
        lap=measured()
        for change in (dict(lateral_g=.05),dict(speed_kph=20)):
            result=classify_lap_phases(replace(lap,samples=tuple(replace(p,**change) for p in lap.samples)))
            self.assertEqual(result.windows,())

    def test_repeated_phases_require_three_distinct_matched_laps(self):
        base=measured()
        def shifted(n):
            offset=n*(base.end_sequence-base.start_sequence)
            return replace(base,lap=base.lap+n,start_sequence=base.start_sequence+offset,
                end_sequence=base.end_sequence+offset,samples=tuple(replace(p,
                sequence=p.sequence+offset,control_sequence=p.control_sequence+offset,
                g_sequence=p.g_sequence+offset,motion_sequence=p.motion_sequence+offset)
                for p in base.samples))
        laps=[shifted(i) for i in range(3)]
        pairs=repeated_phases(laps)
        self.assertEqual(len(pairs),5)
        self.assertTrue(all(p.laps==(2,3,4) for p in pairs))
        self.assertEqual(repeated_phases(laps[:2]),())
        self.assertEqual(repeated_phases([*laps[:2],replace(laps[2],exclusions=("traffic_or_unknown",))]),())
        self.assertEqual(repeated_phases([*laps[:2],replace(laps[2],fuel_start_kg=30)]),())
        self.assertEqual(repeated_phases([*laps[:2],replace(laps[2],lap=5)]),())
        with self.assertRaises(ValueError):
            repeated_phases([*laps[:2],replace(laps[2],setup_id="different")])
        with self.assertRaises(ValueError):
            repeated_phases([laps[0],laps[0],laps[1]])

    def test_duplicate_bins_rejected(self):
        lap=measured()
        with self.assertRaises(ValueError):
            classify_lap_phases(replace(lap,samples=(lap.samples[0],lap.samples[0])))

    def test_collector_preserves_fresh_g_source_and_does_not_invent_missing(self):
        rows=fixture()
        # Insert Motion packet immediately before each lap packet; regenerate
        # sequence/provenance for every retained row, preserving game time.
        expanded=[]
        def add(row):
            seq=len(expanded)+1
            expanded.append(replace(row,sequence=seq,facts=tuple(
               replace(f,provenance=f"clean-raw:fp:{seq}") for f in row.facts)))
        for row in rows:
            if row.packet_id==2:
                f=VerifiedFact("g_lateral",1.1,"g","REPLAY",row.session_uid,
                     row.profile_id,row.game_seconds,0.,"placeholder")
                add(replace(row,packet_id=0,facts=(f,)))
            add(row)
        c=RunEvidenceCollector(**OWNER)
        lap=c.feed(expanded)[1]
        s=lap.samples[0]
        self.assertEqual(s.lateral_g,1.1)
        self.assertEqual(s.g_sequence,s.sequence-1)
        self.assertLess(s.control_sequence,s.sequence)
        self.assertEqual(s.game_seconds,expanded[s.sequence-1].game_seconds)
        c=RunEvidenceCollector(**OWNER)
        self.assertIsNone(c.feed(rows)[1].samples[0].lateral_g)


if __name__=="__main__":
    unittest.main()
