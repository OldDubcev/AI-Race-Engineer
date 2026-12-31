from pathlib import Path
import sys
import unittest
import struct
from types import SimpleNamespace
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from data_core_replay import CleanMeasurement, read_clean_measurements
from setup_telemetry import SetupSnapshot, FIELDS
from setup_run_evidence import RunEvidenceCollector, pace_observation
from verified_facts import VerifiedFact

UID = "3132333435363738"
CTX = (2026,(26,1,0),0,1,1,0,1,1,1,2,7,0,0)
OWNER = dict(profile_id="p",recording_id="fp",session_uid=UID,player_index=0)


def fixture(*, bad=None, step=50, laps=2):
    rows = []
    def packet(kind, clock, data, setup=None, context=None, length=None, slots=None, roster=None):
        seq = len(rows)+1
        facts = tuple(VerifiedFact(k,float(v),"test","REPLAY",UID,"p",clock,0.,
                                   f"clean-raw:fp:{seq}") for k,v in data.items())
        rows.append(CleanMeasurement("fp","p",UID,0,seq,kind,seq,clock,clock,
                                     False,facts,setup,context,length,traffic_slots=slots,roster_count=roster))
    per=1000//step
    for n in range(laps*per+2):
        clock = n*.5*step/50
        lap, distance = (1,1000-step) if n==0 else (2+(n-1)//per,((n-1)%per)*step)
        changed = bad == "setup" and n==10
        setup = SetupSnapshot(2026,UID,0,n,clock,
               tuple(40 if i!=0 or not changed else 41 for i in range(len(FIELDS))),
               12,50,0)
        packet(1,clock,{"weather":0,"safety_car":1 if bad=="caution" and n==10 else 0},
               context=CTX,length=1000)
        packet(4,clock,{},roster=2)
        packet(5,clock,{},setup=setup)
        packet(7,clock,{"fuel":12,"age":3,"compound":16})
        packet(10,clock,{"damage_max":2 if bad=="damage" and n==10 else 0,"tyre_wear_max":8})
        packet(6,clock,{"speed":150,"throttle":.8,"brake":0,"steer":.2})
        packet(13,clock,{"wheel_slip_ratio_rl":.1,"wheel_slip_ratio_rr":.2})
        facts={"lap":lap,"lap_distance":distance,"lastlap":80000,
               "lap_invalid":int(bad=="invalid" and n==10),"pit_status":0,
               "driver_status":1,"gap_ahead":5,"gap_behind":5}
        # Same lap-data packet: a classified-leading car can have no
        # scoreboard gap while a lapped or outlap car is physically nearby.
        facts.pop("gap_ahead")
        other=(distance+(80 if bad=="near" and n==10 else 500))%1000
        slots=((float(distance),1,0,1,2),(other,0,0,3,2))+((0.,0,0,0,0),)*22
        if bad=="traffic" and n==10:
            slots=None
        packet(2,clock,facts,slots=slots)
    return rows


class SetupRunEvidence095Tests(unittest.TestCase):
    def test_clean_laps_distance_and_provenance(self):
        rows=fixture()
        c=RunEvidenceCollector(**OWNER)
        for start in range(0,len(rows),29):
            c.feed(rows[start:start+29])
        laps=c.finish()
        self.assertEqual([x.lap for x in laps],[1,2,3])
        self.assertFalse(laps[0].eligible)
        self.assertTrue(laps[1].eligible, laps[1].exclusions)
        self.assertTrue(laps[2].eligible, laps[2].exclusions)
        self.assertEqual(laps[1].coverage,1.)
        self.assertEqual(len(laps[1].samples),20)
        self.assertEqual(laps[1].samples[0].rear_slip_wire,(.1,.2))
        self.assertEqual(pace_observation(laps)["laps"],2)
        self.assertEqual(pace_observation(laps)["median_ms"],80000)

    def test_fine_samples_are_actual_bounded_and_checkpoint_is_independent(self):
        c=RunEvidenceCollector(**OWNER)
        rows=fixture(step=10)
        # stop inside lap 2, checkpoint then extend the abandoned prefix
        boundary=8*36
        c.feed(rows[:boundary])
        checkpoint=c.checkpoint()
        keep=len(checkpoint.current["fine_bins"])
        c.feed(rows[boundary:boundary+8*20])
        self.assertGreater(len(c.current["fine_bins"]),keep)
        self.assertEqual(len(checkpoint.current["fine_bins"]),keep)
        checkpoint.feed(rows[boundary:])
        lap=next(l for l in checkpoint.laps if l.lap==2)
        self.assertEqual(lap.coverage,1.)
        self.assertEqual(len(lap.samples),20)
        self.assertEqual(len(lap.fine_samples),100)
        self.assertEqual([s.distance_m for s in lap.fine_samples],list(range(0,1000,10)))
        self.assertTrue(all(s is lap.fine_samples[s.bin_index*5] for s in lap.samples))
        self.assertTrue(all(lap.start_sequence<=s.sequence<lap.end_sequence for s in lap.fine_samples))
        coarse=RunEvidenceCollector(**OWNER).feed(fixture())[1]
        self.assertEqual(len(coarse.fine_samples),20) # no interpolation from 50 m raw
        self.assertEqual(coarse.samples,coarse.fine_samples)
        from setup_run_evidence import FINE_RETAIN_LAPS
        many=RunEvidenceCollector(**OWNER).feed(fixture(laps=FINE_RETAIN_LAPS+2))
        self.assertTrue(all(not l.fine_samples for l in many[:-FINE_RETAIN_LAPS]))
        self.assertTrue(all(l.fine_samples and len(l.samples)==20 for l in many[-FINE_RETAIN_LAPS:]))
        self.assertTrue(all(l.samples for l in many))

    def test_exclusion_reasons(self):
        for bad, reason in (("setup","setup_changed"),("invalid","invalid_or_unknown"),
                            ("traffic","traffic_unknown"),("near","traffic_near"),("damage","damage_or_unknown"),("caution","caution")):
            with self.subTest(bad=bad):
                c=RunEvidenceCollector(**OWNER)
                result=c.feed(fixture(bad=bad))
                self.assertIn(reason,result[1].exclusions)
                self.assertFalse(result[1].eligible)

    def test_traffic_only_marks_affected_bins(self):
        result=RunEvidenceCollector(**OWNER).feed(fixture(bad="near"))
        lap=result[1]
        self.assertFalse(lap.eligible)
        self.assertEqual(lap.exclusions,("traffic_near",))
        self.assertEqual(dict(lap.traffic_bins)[9],"near")
        self.assertEqual(sum(state=="clear" for _,state in lap.traffic_bins),19)
        self.assertEqual(len(lap.samples),20)

    def test_rewind_seam_and_gap_do_not_finish_old_lap(self):
        for mode in ("seam","drop"):
            rows=fixture()
            if mode=="seam":
                rows[80]=replace(rows[80],break_before=True)
            else:
                del rows[80]
            c=RunEvidenceCollector(**OWNER)
            result=c.feed(rows)
            self.assertFalse(any(x.lap==2 and x.eligible for x in result))

    def test_owner_and_forged_source_are_rejected(self):
        rows=fixture()
        for replacement in (replace(rows[0],profile_id="other"),
              replace(rows[0],facts=(replace(rows[0].facts[0],source="LIVE"),))):
            c=RunEvidenceCollector(**OWNER)
            with self.assertRaises(ValueError):
                c.feed([replacement])

    def test_mixed_context_not_comparable(self):
        c=RunEvidenceCollector(**OWNER)
        laps=c.feed(fixture())
        with self.assertRaises(ValueError):
            pace_observation([laps[1],replace(laps[2],setup_id="other")])

    def test_exact_session_packet_context_and_length(self):
        p=bytearray(926)
        p[:2]=b"\xea\x07"
        p[2:5]=bytes((26,1,0))
        p[5:7]=bytes((1,1))
        p[7:15]=bytes.fromhex(UID)
        struct.pack_into("<fI",p,15,1.,42)
        struct.pack_into("<H",p,33,4381)
        p[35]=2
        p[36]=7
        ref=SimpleNamespace(sequence=1,packet_id=1,game_seconds=1.,capture_seconds=0.)
        frame=SimpleNamespace(sequence=1,capture_seconds=0.,packet=bytes(p))
        cursor=SimpleNamespace(profile_id="p",_authorized=lambda:None,read_sequences=lambda seq:[frame])
        idx=SimpleNamespace(references=(ref,),unresolved_flashback=False,unresolved_restart=False)
        row,=read_clean_measurements(cursor,idx,recording_id="fp",session_uid=UID,player_index=0,start=0)
        self.assertEqual(row.track_length_m,4381)
        self.assertEqual(row.session_context[9:12],(2,7,0))

    def test_context_change_drops_pending_lap(self):
        rows=fixture()
        r=rows[80]
        self.assertEqual(r.packet_id,1)
        ctx=tuple(9 if i==9 else v for i,v in enumerate(CTX))
        rows[80]=replace(r,session_context=ctx)
        c=RunEvidenceCollector(**OWNER)
        self.assertFalse(any(x.lap==2 and x.eligible for x in c.feed(rows)))

    def test_no_final_lap_fabricated(self):
        c=RunEvidenceCollector(**OWNER)
        c.feed(fixture()[:100])
        self.assertFalse(any(x.lap==2 for x in c.finish()))


if __name__=="__main__":
    unittest.main()

