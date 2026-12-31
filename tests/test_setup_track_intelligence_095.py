"""D+: wire-format, catalogue and localization regression checks.

The 404-entry matrix is synthetic self-consistency, not independent track QA.
"""
from pathlib import Path
import sys
import struct
import unittest
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

from setup_corner_phases import TRACK_CATALOGUE, TrackObservation, locate, track_profile, _to_live, locate_laps
from weekend_engineering import decode_weekend
from data_core_replay import project_owned_packet
from test_weekend_engineering import session
from test_setup_corner_phases_095 import measured


def packet(circuit, *, length=None, splits=None, major=25):
    p=TRACK_CATALOGUE[circuit]
    raw=bytearray(session())
    raw[2]=major
    raw[36]=circuit
    struct.pack_into("<H",raw,33,p[1] if length is None else length)
    struct.pack_into("<ff",raw,745,*(p[3:5] if splits is None else splits))
    return bytes(raw)


def context(circuit, **kw):
    return decode_weekend(packet(circuit,**kw))


class TrackIntelligence095Tests(unittest.TestCase):
    def test_all_game_calendar_profiles_and_wire_projection(self):
        self.assertEqual(set(TRACK_CATALOGUE),{0,2,3,4,5,6,7,9,10,11,12,13,14,15,16,17,19,20,26,29,30,31,32,42})
        counts={"game":0,"reference":0}
        for circuit,p in TRACK_CATALOGUE.items():
            with self.subTest(circuit=circuit):
                raw=packet(circuit); ctx=decode_weekend(raw)
                self.assertEqual(ctx["circuit_id"],circuit)
                self.assertEqual(ctx["track_length_m"],p[1])
                self.assertTrue(0<ctx["sector_starts_m"][0]<ctx["sector_starts_m"][1]<p[1])
                self.assertEqual([r[0] for r in p[6]],list(range(1,len(p[6])+1)))
                profile=track_profile(ctx,p[1])
                self.assertEqual(profile["turns"],len(p[6]))
                self.assertEqual(profile["source"],"game_recorded" if p[5]=="game" else "real_reference")
                counts[p[5]]+=len(p[6])
                row=project_owned_packet(raw,recording_id="fp",profile_id="p",
                    session_uid=raw[7:15].hex(),player_index=raw[27],sequence=1,
                    capture_seconds=1.,game_seconds=1.,channels=())
                self.assertEqual(row.sector_starts_m,ctx["sector_starts_m"])
        self.assertEqual(counts,{"game":338,"reference":66})

    def test_404_synthetic_turn_windows_never_report_wrong_number(self):
        counts={"game":0,"reference":0}
        for circuit,p in TRACK_CATALOGUE.items():
            ctx=context(circuit); length=p[1]; bounds=(0.,*ctx["sector_starts_m"],float(length))
            for n,lo,hi,apex in p[6]:
                with self.subTest(circuit=circuit,turn=n):
                    x=_to_live(apex if apex is not None else (lo+hi)/2,p,bounds)
                    sector=1 if x<bounds[1] else 2 if x<bounds[2] else 3
                    region=(int(x//50)*50,min(length,(int(x//50)+1)*50))
                    observations=tuple(TrackObservation(lap,x,140.,.3,.9,.1,.5,sector) for lap in (1,2))
                    loc=locate(ctx,length,region,"cornering",sector,observations=observations)
                    if not loc.corner:
                        self.assertEqual(loc.confidence,"distance_only")
                        continue
                    nums=list(map(int,loc.corner.split("–")))
                    self.assertTrue(nums[0]<=n<=nums[-1],(circuit,n,loc))
                    self.assertEqual(loc.confidence,"game_aligned" if p[5]=="game" else "local_reference")
                    if p[5]=="reference":
                        self.assertTrue(loc.vicinity)
                        self.assertIn("Район",loc.text)
                    counts[p[5]]+=1
        self.assertEqual(counts,{"game":338,"reference":48})

    def test_incompatible_layout_and_straight_never_get_corner(self):
        ctx=context(9); length=ctx["track_length_m"]; region=(600,650)
        self.assertIsNotNone(locate(ctx,length,region,"cornering",1).corner)
        for broken in (context(9,major=26),context(9,length=length+30),
            context(9,splits=(10,20)),context(9,splits=(float("nan"),3000)),
            context(9,splits=(3000,1000)),{**ctx,"circuit_id":99}):
            self.assertIsNone(track_profile(broken,broken["track_length_m"]))
            self.assertIsNone(locate(broken,broken["track_length_m"],region,"cornering",1).corner)
        self.assertIsNone(locate(ctx,length,region,"cornering",2).corner)
        self.assertIsNone(locate(ctx,length,(100,150),"cornering",1).corner)
        self.assertIsNone(locate(ctx,length,(1650,1750),"cornering",1).corner)

    def test_reference_is_not_a_game_map_or_single_lap_claim(self):
        p=TRACK_CATALOGUE[4]; ctx=context(4); length=p[1]
        bounds=(0.,*ctx["sector_starts_m"],float(length))
        x=_to_live(p[6][0][3],p,bounds)
        sector=1 if x<bounds[1] else 2 if x<bounds[2] else 3
        region=(int(x//50)*50,(int(x//50)+1)*50)
        a=TrackObservation(1,x,140.,.3,.9,.1,.5,sector)
        for obs in ((),(a,a),(a,replace(a,lap=2,steer=-.3)),
                    (a,replace(a,lap=2,sector=3 if sector!=3 else 1))):
            self.assertIsNone(locate(ctx,length,region,"cornering",sector,observations=obs).corner)
        self.assertEqual(track_profile(ctx,length)["source"],"real_reference")

    def test_live_and_archive_share_measured_corner_and_geometry_scope(self):
        from test_setup_diagnostics_095 import scenario, series
        from setup_run_evidence import SensorBlock
        from setup_intelligence import analyze_recording, observation_text
        ctx=context(9); length=ctx["track_length_m"]
        base=scenario("steering_response")
        key=list(base.context);key[0]=2026;key[1]=(25,1,27);key[10]=9
        laps=[]
        for l in series(base):
            samples=tuple(replace(p,bin_index=p.bin_index+11,distance_m=p.distance_m+550,
                sensor_blocks=(SensorBlock(2,p.sequence,p.game_seconds,(("sector",0.),)),))
                for p in l.samples)
            laps.append(replace(l,context=tuple(key),track_length_m=length,
                sector_starts_m=ctx["sector_starts_m"],samples=samples))
        loc=locate_laps(ctx,length,(650,700),"cornering",1,laps)
        self.assertEqual((loc.corner,loc.sector,loc.confidence),("1",1,"game_aligned"))
        self.assertEqual(dict(loc.measured)["min_speed_kph"],150)
        report=analyze_recording(laps,profile_id="p",recording_id="fp")
        self.assertEqual(report.localized[0][1],loc)
        self.assertIn("Поворот 1, сектор 1",observation_text(report))
        for changes in (dict(sector_starts_m=None),dict(sector_starts_m=(1600.,3200.)),
                        dict(track_length_m=length+100)):
            corrupted=[laps[0],laps[1],replace(laps[2],**changes)]
            self.assertIsNone(locate_laps(ctx,length,(650,700),"cornering",1,corrupted).corner)

    def test_mixed_owner_sources_are_not_localized(self):
        ctx=context(9)
        l=measured()
        result=locate_laps(ctx,ctx["track_length_m"],(600,650),"cornering",1,
                           (l,replace(l,profile_id="other")))
        self.assertIsNone(result.corner)


if __name__=="__main__":
    unittest.main()
