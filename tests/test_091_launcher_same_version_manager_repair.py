"""BUGARE #39: real Ed25519-signed same-version manager repair.

Uses a disposable installation and ephemeral key. No live Data, real Github
downloads, user's installed launcher or release assets are modified.
"""
import base64
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'client'))
from test_autoupdater import bundle
import update_crypto as crypto
import update_worker as worker
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


class SameVersionManagerRepairTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base=pathlib.Path(self.temp.name)
        private=Ed25519PrivateKey.generate()
        public=private.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        (self.base/'update_trust.json').write_text(json.dumps(
            {'primary':base64.b64encode(public).decode()}),encoding='utf-8')
        pkg,manifest=bundle(private)
        self.archive=self.base/'signed.bundle'
        self.manifest=self.base/'signed.json'
        self.archive.write_bytes(pkg)
        self.manifest.write_bytes(manifest)
        verified=crypto.validate_bundle(
            self.archive,manifest,{'primary':public},'v0.8.4')
        self.key=worker.prepare_new_version(self.base,verified,'v0.8.4')
        (self.base/'active-version.txt').write_text(self.key,encoding='ascii')
        self.manager=self.base/'manager.py'
        self.manager.write_bytes(b"LAUNCHER_VERSION='1.7.0'\n")
        self.data=self.base/'Data'/'recordings'
        self.data.mkdir(parents=True)
        self.record=self.data/'private.sqlite'
        self.record.write_bytes(b'KEEP-USER-RACE')
        self.before=hashlib.sha256(self.record.read_bytes()).hexdigest()

    def test_signed_same_version_repair_keeps_active_app_and_recordings(self):
        old=self.manager.read_bytes()
        with mock.patch.object(worker,'selftest_manager',return_value=None):
            result=worker.repair_manager_only(
                self.base,self.archive,self.manifest,'v0.8.4')
        self.assertTrue(result['manager_only'])
        self.assertEqual((self.base/'active-version.txt').read_text(),self.key)
        self.assertEqual(worker.verify_present(self.base),self.key)
        self.assertIn(b"LAUNCHER_VERSION='1.8.0'",self.manager.read_bytes())
        self.assertNotEqual(old,self.manager.read_bytes())
        self.assertEqual(hashlib.sha256(self.record.read_bytes()).hexdigest(),self.before)
        self.assertFalse((self.base/'Data'/'registry.sqlite').exists())
        metadata=json.loads((pathlib.Path(result['backup'])/'update.json').read_text())
        self.assertEqual(metadata['kind'],'manager-only-repair')
        self.assertEqual(metadata['from'],metadata['to'])
        self.assertEqual(metadata['from'],self.key)

    def test_bad_signature_fails_without_touching_old_manager_or_data(self):
        source=self.manager.read_bytes()
        payload=json.loads(self.manifest.read_text())
        payload['signed']['size']+=1
        self.manifest.write_text(json.dumps(payload),encoding='utf-8')
        with self.assertRaises(crypto.UpdateError):
            worker.repair_manager_only(self.base,self.archive,self.manifest,'v0.8.4')
        self.assertEqual(self.manager.read_bytes(),source)
        self.assertEqual((self.base/'active-version.txt').read_text(),self.key)
        self.assertEqual(hashlib.sha256(self.record.read_bytes()).hexdigest(),self.before)

    def test_failed_manager_healthcheck_rolls_back_atomically(self):
        original=self.manager.read_bytes()
        with mock.patch.object(worker,'selftest_manager',side_effect=worker.UpdateError('test failure')):
            with self.assertRaises(worker.UpdateError):
                worker.repair_manager_only(self.base,self.archive,self.manifest,'v0.8.4')
        self.assertEqual(self.manager.read_bytes(),original)
        self.assertEqual((self.base/'active-version.txt').read_text(),self.key)
        self.assertEqual(hashlib.sha256(self.record.read_bytes()).hexdigest(),self.before)

    def test_wrong_version_rejected_before_any_manager_changes(self):
        original=self.manager.read_bytes()
        with self.assertRaises(worker.UpdateError):
            worker.repair_manager_only(self.base,self.archive,self.manifest,'v0.8.3')
        self.assertEqual(self.manager.read_bytes(),original)
        self.assertEqual((self.base/'active-version.txt').read_text(),self.key)


if __name__=='__main__':
    unittest.main()
