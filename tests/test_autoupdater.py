import base64,hashlib,io,json,os,pathlib,shutil,sys,tempfile,unittest,zipfile
from unittest import mock
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'client'))
import update_crypto as uc
import update_center as center
import update_worker as worker
TEST_TAG='v'+json.loads((ROOT/'app/version.json').read_text(encoding='utf-8'))['version']
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat


def bundle(priv,tag=TEST_TAG):
    meta=json.loads((ROOT/'app'/'version.json').read_text(encoding='utf-8'))
    protocol=meta.get('bundle_protocol',1)
    members=uc.APP_FILES if protocol==1 else frozenset(meta['sha256'])|{'version.json'}
    app={n:(ROOT/'app'/n).read_bytes() for n in members}
    if tag!=TEST_TAG:
        d=json.loads(app['version.json']);d['version']=tag[1:];app['version.json']=json.dumps(d).encode()
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,b in app.items():z.writestr(n,b)
    files={'app.areupdate':buf.getvalue()}
    for n in uc.BUNDLE_FILES-{'app.areupdate'}:files[n]=(ROOT/'client'/n).read_bytes()
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,b in files.items():z.writestr(n,b)
    pkg=buf.getvalue()
    signed={'product':'AI Race Engineer','tag':tag,'filename':uc.ASSET,'sha256':hashlib.sha256(pkg).hexdigest(),'size':len(pkg),'key_id':'primary','data_schema':1,'min_manager':'1.5' if protocol==1 else '1.6'}
    if protocol==2:
        signed.update(bundle_protocol=2,app_members=sorted(app),manager_members=sorted(files))
    signature=base64.b64encode(priv.sign(uc.canonical(signed))).decode()
    manifest=json.dumps({'signed':signed,'signature':signature}).encode()
    return pkg,manifest

