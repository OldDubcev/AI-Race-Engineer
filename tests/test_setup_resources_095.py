"""Resource gaps and actual state changes are distinct from lost observations."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from setup_run_evidence import RunEvidenceCollector
from setup_intelligence import analyze_recording, observation_text
from setup_diagnostics import observe_lap
from test_setup_run_evidence_095 import fixture, OWNER
from test_setup_diagnostics_095 import scenario


def resource_fixture(*, missing_status=(), missing_wear=(), missing_age=(),
                     fuel_jump=(), compound_change=(), wear_drop=()):
    rows=[]
    for r in fixture():
        n=int(r.game_seconds*2)
        if r.packet_id==1:
            r=replace(r,environment=(32,25,0,0))
        elif r.packet_id==4:
            r=replace(r,team_id=7)
        elif r.packet_id==7:
            values={"fuel":15-.05*n+(1 if n in fuel_jump else 0),
                    "age":3,"compound":17 if n in compound_change else 16}
            if n in missing_age:
                del values["age"]
            if n in missing_status:
                values={}
            f=r.facts[0]
            r=replace(r,facts=tuple(replace(f,channel=k,value=v) for k,v in values.items()))
        elif r.packet_id==10:
            wear=8+.1*n-(2 if n in wear_drop else 0)
            values={"damage_max":0,"tyre_wear_max":wear}
            values.update({"tyre_wear_"+w:wear for w in ("rl","rr","fl","fr")})
            if n in missing_wear:
                values={"damage_max":0}
            f=r.facts[0]
            r=replace(r,facts=tuple(replace(f,channel=k,value=v) for k,v in values.items()))
        rows.append(r)
    return rows


class ResourceTests(unittest.TestCase):
    def collect(self,**kw):
        return RunEvidenceCollector(**OWNER).feed(resource_fixture(**kw))

    def test_brief_interior_loss_still_allows_comparison_and_exact_endpoints(self):
        lap=self.collect(missing_status=(10,),missing_wear=(11,))[1]
        self.assertTrue(lap.eligible,lap.exclusions)
        self.assertIsNotNone(lap.conditions)
        r=lap.resources
        self.assertAlmostEqual(r.fuel_used_kg,1)
        self.assertTrue(all(abs(v-2)<1e-6 for v in r.wear_delta_pp))
        self.assertLessEqual(r.start.status_sequence,lap.start_sequence)
        self.assertLessEqual(r.end.damage_sequence,lap.end_sequence)
        quality={k:(coverage,gap) for k,coverage,gap in r.coverage}
        self.assertEqual(quality["status"],(.95,1.))
        self.assertEqual(quality["wheels"],(.95,1.))

    def test_long_gap_does_not_hide_independent_fuel_or_wear(self):
        lap=self.collect(missing_wear=(9,10,11,12))[1]
        self.assertIn("tyre_or_fuel_unknown",lap.exclusions)
        self.assertIsNone(lap.conditions)
        self.assertIsNone(lap.resources.wear_delta_pp)
        self.assertAlmostEqual(lap.resources.fuel_used_kg,1)
        lap=self.collect(missing_status=(9,10,11,12))[1]
        self.assertIn("tyre_or_fuel_unknown",lap.exclusions)
        self.assertIsNone(lap.resources.fuel_used_kg)
        self.assertIsNone(lap.resources.wear_delta_pp)
        lap=self.collect(missing_age=(9,10,11,12))[1]
        self.assertAlmostEqual(lap.resources.fuel_used_kg,1)
        self.assertIsNone(lap.resources.wear_delta_pp)

    def test_missing_boundary_never_backfills(self):
        for n in (1,21):
            lap=self.collect(missing_status=(n,))[1]
            self.assertFalse(lap.eligible)
            self.assertIn("tyre_or_fuel_unknown",lap.exclusions)
            self.assertIsNone(lap.resources.fuel_used_kg)
            self.assertIsNone(lap.conditions)
            self.assertIsNone(lap.resources.start.fuel if n==1 else lap.resources.end.fuel)

    def test_actual_changes_veto_even_if_all_samples_present(self):
        for change,kind in (("fuel_jump","fuel"),("compound_change","compound"),("wear_drop","wear")):
            with self.subTest(change=change):
                lap=self.collect(**{change:(10,)})[1]
                self.assertIn("tyre_or_fuel_changed",lap.exclusions)
                self.assertIn(kind,lap.resources.changes)
                self.assertIsNone(lap.conditions)
                if kind=="fuel":
                    self.assertIsNone(lap.resources.fuel_used_kg)
                    self.assertIsNotNone(lap.resources.wear_delta_pp)
                else:
                    self.assertIsNone(lap.resources.wear_delta_pp)
                    self.assertIsNotNone(lap.resources.fuel_used_kg)

    def test_partial_start_does_not_report_full_lap_consumption(self):
        lap=self.collect()[0]
        self.assertIn("partial_start",lap.exclusions)
        self.assertIsNone(lap.resources.fuel_used_kg)
        self.assertIsNone(lap.resources.wear_delta_pp)

    def test_resource_summary_and_independent_axle_with_missing_g(self):
        laps=self.collect(missing_wear=(9,10,11,12))
        report=analyze_recording(laps,profile_id="p",recording_id="fp")
        text=observation_text(report)
        self.assertIn("Топливо: измеренное снижение",text)
        self.assertIn("Изменение износа",text)
        base=scenario("tyre_surface_rear_left")
        samples=list(base.samples)
        samples[2]=replace(samples[2],lateral_g=None,g_sequence=None,
                           tyre_surface_c=(110.,90.,None,None))
        events=observe_lap(replace(base,samples=tuple(samples)))
        self.assertTrue(any(e.code=="tyre_surface_rear_left" for e in events))
        self.assertFalse(any(e.code.startswith("tyre_surface_front") for e in events))


if __name__=="__main__":
    unittest.main()
