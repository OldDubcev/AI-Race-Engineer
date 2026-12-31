"""Independent wire fixtures and regional diagnosis / whole-lap gates."""
from dataclasses import replace
from pathlib import Path
import struct
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from setup_traffic import classify, decode_lap_slots, decode_roster_count
from setup_intelligence import analyze_recording, observation_text
from setup_recommendation_gate import candidate_from_stint
from test_setup_diagnostics_095 import scenario, series

EMPTY=(0.,0,0,0,0)

def packet(cars,player=21):
    b=bytearray(1399)
    b[:2]=b"\xea\x07"
    b[5:7]=bytes((1,2))
    b[7:15]=b"12345678"
    b[27]=player
    for slot,(distance,position,pit,driver,result) in cars.items():
        o=29+57*slot
        struct.pack_into("<f",b,o+20,distance)
        b[o+32]=position
        b[o+34]=pit
        b[o+44]=driver
        b[o+45]=result
    return bytes(b)

class TrafficTests(unittest.TestCase):
    def test_sparse_slots_unranked_outlap_and_lapped_car(self):
        own=(4900.,0,0,1,2)
        slots=decode_lap_slots(packet({21:own,2:(150.,0,0,3,2)}))
        self.assertEqual(classify(slots,21,5000,2),"near")
        slots=decode_lap_slots(packet({21:own,2:(800.,0,0,3,2)}))
        self.assertEqual(classify(slots,21,5000,2),"clear")
        self.assertEqual(classify(slots,21,5000,None),"unknown")
        self.assertEqual(classify(slots,21,5000,3),"unknown")

    def test_in_garage_not_near_and_invalid_distance_unknown(self):
        own=(200.,1,0,1,2)
        for other,expected in (((200.,2,0,0,2),"clear"),
                               ((float("nan"),2,0,1,2),"unknown"),
                               ((200.,2,0,1,2),"near")):
            slots=decode_lap_slots(packet({21:own,2:other}))
            self.assertEqual(classify(slots,21,5000,2),expected)
        self.assertIsNone(decode_lap_slots(packet({21:own})[:-1]))

    def test_signed_outlap_and_inlap_distances_are_cyclic_not_unknown(self):
        own=(100.,1,0,1,2)
        for driver in (2,3):
            for distance,expected in ((-4950., "near"),(-3500., "clear"),
                                      (-5001., "unknown")):
                slots=decode_lap_slots(packet({21:own,2:(distance,2,0,driver,2)}))
                self.assertEqual(classify(slots,21,5000,2),expected)
        slots=decode_lap_slots(packet({21:own,2:(-3500.,2,0,1,2)}))
        self.assertEqual(classify(slots,21,5000,2),"unknown")

    def test_local_following_car_does_not_inherit_unrelated_far_outlap(self):
        from setup_traffic import local_proximity
        # Own and follower travel steadily. The third car is on an outlap
        # on another part of the track, with a valid signed lap distance.
        own=(1000.,1,0,1,2)
        following=(820.,2,0,1,2)
        old=decode_lap_slots(packet({21:(990.,1,0,1,2),2:(810.,2,0,1,2),
                                      4:(-2510.,3,0,3,2)}))
        slots=decode_lap_slots(packet({21:own,2:following,4:(-2500.,3,0,3,2)}))
        self.assertEqual(classify(slots,21,5000,3),"near")
        self.assertEqual(local_proximity(slots,21,5000,3,10.1,(10.,old),strict="near"),"clear")
        # Close, ahead, pit, newly nearby, unknown history or incomplete
        # roster cannot become a clear local observation.
        for other in ((-3900.,3,0,3,2),(1130.,3,0,1,2),
                      (850.,3,1,2,2),(float("nan"),3,0,3,2)):
            changed=decode_lap_slots(packet({21:own,2:following,4:other}))
            self.assertEqual(local_proximity(changed,21,5000,3,10.1,(10.,old),strict="near"),"near")
        self.assertEqual(local_proximity(slots,21,5000,4,10.1,(10.,old),strict="near"),"near")
        self.assertEqual(local_proximity(slots,21,5000,3,11.,(10.,old),strict="near"),"near")
        lost=decode_lap_slots(packet({21:own,2:(900.,2,0,1,2),4:(-2500.,3,0,3,2)}))
        self.assertEqual(local_proximity(lost,21,5000,3,10.1,(10.,old),strict="near"),"near")

    def test_roster_count_is_bound_to_packet(self):
        p=bytearray(1470)
        p[:2]=b"\xea\x07"
        p[5:7]=bytes((1,4))
        p[7:15]=b"12345678"
        p[27]=21
        p[29]=20
        self.assertEqual(decode_roster_count(bytes(p)),20)
        p[29]=0
        self.assertIsNone(decode_roster_count(bytes(p)))

    def test_recurring_symptom_elsewhere_survives_traffic_but_not_ab(self):
        base=scenario("exit_throttle_lift")
        laps=series(replace(base,exclusions=("traffic_near",),
                            traffic_bins=tuple((i,"near" if i==15 else "clear") for i in range(20))))
        report=analyze_recording(laps,profile_id="p",recording_id="fp")
        self.assertEqual(report.clean_laps,0)
        self.assertEqual(report.stints,())
        self.assertEqual(len(report.regional_stints),1)
        stint=report.regional_stints[0]
        self.assertTrue(any(d.code=="exit_throttle_lift" for d in stint.report.diagnoses))
        self.assertIn("Повторяющиеся симптомы",observation_text(report))
        for i,d in enumerate(stint.report.diagnoses):
            for hypothesis in d.possible_tests:
                self.assertIsNone(candidate_from_stint(stint,i,hypothesis.parameter))

    def test_near_or_unknown_at_event_blocks_local_hypothesis_not_observation(self):
        for state in ("near","unknown"):
            base=scenario("exit_throttle_lift")
            laps=series(replace(base,exclusions=("traffic_"+state,),
                            traffic_bins=tuple((i,state if i==4 else "clear") for i in range(20))))
            report=analyze_recording(laps,profile_id="p",recording_id="fp")
            self.assertEqual(report.regional_stints,())
            self.assertIn("сброс газа",observation_text(report))
            self.assertTrue(any(s.traffic_state==state for o in report.observations for s in o.symptoms))

if __name__=="__main__":
    unittest.main()
