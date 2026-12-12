import base64
import hashlib
import io
import json
import pathlib
import tempfile
import unittest
import zipfile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from updater import safe_install as mod
from updater import staged_download as verifier


def make_package(version):
    data = {n: ('# test module '+n+' '+version+'\n').encode() if n.endswith('.py') else (n + version).encode() for n in verifier.ALLOWED_MEMBERS if n != 'version.json'}
    meta = {'product':'AI Race Engineer', 'version':version, 'data_schema':1,
            'sha256':{k:hashlib.sha256(v).hexdigest() for k,v in data.items()}}
    data['version.json'] = json.dumps(meta).encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        for name,value in data.items():z.writestr(name,value)
    return out.getvalue(),data


def add_old(base, version='0.4.0'):
    _, files = make_package(version)
    hashes = {n: hashlib.sha256(b).hexdigest() for n,b in files.items()}
    key=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()[:20]
    folder = base/'versions'/key
    folder.mkdir(parents=True)
    for name,value in files.items(): (folder/name).write_bytes(value)
    (folder/'manifest.json').write_text(json.dumps({'version':version,'legacy':False,'entry':'race.py','hashes':hashes}))
    (base/'active-version.txt').write_text(key)
    return key


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.base=pathlib.Path(self.temp.name)
        self.old=add_old(self.base)
        (self.base/'Data'/'recordings').mkdir(parents=True)
        (self.base/'Data'/'recordings'/'important.sqlite').write_bytes(b'NEVER TOUCH THIS')
        self.private=Ed25519PrivateKey.generate()
        pub=self.private.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        self.keys={'test-key':pub}
        self.package,self.files=make_package('0.5.0')
        self.path=self.base/'test.areupdate'
        self.path.write_bytes(self.package)
        self.signed={'product':'AI Race Engineer','tag':'v0.5.0','filename':verifier.PACKAGE_NAME,
                     'sha256':hashlib.sha256(self.package).hexdigest(),'size':len(self.package),
                     'key_id':'test-key','data_schema':1}
        self.sig()
    def tearDown(self): self.temp.cleanup()
    def sig(self):
        signature=base64.b64encode(self.private.sign(verifier.canonical_json(self.signed))).decode()
        self.manifest=json.dumps({'signed':self.signed,'signature':signature}).encode()
    def install(self,**kw):
        return mod.install_signed_package(self.path,self.manifest,self.keys,'v0.5.0',self.base,**kw)
    def assert_data(self):
        self.assertEqual((self.base/'Data'/'recordings'/'important.sqlite').read_bytes(),b'NEVER TOUCH THIS')
    def test_inert_staging_preserves_active_and_data(self):
        r=self.install()
        self.assertFalse(r['activated'])
        self.assertNotEqual(r['key'],self.old)
        self.assertEqual((self.base/'active-version.txt').read_text(),self.old)
        self.assert_data()
    def test_reject_activation_without_allowlist(self):
        with self.assertRaises(mod.InstallError): self.install(activate=True)
        self.assertEqual((self.base/'active-version.txt').read_text(),self.old)
        self.assert_data()
    def test_activation_and_rollback(self):
        result=self.install(activate=True,compatible_versions={'v0.5.0'})
        self.assertTrue(result['activated'])
        self.assertEqual((self.base/'active-version.txt').read_text(),result['key'])
        self.assertTrue((self.base/'versions'/self.old).exists())
        self.assertEqual(mod.rollback_last_activation(self.base),self.old)
        self.assertEqual((self.base/'active-version.txt').read_text(),self.old)
        self.assert_data()
    def test_no_accidental_rollback_toggle(self):
        self.install(activate=True,compatible_versions={'v0.5.0'})
        mod.rollback_last_activation(self.base)
        with self.assertRaises(mod.InstallError): mod.rollback_last_activation(self.base)
        self.assertEqual((self.base/'active-version.txt').read_text(),self.old)
        self.assert_data()
    def test_forbid_downgrade(self):
        current=self.base/'versions'/self.old/'version.json'
        # An inconsistent active version must fail closed.
        meta=json.loads(current.read_text()); meta['version']='0.6.0'
        current.write_text(json.dumps(meta))
        with self.assertRaises(mod.InstallError):
            self.install(activate=True,compatible_versions={'v0.5.0'})
        self.assertEqual((self.base/'active-version.txt').read_text(),self.old)
        self.assert_data()
    def test_failed_switch_leaves_active_unchanged(self):
        def fail(): raise RuntimeError('simulated sudden failure')
        with self.assertRaisesRegex(RuntimeError,'sudden'):
            self.install(activate=True,compatible_versions={'v0.5.0'},before_activation=fail)
        self.assertEqual((self.base/'active-version.txt').read_text(),self.old)
        self.assert_data()
    def test_reject_tampered_package(self):
        self.path.write_bytes(self.package+b'ATTACK')
        with self.assertRaises((verifier.UpdateSecurityError,mod.InstallError)):self.install()
        self.assertEqual((self.base/'active-version.txt').read_text(),self.old)
        self.assert_data()
    def test_reject_unsigned_manifest(self):
        doc=json.loads(self.manifest)
        doc['signed']['size']+=1
        self.manifest=json.dumps(doc).encode()
        with self.assertRaises(verifier.UpdateSecurityError):self.install()
        self.assertEqual((self.base/'active-version.txt').read_text(),self.old)
        self.assert_data()
    def test_repeated_install_is_idempotent(self):
        a=self.install()
        b=self.install()
        self.assertEqual(a['key'],b['key'])
        self.assert_data()
    def test_exclusive_manager_lock(self):
        with mod.manager_lock(self.base):
            with self.assertRaises(mod.InstallError): self.install()
        self.assert_data()
    def test_data_schema_mismatch(self):
        self.signed['data_schema']=2
        self.sig()
        with self.assertRaises(verifier.UpdateSecurityError):self.install()
        self.assert_data()
    def test_rollback_without_history(self):
        with self.assertRaises(mod.InstallError):mod.rollback_last_activation(self.base)
        self.assert_data()


if __name__=='__main__':unittest.main()