class TestAutoUpdate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.base=pathlib.Path(self.tmp.name)
        self.key=Ed25519PrivateKey.generate()
        self.pub=self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        (self.base/'update_trust.json').write_text(json.dumps({'primary':base64.b64encode(self.pub).decode()}))
        (self.base/'versions').mkdir()
        old={n:(ROOT/'app'/n).read_bytes() for n in uc.APP_FILES}
        meta=json.loads(old['version.json']);meta['version']='0.4.0';old['version.json']=json.dumps(meta).encode()
        hashes={n:hashlib.sha256(b).hexdigest() for n,b in old.items()}
        self.old=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()[:20]
        dest=self.base/'versions'/self.old;dest.mkdir()
        for n,b in old.items():(dest/n).write_bytes(b)
        (dest/'manifest.json').write_text(json.dumps({'version':'0.4.0','legacy':False,'entry':'race.py','hashes':hashes}))
        (self.base/'active-version.txt').write_text(self.old)
        for name in uc.BUNDLE_FILES-{'app.areupdate'}:
            (self.base/name).write_bytes((ROOT/'client'/name).read_bytes())
        (self.base/'Data'/'recordings').mkdir(parents=True)
        self.db=self.base/'Data'/'recordings'/'important.sqlite'
        self.db.write_bytes(b'USER RACE DATA, DO NOT MODIFY')
        self.pkg,self.mf=bundle(self.key)
        self.pkpath=self.base/'file.bundle.zip';self.mfpath=self.base/'file.json'
        self.pkpath.write_bytes(self.pkg);self.mfpath.write_bytes(self.mf)
    def tearDown(self):self.tmp.cleanup()
    def assert_data(self):self.assertEqual(self.db.read_bytes(),b'USER RACE DATA, DO NOT MODIFY')
    def test_signed_package_verified(self):
        r=uc.validate_bundle(self.pkpath,self.mf,{'primary':self.pub},TEST_TAG)
        self.assertIn('app.areupdate',uc.BUNDLE_FILES);self.assertEqual(r['signed']['tag'],TEST_TAG)
    def test_reject_bad_signature(self):
        d=json.loads(self.mf);d['signed']['size']+=1
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(self.pkpath,json.dumps(d).encode(),{'primary':self.pub},TEST_TAG)
    def test_reject_bad_package(self):
        self.pkpath.write_bytes(self.pkg+b'tamper')
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(self.pkpath,self.mf,{'primary':self.pub},TEST_TAG)
    def test_reject_wrong_tag(self):
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(self.pkpath,self.mf,{'primary':self.pub},'v9.9.9')
    def test_reject_wrong_key(self):
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(self.pkpath,self.mf,{'primary':bytes(32)},TEST_TAG)
    def test_reject_unknown_key(self):
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(self.pkpath,self.mf,{},TEST_TAG)
    def test_reject_unknown_file(self):
        modified=io.BytesIO()
        with zipfile.ZipFile(modified,'w') as z:
            with zipfile.ZipFile(io.BytesIO(self.pkg)) as orig:
                for name in orig.namelist():z.writestr(name,orig.read(name))
            z.writestr('../evil.py',b'evil')
        pkg=modified.getvalue();d=json.loads(self.mf);d['signed']['sha256']=hashlib.sha256(pkg).hexdigest();d['signed']['size']=len(pkg)
        d['signature']=base64.b64encode(self.key.sign(uc.canonical(d['signed']))).decode()
        self.pkpath.write_bytes(pkg)
        with self.assertRaises(uc.UpdateError):uc.validate_bundle(self.pkpath,json.dumps(d).encode(),{'primary':self.pub},TEST_TAG)
    def test_activation_and_rollback(self):
        r=worker.apply(self.base,self.pkpath,self.mfpath,TEST_TAG)
        self.assertEqual(r['tag'],TEST_TAG)
        self.assertNotEqual((self.base/'active-version.txt').read_text(),self.old)
        self.assertTrue((self.base/'versions'/self.old).exists())
        self.assert_data()
        worker.rollback(self.base)
        self.assertEqual((self.base/'active-version.txt').read_text(),self.old)
        self.assert_data()
    def test_twice_rollback_disallowed(self):
        worker.apply(self.base,self.pkpath,self.mfpath,TEST_TAG);worker.rollback(self.base)
        with self.assertRaises(uc.UpdateError):worker.rollback(self.base)
    def test_refuse_version_downgrade(self):
        with self.assertRaises(uc.UpdateError):worker.apply(self.base,self.pkpath,self.mfpath,'v0.4.0')
        self.assert_data()
    def test_refuse_schema_change(self):
        d=json.loads(self.mf);d['signed']['data_schema']=2;d['signature']=base64.b64encode(self.key.sign(uc.canonical(d['signed']))).decode()
        self.mfpath.write_text(json.dumps(d))
        with self.assertRaises(uc.UpdateError):worker.apply(self.base,self.pkpath,self.mfpath,TEST_TAG)
        self.assert_data()
    def test_exclusive_lock(self):
        with worker.ExclusiveLock(self.base):
            with self.assertRaises(uc.UpdateError):worker.ExclusiveLock(self.base,timeout=.2).__enter__()
    def test_manager_healthcheck(self):
        worker.selftest_manager(self.base)
    def test_readonly_release_selects_newest(self):
        mocked=[{'tag_name':TEST_TAG,'prerelease':False,'assets':[{'name':uc.ASSET},{'name':uc.MANIFEST}]},{'tag_name':'v0.5.0','draft':True},{'tag_name':'v0.4.4','prerelease':True,'assets':[{'name':uc.ASSET},{'name':uc.MANIFEST}]}]
        with mock.patch.object(center,'run_gh',return_value=json.dumps(mocked).encode()):
            self.assertEqual(center.find_update('v0.4.0')['tag'],TEST_TAG)
            self.assertEqual(center.find_update('v0.4.0','preview')['tag'],max((TEST_TAG,'v0.4.4'),key=center.version))
    def test_no_update(self):
        with mock.patch.object(center,'run_gh',return_value=b'[]'):self.assertIsNone(center.find_update(TEST_TAG))
    def test_stage_download_mock(self):
        def mock_gh(args,timeout=180):
            filename=args[args.index('--pattern')+1]
            dest=pathlib.Path(args[args.index('--dir')+1])/filename
            dest.write_bytes(self.mf if filename==uc.MANIFEST else self.pkg)
            return b''
        with mock.patch.object(center,'run_gh',side_effect=mock_gh):
            p,m=center.stage_download(TEST_TAG,self.base)
            self.assertTrue(p.is_file());self.assertTrue(m.is_file());self.assert_data()
    def test_invalid_repo_signature(self):
        with self.assertRaises(uc.UpdateError):uc.validate_manifest(self.mf,{},TEST_TAG)
    def test_auth_fail_sanitized(self):
        with mock.patch.object(center,'gh_exe',return_value='gh'):
            with mock.patch.object(center.subprocess,'run',return_value=type('P',(),{'returncode':1,'stderr':b'PASSWORD','stdout':b''})()):
                with self.assertRaises(uc.UpdateError) as e:center.run_gh(['api','x'])
                self.assertNotIn('PASSWORD',str(e.exception))

if __name__=='__main__':unittest.main()
