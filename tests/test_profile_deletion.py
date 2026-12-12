"""v0.6.1 reversible profile deletion and engineer personality UX regression."""
import contextlib
import json
import pathlib
import sqlite3
import sys
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
from profiles import (PERSONAS, PERSONA_DESCRIPTIONS, PERSONA_EXAMPLES,
                      ProfileError, ProfileStore)


class ProfileDeletionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.data=pathlib.Path(self.temp.name)/'Data'
        self.legacy=self.data/'recordings'
        self.legacy.mkdir(parents=True)
        self.old=self.legacy/'bahrain.sqlite'
        self.old.write_bytes(b'UNCHANGED LEGACY CONTENT')
        self.store=ProfileStore(self.data)
        self.a=self.store.create('Никита','Владимир')
        self.b=self.store.create('Олег','Алекс',persona='спокойный')
        self.race=self.store.recording_dir(self.a.profile_id)/'race.sqlite'
        with contextlib.closing(sqlite3.connect(self.race)) as db,db:
            db.execute('create table packets(t real,b blob)')
            db.execute('create table snapshots(t real,state text)')
            db.execute('insert into snapshots values(1,?)',(json.dumps({'data':{'lap':1}}),))
        self.race_hash=self.race.read_bytes()
        self.store.register_recording(self.a.profile_id,self.race,
                                      '1234567890abcdef',2026,21)
    def tearDown(self):
        self.temp.cleanup()

    def test_exact_name_is_required_and_no_mutation_when_mismatched(self):
        for typed in ('','Никита ','никита','НИКИТА','Олег','Никита\n'):
            with self.subTest(value=typed):
                with self.assertRaises(ProfileError):
                    self.store.delete_profile(self.a.profile_id,typed)
        self.assertIsNotNone(self.store.get(self.a.profile_id))
        self.assertEqual(self.store.list_deleted(),[])
        self.assertEqual(self.race.read_bytes(),self.race_hash)
        self.assertEqual(self.old.read_bytes(),b'UNCHANGED LEGACY CONTENT')

    def test_delete_moves_only_registry_owner_into_recoverable_tombstone(self):
        deleted=self.store.delete_profile(self.a.profile_id,'Никита')
        self.assertEqual(deleted.sessions_count,1)
        self.assertEqual(self.store.get(self.a.profile_id),None)
        self.assertEqual(self.store.get(self.b.profile_id).engineer_name,'Алекс')
        self.assertEqual(self.store.sessions(self.b.profile_id),[])
        self.assertEqual(self.store.sessions(self.a.profile_id),[])
        self.assertEqual(self.store.active().profile_id,self.b.profile_id)
        self.assertEqual(len(self.store.list_profiles()),1)
        self.assertEqual(len(self.store.list_deleted()),1)
        self.assertEqual(self.race.read_bytes(),self.race_hash)
        self.assertEqual(self.old.read_bytes(),b'UNCHANGED LEGACY CONTENT')
        self.assertTrue(self.race.is_file())

    def test_restore_preserves_uuid_engineer_and_session_ownership(self):
        self.store.delete_profile(self.a.profile_id,'Никита')
        restored=self.store.restore_profile(self.a.profile_id)
        self.assertEqual(restored,self.a)
        self.assertEqual(len(self.store.sessions(self.a.profile_id)),1)
        self.assertEqual(self.store.list_deleted(),[])
        self.assertEqual(self.store.get(self.b.profile_id),self.b)
        self.assertEqual(self.race.read_bytes(),self.race_hash)
        self.assertEqual(self.old.read_bytes(),b'UNCHANGED LEGACY CONTENT')

    def test_deleted_profile_is_invisible_to_restarted_store(self):
        self.store.delete_profile(self.a.profile_id,'Никита')
        other_process=ProfileStore(self.data)
        self.assertEqual(len(other_process.list_profiles()),1)
        self.assertIsNone(other_process.get(self.a.profile_id))
        self.assertEqual(other_process.list_deleted()[0].engineer_name,'Владимир')
        self.assertEqual(other_process.restore_profile(self.a.profile_id),self.a)

    def test_multiple_profiles_same_name_use_uuid_not_string_identity(self):
        twin=self.store.create('Никита','Другой инженер')
        self.store.delete_profile(twin.profile_id,'Никита')
        self.assertEqual(self.store.get(self.a.profile_id).engineer_name,'Владимир')
        self.assertEqual(self.store.get(twin.profile_id),None)
        self.assertEqual(self.store.restore_profile(twin.profile_id).engineer_name,
                         'Другой инженер')

    def test_active_profile_change_when_last_profile_deleted(self):
        self.store.delete_profile(self.a.profile_id,'Никита')
        self.store.delete_profile(self.b.profile_id,'Олег')
        self.assertEqual(self.store.list_profiles(),[])
        self.assertIsNone(self.store.active())
        restored=self.store.restore_profile(self.b.profile_id)
        self.assertEqual(self.store.active().profile_id,restored.profile_id)
        self.assertEqual(self.race.read_bytes(),self.race_hash)

    def test_restore_missing_file_fails_without_losing_tombstone(self):
        self.store.delete_profile(self.a.profile_id,'Никита')
        self.race.unlink()
        with self.assertRaises(ProfileError):
            self.store.restore_profile(self.a.profile_id)
        self.assertIsNone(self.store.get(self.a.profile_id))
        self.assertEqual(len(self.store.list_deleted()),1)
        self.assertEqual(self.old.read_bytes(),b'UNCHANGED LEGACY CONTENT')
        self.race.write_bytes(self.race_hash)
        self.assertEqual(self.store.restore_profile(self.a.profile_id),self.a)

    def test_deleting_twice_is_rejected_without_overwriting_recovery(self):
        self.store.delete_profile(self.a.profile_id,'Никита')
        with self.assertRaises(ProfileError):
            self.store.delete_profile(self.a.profile_id,'Никита')
        self.assertEqual(self.store.restore_profile(self.a.profile_id),self.a)

    def test_old_schema_version_remains_1_for_rollback(self):
        self.store.delete_profile(self.a.profile_id,'Никита')
        with contextlib.closing(sqlite3.connect(self.store.db_path)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM profiles').fetchone()[0],1)

    def test_persona_descriptions_and_examples_are_nonempty_and_distinct(self):
        self.assertEqual(set(PERSONAS),set(PERSONA_DESCRIPTIONS))
        self.assertEqual(set(PERSONAS),set(PERSONA_EXAMPLES))
        self.assertEqual(len(set(PERSONA_DESCRIPTIONS.values())),len(PERSONAS))
        for p in PERSONAS:
            self.assertGreater(len(PERSONA_DESCRIPTIONS[p]),60)
            self.assertGreater(len(PERSONA_EXAMPLES[p]),30)

    def test_ui_contains_exact_confirmation_and_recovery(self):
        src=(ROOT/'app/ui/onboarding.py').read_text(encoding='utf-8')
        self.assertIn("state='normal' if typed.get() == person.pilot_name else 'disabled'",src)
        self.assertIn("if typed.get() != person.pilot_name:",src)
        self.assertIn("store.delete_profile(person.profile_id, typed.get())",src)
        self.assertIn("store.restore_profile(item.profile_id)",src)
        self.assertIn("if protected_profile_id == person.profile_id:",src)
        self.assertIn("style.bind('<<ComboboxSelected>>', describe)",src)
        self.assertIn("Пример будущей реплики",src)
        race=(ROOT/'app/race.py').read_text(encoding='utf-8')
        self.assertIn("protected_profile_id=identity.profile_id",race)

    def test_tampered_snapshot_blocks_restore(self):
        self.store.delete_profile(self.a.profile_id,'Никита')
        with contextlib.closing(sqlite3.connect(self.store.db_path)) as db,db:
            (raw,)=db.execute('SELECT snapshot FROM deleted_profiles '
                              'WHERE profile_id=?',(self.a.profile_id,)).fetchone()
            payload=json.loads(raw)
            payload['sessions'][0][2]='profiles/../other/recordings/race.sqlite'
            db.execute('UPDATE deleted_profiles SET snapshot=? WHERE profile_id=?',
                       (json.dumps(payload),self.a.profile_id))
        with self.assertRaises(ProfileError):
            self.store.restore_profile(self.a.profile_id)
        self.assertIsNone(self.store.get(self.a.profile_id))
        self.assertEqual(self.race.read_bytes(),self.race_hash)


if __name__=='__main__':unittest.main()
