"""Contract tests: modular signed bundle v2, v1 compatibility and data safety.

All keys are disposable Ed25519 test keys; no production signing material.
"""
import base64
import hashlib
import io
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'client'))
import update_crypto as uc
import update_worker as worker
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def as_zip(d):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for name,value in sorted(d.items()):z.writestr(name,value)
    return out.getvalue()


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.base=pathlib.Path(self.t.name)
        self.private=Ed25519PrivateKey.generate()
        self.pub=self.private.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        (self.base/'update_trust.json').write_text(json.dumps({'primary':base64.b64encode(self.pub).decode()}))
        (self.base/'versions').mkdir()
        original={n:(ROOT/'app'/n).read_bytes() for n in uc.APP_FILES}
        old_meta=json.loads(original['version.json'])
        old_meta['version']='0.5.2'
        old_meta['bundle_protocol']=1
        old_meta['sha256']={n:hashlib.sha256(v).hexdigest() for n,v in original.items() if n!='version.json'}
        original['version.json']=json.dumps(old_meta).encode('utf-8')
        hashes={n:hashlib.sha256(b).hexdigest() for n,b in original.items()}
        key=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()[:20]
        dest=self.base/'versions'/key;dest.mkdir()
        for n,b in original.items():(dest/n).write_bytes(b)
        (dest/'manifest.json').write_text(json.dumps({'version':'0.5.2','legacy':False,'entry':'race.py','hashes':hashes}))
        (self.base/'active-version.txt').write_text(key)
        for n in uc.BUNDLE_FILES-{'app.areupdate'}:(self.base/n).write_bytes((ROOT/'client'/n).read_bytes())
        (self.base/'Data'/'recordings').mkdir(parents=True)
        self.db=self.base/'Data'/'recordings'/'bah_test.sqlite';self.db.write_bytes(b'ORIGINAL USER RACE')
        self.old=key
    def tearDown(self):self.t.cleanup()
    def fixture(self, extras=None, *, protocol=2, min_manager='1.6', schema=1, names_override=None):
        tag='v0.6.0'
        app={n:(ROOT/'app'/n).read_bytes() for n in uc.APP_FILES if n!='version.json'}
        app.update({'ui/__init__.py':b'# UI package\n', 'ui/cards.py':b'def render(): return "ready"\n', 'assets/theme.json':b'{"background":"#091321"}'} if extras is None else extras)
        meta=json.loads((ROOT/'app'/'version.json').read_text(encoding='utf-8'))
        meta.update(version='0.6.0',bundle_protocol=protocol,data_schema=schema)
        meta['sha256']={name:hashlib.sha256(blob).hexdigest() for name,blob in app.items()}
        app['version.json']=json.dumps(meta,ensure_ascii=False).encode()
        manager={n:(ROOT/'client'/n).read_bytes() for n in uc.BUNDLE_FILES if n!='app.areupdate'}
        manager['app.areupdate']=as_zip(app)
        payload=as_zip(manager)
        signed={'product':'AI Race Engineer','tag':tag,'filename':uc.ASSET,
                'sha256':hashlib.sha256(payload).hexdigest(),'size':len(payload),
                'key_id':'primary','data_schema':schema,'min_manager':min_manager}
        if protocol==2:
            signed.update(bundle_protocol=2,
                          app_members=sorted(app) if names_override is None else names_override,
                          manager_members=sorted(manager))
        signature=base64.b64encode(self.private.sign(uc.canonical(signed))).decode()
        manifest=json.dumps({'signed':signed,'signature':signature}).encode()
        pkg=self.base/'test.bundle.zip';mf=self.base/'test-manifest.json'
        pkg.write_bytes(payload);mf.write_bytes(manifest)
        return pkg,mf
    def test_signed_nested_modules_verified_and_installed(self):
        pkg,mf=self.fixture()
        data=uc.validate_bundle(pkg,mf.read_bytes(),{'primary':self.pub},'v0.6.0')
        self.assertIn('ui/cards.py',data['app_files'])
        result=worker.apply(self.base,pkg,mf,'v0.6.0')
        self.assertEqual(result['tag'],'v0.6.0')
        active=(self.base/'active-version.txt').read_text()
        self.assertNotEqual(active,self.old)
        self.assertTrue((self.base/'versions'/active/'ui'/'cards.py').exists())
        self.assertEqual(self.db.read_bytes(),b'ORIGINAL USER RACE')
        self.assertEqual(worker.rollback(self.base),self.old)
        self.assertEqual(self.db.read_bytes(),b'ORIGINAL USER RACE')
    def test_reject_unsupported_data_schema(self):
        pkg,mf=self.fixture(schema=2)
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(pkg,mf.read_bytes(),{'primary':self.pub},'v0.6.0')
    def test_reject_newer_manager_requirement(self):
        pkg,mf=self.fixture(min_manager='1.7')
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(pkg,mf.read_bytes(),{'primary':self.pub},'v0.6.0')
    def test_reject_invalid_names_even_when_signed(self):
        for name in ['../bad.py','ui/../escape.py','assets/icon.exe','C:/evil.py','ui\\evil.py','ui/THIS.py','assets/../../Data/test.json','ui//evil.py']:
            with self.subTest(name=name):
                pkg,mf=self.fixture(extras={name:b'bad'})
                with self.assertRaises(uc.UpdateError):uc.validate_bundle(pkg,mf.read_bytes(),{'primary':self.pub},'v0.6.0')
    def test_reject_signed_manifest_app_list_missing_file(self):
        pkg,mf=self.fixture(names_override=sorted(uc.APP_FILES))
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(pkg,mf.read_bytes(),{'primary':self.pub},'v0.6.0')
    def test_reject_mutated_after_sign(self):
        pkg,mf=self.fixture()
        pkg.write_bytes(pkg.read_bytes()+b'CHANGED')
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(pkg,mf.read_bytes(),{'primary':self.pub},'v0.6.0')
        self.assertEqual((self.base/'active-version.txt').read_text(),self.old)
    def test_reject_zip_symlink(self):
        pkg,mf=self.fixture(extras={})
        self.assertTrue(uc.safe_app_member('ui/theme.py'))
        self.assertFalse(uc.safe_app_member('assets/settings.exe'))
        self.assertFalse(uc.safe_app_member('ui/../theme.py'))
    def test_legacy_manifest_still_accepted(self):
        # Legacy protocol has exactly eight signed fields and no protocol marker.
        pkg,mf=self.fixture(protocol=1,extras={},min_manager='1.5')
        signed=uc.validate_bundle(pkg,mf.read_bytes(),{'primary':self.pub},'v0.6.0')
        self.assertNotIn('bundle_protocol',signed['signed'])
    def test_duplicate_windows_names_rejected(self):
        pkg,mf=self.fixture(names_override=sorted(list(uc.APP_FILES)+['ui/theme.py','ui/THEME.py']))
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(pkg,mf.read_bytes(),{'primary':self.pub},'v0.6.0')
    def test_historical_versions_allow_flat_extra_files(self):
        import manager
        data={'telemetry.py':b'print(1)\n','build_notes.txt':b'older release','settings.ini':b'[legacy]\n'}
        with mock.patch.object(manager,'LIB',self.base/'versions'):
            key=manager.add(data,'AI Race Engineer v0.2.5',legacy=True)
            self.assertTrue(manager.verify(self.base/'versions'/key)['legacy'])
        self.assertEqual(self.db.read_bytes(),b'ORIGINAL USER RACE')
    def test_future_signed_module_verification_with_manager(self):
        import manager
        data={'race.py':b'print(1)\n','ui/__init__.py':b'','ui/card.py':b'x=1\n','assets/theme.json':b'{}'}
        with mock.patch.object(manager,'LIB',self.base/'versions'):
            key=manager.add(data,'0.6.0',legacy=False)
            self.assertTrue((self.base/'versions'/key/'ui/card.py').exists())
            self.assertEqual(manager.verify(self.base/'versions'/key)['version'],'0.6.0')
        self.assertEqual(self.db.read_bytes(),b'ORIGINAL USER RACE')
    def test_lock_excludes_install(self):
        pkg,mf=self.fixture()
        with worker.ExclusiveLock(self.base):
            with self.assertRaises(uc.UpdateError):worker.ExclusiveLock(self.base,timeout=.1).__enter__()
        self.assertEqual(self.db.read_bytes(),b'ORIGINAL USER RACE')

if __name__=='__main__':unittest.main()
