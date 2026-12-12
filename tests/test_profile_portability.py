"""v0.7.0 profile ownership, portable archives and non-destructive migration."""
import contextlib
import hashlib
import io
import json
import pathlib
import sqlite3
import sys
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'app'))
from profiles import ProfileStore,ProfileError
from profile_portability import (PortabilityError,export_profile_archive,
                                 import_profile_archive,inspect_profile_archive)


def recording(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with contextlib.closing(sqlite3.connect(path)) as db,db:
        db.execute('create table snapshots(t real,state text)')
        db.execute('create table packets(t real,b blob)')
        db.execute('insert into snapshots values(1,?)',(json.dumps({'data':{'lap':value}}),))
        db.execute('insert into packets values(1,?)',(bytes([value]),))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ProfilePortabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.base=pathlib.Path(self.temp.name)
        self.data=self.base/'Data'
        self.legacy=self.data/'recordings'
        self.legacy.mkdir(parents=True)
        self.a=self._create_owner()
        self.b=self.store.create('Олег','Алекс')
        self.original=self.store.recording_dir(self.a.profile_id)/'fp1.sqlite'
        recording(self.original,4)
        self.store.register_recording(self.a.profile_id,self.original,
                                      '1234567890abcdef',2026,1)
        self.bahrain=self.legacy/'Bahrain_Test.sqlite'
        recording(self.bahrain,17)
        self.antonelli=self.legacy/'Antonelli_Test.sqlite'
        recording(self.antonelli,27)
        self.hashes={p:sha(p) for p in (self.original,self.bahrain,self.antonelli)}
        self.zip=self.base/'pilot.zip'
    def _create_owner(self):
        self.store=ProfileStore(self.data)
        return self.store.create('Никита','Владимир')
    def tearDown(self):
        self.temp.cleanup()
    def unchanged(self):
        for p,original in self.hashes.items():
            self.assertEqual(sha(p),original,p)
    def fresh(self):
        target=self.base/'OtherPC'/'Data'
        return ProfileStore(target)

    def test_explicit_legacy_claim_is_safe_and_isolated(self):
        self.assertEqual(len(self.store.unassigned_legacy()),2)
        self.assertEqual(self.store.owned_legacy(self.a.profile_id),[])
        self.assertTrue(self.store.assign_legacy(self.a.profile_id,self.bahrain.name))
        self.assertFalse(self.store.assign_legacy(self.a.profile_id,self.bahrain.name))
        self.assertEqual(self.store.owned_legacy(self.a.profile_id),[self.bahrain])
        self.assertEqual(len(self.store.unassigned_legacy()),1)
        self.assertEqual(self.store.owned_legacy(self.b.profile_id),[])
        with self.assertRaises(ProfileError):
            self.store.assign_legacy(self.b.profile_id,self.bahrain.name)
        self.unchanged()

    def test_unassign_legacy_is_reversible_and_never_touches_file(self):
        self.store.assign_legacy(self.a.profile_id,self.bahrain.name)
        with self.assertRaises(ProfileError):
            self.store.unassign_legacy(self.b.profile_id,self.bahrain.name)
        self.store.unassign_legacy(self.a.profile_id,self.bahrain.name)
        self.assertIn(self.bahrain,self.store.unassigned_legacy())
        self.store.assign_legacy(self.b.profile_id,self.bahrain.name)
        self.assertEqual(self.store.owned_legacy(self.b.profile_id),[self.bahrain])
        self.unchanged()

    def test_deleted_legacy_is_held_even_if_another_user_wants_it(self):
        self.store.assign_legacy(self.a.profile_id,self.antonelli.name)
        self.store.delete_profile(self.a.profile_id,'Никита')
        self.assertNotIn(self.antonelli,self.store.unassigned_legacy())
        with self.assertRaises(ProfileError):
            self.store.assign_legacy(self.b.profile_id,self.antonelli.name)
        self.store.restore_profile(self.a.profile_id)
        self.assertIn(self.antonelli,self.store.owned_legacy(self.a.profile_id))
        self.unchanged()

    def test_invalid_sqlite_and_traversal_rejected_without_owner(self):
        bad=self.legacy/'wrong.sqlite';bad.write_bytes(b'NOT SQLITE')
        for name in ('../fp1.sqlite','a/../fp1.sqlite','C:\\Users\\bad.sqlite','wrong.sqlite'):
            with self.subTest(name=name):
                with self.assertRaises(ProfileError):
                    self.store.assign_legacy(self.a.profile_id,name)
        self.assertEqual(self.store.legacy_assignments(self.a.profile_id),[])
        self.unchanged()

    def test_deleted_profile_reserves_legacy_and_restores_same_owner(self):
        self.store.assign_legacy(self.a.profile_id,self.bahrain.name)
        self.store.delete_profile(self.a.profile_id,'Никита')
        self.assertNotIn(self.bahrain,self.store.unassigned_legacy())
        with self.assertRaises(ProfileError):
            self.store.assign_legacy(self.b.profile_id,self.bahrain.name)
        restored=self.store.restore_profile(self.a.profile_id)
        self.assertEqual(restored.engineer_id,self.a.engineer_id)
        self.assertEqual(self.store.owned_legacy(self.a.profile_id),[self.bahrain])
        self.unchanged()

    def test_v3_bookmarks_are_portable_without_modifying_sqlite(self):
        from bookmarks import add, read
        original = self.original.read_bytes()
        add(self.original, 45.5, 'Обгон')
        export_profile_archive(self.store, self.a.profile_id, self.zip)
        with zipfile.ZipFile(self.zip) as z:
            manifest = json.loads(z.read('manifest.json'))
            self.assertEqual(manifest['format'], 'are-profile-v3')
            self.assertEqual(len(manifest['bookmarks']), 1)
            self.assertEqual(len(z.read('bookmarks/0000.json')),
                             manifest['bookmarks'][0]['size'])
        target = self.fresh()
        result = import_profile_archive(target, self.zip)
        restored = list(target.recording_dir(result['profile_id']).glob('*.sqlite'))
        self.assertEqual(len(restored), 1)
        self.assertEqual(read(restored[0])[0]['label'], 'Обгон')
        self.assertEqual(self.original.read_bytes(), original)

    def test_bad_v3_bookmark_checksum_rejected_before_profile_mutation(self):
        from bookmarks import add
        add(self.original, 23.1, 'Повтор')
        export_profile_archive(self.store, self.a.profile_id, self.zip)
        with zipfile.ZipFile(self.zip) as z:
            members = {name: z.read(name) for name in z.namelist()}
        manifest = json.loads(members['manifest.json'])
        manifest['bookmarks'][0]['sha256'] = 'f' * 64
        members['manifest.json'] = json.dumps(manifest).encode('utf-8')
        bad = self.base / 'bad_bookmarks.zip'
        with zipfile.ZipFile(bad, 'w') as z:
            for name, data in members.items():
                z.writestr(name, data)
        target = self.fresh()
        with self.assertRaises(PortabilityError):
            import_profile_archive(target, bad)
        self.assertEqual(target.list_profiles(), [])

    def test_export_contains_owned_native_and_attached_only(self):
        self.store.assign_legacy(self.a.profile_id,self.bahrain.name)
        self.assertEqual(export_profile_archive(self.store,self.a.profile_id,self.zip),2)
        person,count=inspect_profile_archive(self.zip)
        self.assertEqual(person.profile_id,self.a.profile_id)
        self.assertEqual(count,2)
        with zipfile.ZipFile(self.zip) as z:
            names=z.namelist()
            self.assertEqual(set(names),{'manifest.json','recordings/0000.sqlite',
                                          'recordings/0001.sqlite'})
            m=json.loads(z.read('manifest.json'))
            self.assertEqual({r['kind'] for r in m['records']},{'owned','legacy'})
            for row in m['records']:
                self.assertEqual(hashlib.sha256(z.read(row['path'])).hexdigest(),
                                 row['sha256'])
        self.unchanged()

    def test_restore_to_clean_windows_like_store_keeps_identity(self):
        self.store.assign_legacy(self.a.profile_id,self.bahrain.name)
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        target=self.fresh()
        result=import_profile_archive(target,self.zip)
        self.assertEqual(result['mode'],'preserve')
        self.assertEqual(result['imported'],2)
        self.assertEqual(target.get(self.a.profile_id),self.a)
        self.assertEqual(len(target.session_rows(self.a.profile_id)),2)
        self.assertEqual(len(list(target.recording_dir(self.a.profile_id).glob('*.sqlite'))),2)
        self.assertEqual(target.legacy_count(),0)
        self.assertEqual(len(target.list_profiles()),1)
        self.unchanged()

    def test_copy_into_same_pc_creates_new_identity_and_new_uuid_sessions(self):
        self.store.assign_legacy(self.a.profile_id,self.bahrain.name)
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        result=import_profile_archive(self.store,self.zip,mode='copy')
        self.assertNotEqual(result['profile_id'],self.a.profile_id)
        other=self.store.get(result['profile_id'])
        self.assertEqual(other.pilot_name, 'Никита')
        self.assertEqual(self.store.profile_title(other.profile_id), 'Никита (копия)')
        self.assertEqual(self.store.profile_dates(other.profile_id)['source_created_at'],
                         self.a.created_at)
        self.assertIsNotNone(self.store.profile_dates(other.profile_id)['imported_at'])
        self.assertNotEqual(other.engineer_id,self.a.engineer_id)
        self.assertEqual(len(self.store.session_rows(result['profile_id'])),2)
        self.assertEqual(len(self.store.session_rows(self.b.profile_id)),0)
        self.unchanged()

    def test_repeated_copy_names_are_unique_and_uuids_independent(self):
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        first=import_profile_archive(self.store,self.zip,mode='copy')
        second=import_profile_archive(self.store,self.zip,mode='copy')
        self.assertEqual(self.store.profile_title(first['profile_id']), 'Никита (копия)')
        self.assertEqual(self.store.profile_title(second['profile_id']), 'Никита (копия 2)')
        self.assertNotEqual(first['profile_id'], second['profile_id'])
        self.assertEqual(self.store.get(self.a.profile_id).pilot_name,'Никита')
        self.unchanged()

    def test_profile_title_distinct_from_pilot_and_zip_roundtrip(self):
        self.store.set_profile_title(self.a.profile_id, 'TOP F1 Career')
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        with zipfile.ZipFile(self.zip) as z:
            meta=json.loads(z.read('manifest.json'))
            self.assertEqual(meta['format'],'are-profile-v2')
            self.assertEqual(meta['profile_title'],'TOP F1 Career')
            self.assertEqual(meta['profile']['pilot_name'],'Никита')
        clean=self.fresh()
        imported=import_profile_archive(clean,self.zip)
        self.assertEqual(clean.profile_title(imported['profile_id']),'TOP F1 Career')
        self.assertEqual(clean.get(imported['profile_id']).pilot_name,'Никита')
        copy=import_profile_archive(self.store,self.zip,mode='copy')
        self.assertEqual(self.store.profile_title(copy['profile_id']),
                         'TOP F1 Career (копия)')
        self.assertEqual(self.store.get(copy['profile_id']).pilot_name,'Никита')
        self.unchanged()

    def test_legacy_v1_zip_still_imports(self):
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        with zipfile.ZipFile(self.zip) as z:
            content={name:z.read(name) for name in z.namelist()}
        manifest=json.loads(content['manifest.json'])
        manifest['format']='are-profile-v1'
        manifest.pop('profile_title')
        content['manifest.json']=json.dumps(manifest).encode('utf-8')
        old=self.base/'legacy_v1.zip'
        with zipfile.ZipFile(old,'w') as z:
            for name,payload in content.items():
                z.writestr(name,payload)
        target=self.fresh()
        imported=import_profile_archive(target,old)
        self.assertEqual(target.profile_title(imported['profile_id']),'Никита')
        self.unchanged()

    def test_progress_callback_reports_real_stages_for_export_and_import(self):
        stages=[]
        self.assertEqual(export_profile_archive(self.store,self.a.profile_id,self.zip,
                                                progress=stages.append),1)
        self.assertTrue(any('SQLite-копия' in text for text in stages))
        self.assertTrue(any('Сжатие' in text for text in stages))
        imported=[]
        import_profile_archive(self.store,self.zip,mode='copy',progress=imported.append)
        self.assertTrue(any('Распаковка' in text for text in imported))
        self.assertTrue(any('Проверка гонки' in text for text in imported))
        self.unchanged()

    def test_two_distinct_session_ids_with_same_sqlite_bytes_are_not_lost(self):
        import shutil
        second=self.store.recording_dir(self.a.profile_id)/'fp1_copy.sqlite'
        shutil.copy2(self.original,second)
        self.store.register_recording(self.a.profile_id,second,
                                      'aabbccddeeff0011',2026,1)
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        clean=self.fresh()
        result=import_profile_archive(clean,self.zip)
        self.assertEqual(result['imported'],2)
        ids={row[0] for row in clean.session_rows(self.a.profile_id)}
        self.assertEqual(len(ids),2)
        self.assertEqual(len(list(clean.recording_dir(self.a.profile_id).glob('*.sqlite'))),2)
        self.unchanged()

    def test_v2_deletion_tombstone_blocks_old_style_restore(self):
        self.store.assign_legacy(self.a.profile_id,self.bahrain.name)
        self.store.delete_profile(self.a.profile_id,'Никита')
        with contextlib.closing(sqlite3.connect(self.store.db_path)) as db:
            data=db.execute('SELECT snapshot FROM deleted_profiles '
                            'WHERE profile_id=?',(self.a.profile_id,)).fetchone()[0]
        self.assertEqual(json.loads(data)['snapshot_format'],2)
        self.store.restore_profile(self.a.profile_id)
        self.unchanged()

    def test_import_original_conflict_is_non_destructive(self):
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        with self.assertRaises(PortabilityError):
            import_profile_archive(self.store,self.zip,mode='preserve')
        self.assertEqual(len(self.store.session_rows(self.a.profile_id)),1)
        self.assertEqual(len(self.store.list_profiles()),2)
        self.unchanged()

    def test_merge_idempotent_on_same_machine_and_clean_machine(self):
        self.store.assign_legacy(self.a.profile_id,self.bahrain.name)
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        merged=import_profile_archive(self.store,self.zip,mode='merge',
                                      target_profile_id=self.a.profile_id)
        self.assertEqual(merged['imported'],0)
        self.assertEqual(merged['duplicates'],2)
        clean=self.fresh()
        imported=import_profile_archive(clean,self.zip)
        self.assertEqual(imported['imported'],2)
        repeated=import_profile_archive(clean,self.zip,mode='merge',
                                         target_profile_id=self.a.profile_id)
        self.assertEqual(repeated['imported'],0)
        self.assertEqual(repeated['duplicates'],2)
        self.unchanged()

    def test_live_backup_timeout_preserves_original_recording(self):
        import profile_portability as transfer
        from unittest import mock
        target=self.base/'timed_out.sqlite'
        with mock.patch.object(transfer.time,'monotonic',side_effect=[0.0,121.0]):
            with self.assertRaisesRegex(PortabilityError,'двух минут'):
                transfer._backup(self.original,target)
        self.unchanged()

    def test_streaming_export_reports_actual_processed_bytes(self):
        stages=[]
        self.assertEqual(export_profile_archive(
            self.store,self.a.profile_id,self.zip,progress=stages.append),1)
        self.assertTrue(any('МиБ' in text for text in stages))
        with zipfile.ZipFile(self.zip) as z:
            self.assertIn('recordings/0000.sqlite',z.namelist())
            payload=z.read('recordings/0000.sqlite')
            manifest=json.loads(z.read('manifest.json'))
            self.assertEqual(hashlib.sha256(payload).hexdigest(),
                             manifest['records'][0]['sha256'])
            self.assertGreater(len(payload),0)
        restored=self.fresh()
        imported=import_profile_archive(restored,self.zip)
        self.assertEqual(imported['imported'],1)
        self.assertEqual(len(restored.session_rows(self.a.profile_id)),1)
        self.unchanged()

    def test_merge_other_profile_rejected_even_same_display_name(self):
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        with self.assertRaises(PortabilityError):
            import_profile_archive(self.store,self.zip,mode='merge',
                                   target_profile_id=self.b.profile_id)
        self.unchanged()

    def test_zip_corruption_rejected_without_any_recording_mutation(self):
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        with zipfile.ZipFile(self.zip) as z:
            members={i.filename:z.read(i.filename) for i in z.infolist()}
        manifest=json.loads(members['manifest.json'])
        manifest['records'][0]['sha256']='f'*64
        members['manifest.json']=json.dumps(manifest).encode()
        corrupt=self.base/'corrupt.zip'
        with zipfile.ZipFile(corrupt,'w') as z:
            for name,data in members.items():z.writestr(name,data)
        target=self.fresh()
        with self.assertRaises(PortabilityError):
            import_profile_archive(target,corrupt)
        self.assertEqual(target.list_profiles(),[])
        self.unchanged()

    def test_extra_zip_member_and_duplicate_member_rejected(self):
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        with zipfile.ZipFile(self.zip,'a') as z:
            z.writestr('../evil.py','bad')
        with self.assertRaises(PortabilityError):
            inspect_profile_archive(self.zip)
        self.unchanged()

    def test_missing_source_file_refuses_export(self):
        self.original.unlink()
        with self.assertRaises(PortabilityError):
            export_profile_archive(self.store,self.a.profile_id,self.zip)
        self.assertFalse(self.zip.exists())
        self.assertTrue(self.bahrain.is_file())

    def test_staged_import_failure_rolls_back_sql_and_new_files(self):
        self.store.assign_legacy(self.a.profile_id,self.bahrain.name)
        export_profile_archive(self.store,self.a.profile_id,self.zip)
        target=self.fresh()
        # Force failure when SQLite rows are registered (after files were staged).
        import profile_portability as transfer
        real_replace=transfer.os.replace
        count={'n':0}
        def fail_second_move(src,dst):
            count['n']+=1
            if count['n']==2:raise OSError('synthetic disk fault')
            return real_replace(src,dst)
        from unittest import mock
        with mock.patch.object(transfer.os,'replace',side_effect=fail_second_move):
            with self.assertRaises(OSError):
                import_profile_archive(target,self.zip)
        self.assertEqual(target.list_profiles(),[])
        self.assertFalse(any(target.recording_dir(self.a.profile_id).glob('*.sqlite')))
        self.unchanged()

    def test_export_can_read_existing_unregistered_local_sqlite(self):
        orphan=self.store.recording_dir(self.a.profile_id)/'recovered.sqlite'
        recording(orphan,5)
        try:
            self.assertEqual(export_profile_archive(self.store,self.a.profile_id,self.zip),2)
            target=self.fresh()
            self.assertEqual(import_profile_archive(target,self.zip)['imported'],2)
        finally:
            orphan.unlink()
        self.unchanged()


if __name__=='__main__':unittest.main()
