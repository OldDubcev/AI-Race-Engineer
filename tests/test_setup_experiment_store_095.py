"""Recipes survive profile lifecycle/portability, but never authorize fake results."""
from dataclasses import replace
from pathlib import Path
import json
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from profiles import ProfileStore, ProfileError
from profile_portability_095 import (export_profile_archive,import_profile_archive,
                                 inspect_profile_archive,PortabilityError)
from setup_ab_experiment import ExperimentContext,ExperimentRecipe,LapRef
from setup_experiment_store import decode,encode,MAX_EXPERIMENTS,ExperimentRepository
from test_profile_portability import recording
from test_setup_ab_experiment_095 import trial
from setup_intelligence import analyze_recording,compare_stints
from ui.setup_lab_screen import SetupLabHost,_stamp
from types import SimpleNamespace

UID="1234567890abcdef"


def make_recipe(pid,sid,other=None,revision="R1"):
    def series(rid,lap,start):
        return tuple(LapRef(rid,UID,1,lap+i,start+i*100,start+(i+1)*100) for i in range(3))
    return ExperimentRecipe(ExperimentContext(pid,revision,"pace",True,other is not None),
                            series(sid,2,10),series(other or sid,8,1000))


class RecipeStorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.store=ProfileStore(self.base/"Data")
        self.owner=self.store.create("Pilot","Engineer")
        self.store.choose(self.owner.profile_id)
        self.path=self.store.recording_dir(self.owner.profile_id)/"fp.sqlite"
        recording(self.path,4)
        self.store.register_recording(self.owner.profile_id,self.path,UID,2026,1)
        self.sid=self.store.session_rows(self.owner.profile_id)[0][0]
        self.recipe=make_recipe(self.owner.profile_id,self.sid)

    def test_dedup_reopen_and_soft_delete_restore(self):
        pid=self.owner.profile_id
        key=ExperimentRepository(self.store).save(pid,self.recipe)
        self.assertEqual(ExperimentRepository(self.store).save(pid,self.recipe),key)
        self.assertEqual(ExperimentRepository(ProfileStore(self.store.data_root)).list(pid)[0][:2],(key,self.recipe))
        self.store.delete_profile(pid,"Pilot")
        with self.assertRaises(ProfileError):
            ExperimentRepository(self.store).list(pid)
        self.store.restore_profile(pid)
        self.assertEqual(ExperimentRepository(self.store).list(pid)[0][:2],(key,self.recipe))
        self.assertTrue(ExperimentRepository(self.store).delete(pid,key))
        self.assertFalse(ExperimentRepository(self.store).delete(pid,key))

    def test_reject_wrong_owner_uid_unconfirmed_and_overlapping_ranges(self):
        pid=self.owner.profile_id
        other=self.store.create("Other","Engineer")
        self.store.choose(other.profile_id)
        with self.assertRaises(ProfileError):
            ExperimentRepository(self.store).save(pid,self.recipe)
        self.store.choose(pid)
        bad=(replace(self.recipe,context=replace(self.recipe.context,conditions_confirmed=False)),
             replace(self.recipe,context=replace(self.recipe.context,profile_id=other.profile_id)),
             replace(self.recipe,baseline=tuple(replace(r,session_uid="2222222222222222") for r in self.recipe.baseline)),
             replace(self.recipe,variant=self.recipe.baseline),
             replace(self.recipe,baseline=self.recipe.baseline[:2]))
        for recipe in bad:
            with self.subTest(recipe=recipe),self.assertRaises(ProfileError):
                ExperimentRepository(self.store).save(pid,recipe)
        self.assertEqual(ExperimentRepository(self.store).list(pid),())

    def test_v4_export_preserve_copy_merge(self):
        pid=self.owner.profile_id
        key=ExperimentRepository(self.store).save(pid,self.recipe)
        # Explicit cross-recording recipe also survives copy mapping.
        other_path=self.path.with_name("fp2.sqlite")
        recording(other_path,5)
        self.store.register_recording(pid,other_path,UID,2026,1)
        other_sid=self.store.session_rows(pid)[1][0]
        cross=make_recipe(pid,self.sid,other_sid)
        ExperimentRepository(self.store).save(pid,cross)
        archive=self.base/"profile.zip"
        export_profile_archive(self.store,pid,archive)
        with zipfile.ZipFile(archive) as z:
            manifest=json.loads(z.read("manifest.json"))
            self.assertEqual(manifest["format"],"are-profile-v4")
            self.assertEqual(len(manifest["experiments"]),2)
            self.assertNotIn("median_delta_ms",z.read("manifest.json").decode())
        target=ProfileStore(self.base/"Restore")
        self.assertEqual(inspect_profile_archive(archive)[0].profile_id,pid)
        import_profile_archive(target,archive)
        self.assertEqual({r for _,r,_ in ExperimentRepository(target).list(pid)},{self.recipe,cross})
        import_profile_archive(target,archive,mode="merge",target_profile_id=pid)
        self.assertEqual(len(ExperimentRepository(target).list(pid)),2)
        copy_id=import_profile_archive(target,archive,mode="copy")["profile_id"]
        new_ids={row[0] for row in target.session_rows(copy_id)}
        recipes=ExperimentRepository(target).list(copy_id)
        self.assertEqual(len(recipes),2)
        self.assertTrue(all(r.context.profile_id==copy_id for _,r,_ in recipes))
        self.assertTrue(all(ref.recording_id in new_ids for _,r,_ in recipes for ref in r.baseline+r.variant))
        self.assertFalse(new_ids.intersection({self.sid,other_sid}))

    def test_malicious_archive_recipe_rejected_before_import(self):
        pid=self.owner.profile_id
        ExperimentRepository(self.store).save(pid,self.recipe)
        archive=self.base/"original.zip"
        export_profile_archive(self.store,pid,archive)
        bad=self.base/"bad.zip"
        with zipfile.ZipFile(archive) as src,zipfile.ZipFile(bad,"w") as dst:
            for name in src.namelist():
                data=src.read(name)
                if name=="manifest.json":
                    m=json.loads(data)
                    payload=json.loads(m["experiments"][0]["payload"])
                    payload["recipe"]["baseline"][0]["recording_id"]="00000000-0000-0000-0000-000000000001"
                    m["experiments"][0]["payload"]=json.dumps(payload)
                    data=json.dumps(m).encode()
                dst.writestr(name,data)
        target=ProfileStore(self.base/"Bad")
        with self.assertRaises(PortabilityError):
            import_profile_archive(target,bad)
        self.assertEqual(target.list_profiles(),[])
        self.assertEqual(list(target.data_root.glob("profiles/*/recordings/*.sqlite")),[])

    def test_host_recompute_saved_receipt_and_source_revocation(self):
        pid=self.owner.profile_id
        def owned(l):
            return replace(l,profile_id=pid,recording_id=self.sid,session_uid=UID,player_index=1)
        report=analyze_recording(tuple(map(owned,trial()+trial(variant=True))),
                                 profile_id=pid,recording_id=self.sid)
        result=compare_stints(report,0,1,count=3,car_revision="R1",objective="pace",confirmed=True)
        host=SetupLabHost(SimpleNamespace(add_section=lambda *a,**k:None),self.store,is_recording_active=lambda _:False)
        # Constructor registers section; use minimal shell adapter.
        # The actual Tk workflow is exercised separately.
        self.addCleanup(host.executor.shutdown,wait=True)
        host.profile=pid
        record=(self.sid,pid,self.path,UID,2026,1)
        host.analysis=(record,report,_stamp(self.path))
        key=host.save_experiment(result)
        self.assertEqual(host.saved_experiments()[0][0],key)
        self.assertEqual(host.recompute_experiment(result.recipe),result)
        self.path.write_bytes(self.path.read_bytes()+b"changed")
        with self.assertRaises(ValueError):
            host.recompute_experiment(result.recipe)

    def test_cross_recording_host_requires_both_verified_sources(self):
        pid=self.owner.profile_id
        other=self.path.with_name("fp2.sqlite")
        recording(other,5)
        uid="2222222222222222"
        self.store.register_recording(pid,other,uid,2026,1)
        sid=next(row[0] for row in self.store.session_rows(pid) if row[3]==uid)
        a=analyze_recording(tuple(replace(l,profile_id=pid,recording_id=self.sid,session_uid=UID,player_index=1)
            for l in trial()),profile_id=pid,recording_id=self.sid)
        b=analyze_recording(tuple(replace(l,profile_id=pid,recording_id=sid,session_uid=uid,player_index=1)
            for l in trial(variant=True)),profile_id=pid,recording_id=sid)
        opts=dict(count=3,car_revision="R1",objective="pace",confirmed=True,variant_report=b)
        self.assertEqual(compare_stints(a,0,0,**opts).reasons,("cross_recording_confirmation_required",))
        result=compare_stints(a,0,0,cross_confirmed=True,**opts)
        self.assertIn(result.status,("descriptive","tradeoff"))
        host=SetupLabHost(SimpleNamespace(add_section=lambda *a,**k:None),self.store,is_recording_active=lambda _:False)
        self.addCleanup(host.executor.shutdown,wait=True)
        host.profile=pid
        host.analysis=((self.sid,pid,self.path,UID,2026,1),a,_stamp(self.path))
        with self.assertRaises(PermissionError):
            host.save_experiment(result)
        host.variant_analysis=((sid,pid,other,uid,2026,1),b,_stamp(other))
        key=host.save_experiment(result)
        self.assertEqual(host.recompute_experiment(result.recipe),result)
        self.assertEqual(host.saved_experiments()[0][0],key)
        other.write_bytes(other.read_bytes()+b"changed")
        self.assertEqual(host.saved_experiments(),())
        with self.assertRaises(PermissionError):
            host.recompute_experiment(result.recipe)
        self.assertIsNotNone(host.verified_analysis())


if __name__=="__main__":
    unittest.main()
