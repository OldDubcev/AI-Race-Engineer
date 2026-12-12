"""Profile Identity regression; all tests use temporary Data directories."""
import contextlib
import pathlib
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
from profiles import ProfileStore,ProfileError,PERSONAS
from replay import Archive,library


class ProfileIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.data=pathlib.Path(self.temp.name)/'Data'
        self.legacy=self.data/'recordings'
        self.legacy.mkdir(parents=True)
        self.legacy_db=self.legacy/'legacy_bahrain.sqlite'
        with contextlib.closing(sqlite3.connect(self.legacy_db)) as db, db:
            db.execute('create table snapshots(t real,state text)')
            db.execute('create table packets(t real,b blob)')
            db.execute("insert into snapshots values(1,'{}')")
        self.legacy_bytes=self.legacy_db.read_bytes()
        self.store=ProfileStore(self.data)
    def tearDown(self):
        self.temp.cleanup()
    def test_create_two_independent_pilots_and_engineers(self):
        a=self.store.create('Никита','Владимир')
        b=self.store.create('Друг','Алекс',persona='спокойный')
        self.assertNotEqual(a.profile_id,b.profile_id)
        self.assertNotEqual(a.engineer_id,b.engineer_id)
        self.assertEqual(self.store.active().engineer_name,'Владимир')
        self.assertEqual(self.store.choose(b.profile_id).engineer_name,'Алекс')
        self.assertEqual(len(self.store.list_profiles()),2)
        self.assertTrue(self.store.recording_dir(b.profile_id).exists())
        self.assertFalse(any(self.store.recording_dir(b.profile_id).glob('*.sqlite')))
        self.assertEqual(self.legacy_db.read_bytes(),self.legacy_bytes)
    def test_ids_are_immutable_when_renaming_engineer(self):
        a=self.store.create('Никита','Владимир')
        changed=self.store.update_engineer(a.profile_id,'Вольф','эмоциональный')
        self.assertEqual(changed.engineer_id,a.engineer_id)
        self.assertEqual(changed.profile_id,a.profile_id)
        self.assertEqual(changed.engineer_name,'Вольф')
        self.assertEqual(changed.persona,'эмоциональный')
        self.assertEqual(self.legacy_db.read_bytes(),self.legacy_bytes)
    def test_profile_display_dates_and_atomic_rename(self):
        a=self.store.create('Никита','Владимир')
        initial=self.store.profile_dates(a.profile_id)
        self.assertEqual(initial['created_at'],a.created_at)
        self.assertEqual(initial['updated_at'],a.created_at)
        edited=self.store.update_profile_details(a.profile_id,'Никита (копия)',
                                                   'Вольф','спокойный')
        self.assertEqual(edited.profile_id,a.profile_id)
        self.assertEqual(edited.engineer_id,a.engineer_id)
        self.assertEqual(edited.pilot_name,'Никита (копия)')
        self.assertEqual(edited.engineer_name,'Вольф')
        self.assertIsNotNone(self.store.profile_dates(a.profile_id)['updated_at'])
        with self.assertRaises(ProfileError):
            self.store.update_profile_details(a.profile_id,'X','Олег','живой')
        self.assertEqual(self.store.get(a.profile_id).pilot_name,'Никита (копия)')
        self.store.delete_profile(a.profile_id,'Никита (копия)')
        restored=self.store.restore_profile(a.profile_id)
        self.assertEqual(restored.pilot_name,'Никита (копия)')
        self.assertEqual(self.store.profile_dates(a.profile_id)['created_at'],
                         initial['created_at'])
        self.assertEqual(self.legacy_db.read_bytes(),self.legacy_bytes)

    def test_profile_title_and_pilot_are_independent(self):
        who=self.store.create('Никита','Владимир',profile_title='TOP F1 Career')
        self.assertEqual(self.store.profile_title(who.profile_id),'TOP F1 Career')
        self.assertEqual(who.pilot_name,'Никита')
        edited=self.store.update_profile_details(
            who.profile_id,'Никита','Владимир','живой','Championship 2027')
        self.assertEqual(edited.pilot_name,'Никита')
        self.assertEqual(self.store.profile_title(who.profile_id),'Championship 2027')
        self.store.delete_profile(who.profile_id,'Никита')
        restored=self.store.restore_profile(who.profile_id)
        self.assertEqual(restored.profile_id,who.profile_id)
        self.assertEqual(self.store.profile_title(who.profile_id),'Championship 2027')

    def test_does_not_inherit_vladimir_into_new_profile(self):
        a=self.store.create('Никита','Владимир')
        b=self.store.create('Олег','Алекс')
        self.assertNotEqual(self.store.get(b.profile_id).engineer_name,
                            self.store.get(a.profile_id).engineer_name)
    def test_active_persists_between_restarts(self):
        a=self.store.create('Никита','Владимир')
        b=self.store.create('Олег','Алекс')
        self.store.choose(b.profile_id)
        second=ProfileStore(self.data)
        self.assertEqual(second.active().profile_id,b.profile_id)
        self.assertEqual(second.get(a.profile_id).engineer_name,'Владимир')
    def test_legacy_is_not_automatically_assigned(self):
        a=self.store.create('Никита','Владимир')
        self.assertEqual(self.store.legacy_count(),1)
        self.assertEqual(self.store.sessions(a.profile_id),[])
        self.assertEqual(self.legacy_db.read_bytes(),self.legacy_bytes)
        self.assertFalse(any(self.store.recording_dir(a.profile_id).glob('*.sqlite')))
    def test_recording_owner_is_profile_not_game_driver(self):
        a=self.store.create('Никита','Владимир')
        b=self.store.create('Олег','Алекс')
        p=self.store.recording_dir(a.profile_id)/'recording.sqlite'
        p.write_bytes(b'PLACEHOLDER')
        self.store.register_recording(a.profile_id,p,'1234567890abcdef',2026,21)
        self.assertEqual(len(self.store.sessions(a.profile_id)),1)
        self.assertEqual(self.store.sessions(b.profile_id),[])
        self.store.register_recording(a.profile_id,p,'1234567890abcdef',2026,21)
        self.assertEqual(len(self.store.sessions(a.profile_id)),1)
        with self.assertRaises(ProfileError):
            self.store.register_recording(b.profile_id,p,'1234567890abcdef',2026,21)
        self.assertEqual(self.legacy_db.read_bytes(),self.legacy_bytes)
    def test_recording_path_from_legacy_or_other_profile_is_rejected(self):
        a=self.store.create('Никита','Владимир')
        b=self.store.create('Олег','Алекс')
        p=self.store.recording_dir(b.profile_id)/'other.sqlite'
        with self.assertRaises(ProfileError):
            self.store.register_recording(a.profile_id,p,'1234567890abcdef',2026,0)
        with self.assertRaises(ProfileError):
            self.store.register_recording(a.profile_id,self.legacy_db,'1234567890abcdef',2026,0)
    def test_invalid_profiles_do_not_create(self):
        for name,eng,persona in [('', 'Владимир','живой'),('Олег','','живой'),
                                ('Олег','Владимир','сверхразум'),('A','Владимир','живой')]:
            with self.subTest(name=name,eng=eng,persona=persona):
                with self.assertRaises(ProfileError):self.store.create(name,eng,persona)
        self.assertEqual(self.store.list_profiles(),[])
    def test_unknown_profile_and_uuid_traversal(self):
        with self.assertRaises(ProfileError):self.store.choose('../other')
        with self.assertRaises(ProfileError):self.store.recording_dir('../evil',create=True)
        with self.assertRaises(ProfileError):self.store.recording_dir('1'*36,create=True)
        self.assertFalse((self.data.parent/'evil').exists())
    def test_persona_and_language_stored_locally(self):
        self.assertEqual(PERSONAS,('спокойный','живой','эмоциональный'))
        a=self.store.create('Никита','Владимир',persona='эмоциональный')
        self.assertEqual(self.store.get(a.profile_id).language,'ru')
        self.assertEqual(self.store.get(a.profile_id).persona,'эмоциональный')
    def test_unknown_registry_schema_refused_without_migration(self):
        self.store.db_path.unlink()
        with contextlib.closing(sqlite3.connect(self.store.db_path)) as db, db:
            db.execute('pragma user_version=9')
        with self.assertRaises(ProfileError):ProfileStore(self.data)
        self.assertEqual(self.legacy_db.read_bytes(),self.legacy_bytes)
    def test_legacy_session_is_not_owned_by_new_profile(self):
        a=self.store.create('Никита','Владимир')
        root=self.store.recording_dir(a.profile_id)
        arc=Archive(root)
        payload=bytearray(29)
        payload[7:15]=bytes.fromhex('1234567890abcdef')
        arc.add(bytes(payload),0.0)
        self.store.register_recording(a.profile_id,arc.path,'1234567890abcdef',2026,21)
        arc.snapshot(1.0,{'data':{'lap':1},'field':{},'idx':21})
        arc.close()
        self.assertEqual(len(library(root)),1)
        self.assertEqual(self.store.legacy_count(),1)
        self.assertEqual(self.legacy_db.read_bytes(),self.legacy_bytes)
    def test_no_cloud_api_or_plaintext_password(self):
        import inspect
        import profiles
        src=inspect.getsource(profiles)
        self.assertNotIn('api.openai.com',src)
        self.assertNotIn('password_hash',src)
    def test_future_context_columns_are_explicitly_unknown(self):
        a=self.store.create('Никита','Владимир')
        p=self.store.recording_dir(a.profile_id)/'one.sqlite'
        p.write_bytes(b'BYTES')
        self.store.register_recording(a.profile_id,p,'1234567890abcdef',2026,21)
        with contextlib.closing(sqlite3.connect(self.store.db_path)) as db, db:
            row=db.execute('SELECT game_context_id,career_save_id,car_spec_id '
                           'FROM sessions').fetchone()
        self.assertEqual(row,(None,None,None))


if __name__=='__main__':unittest.main()
