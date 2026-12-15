"""Real Ed25519 test-key signed v2 package -> updater -> rollback.

No production signing key, live release, or user installation is involved.
"""
import base64
import hashlib
import importlib.util
import subprocess
import io
import json
from pathlib import Path
import sys
import unittest
from unittest import mock
import zipfile

from test_autoupdater import TestAutoUpdate, uc, worker


class Signed090UpdateRollbackTests(unittest.TestCase):
    def setUp(self):
        TestAutoUpdate.setUp(self)

    def tearDown(self):
        TestAutoUpdate.tearDown(self)

    def assert_data(self):
        TestAutoUpdate.assert_data(self)

    def test_signed_090_package_install_rollback_preserves_data(self):
        tag='v0.9.0'
        root=Path(__file__).resolve().parents[1]
        spec=importlib.util.spec_from_file_location(
            'stage_release_manifest_090',root/'ci'/'stage_release_manifest_090.py')
        stage=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(stage)
        metadata=stage.build_manifest(root/'app')
        app={name:(root/'app'/name).read_bytes() for name in metadata['sha256']}
        app['version.json']=json.dumps(metadata,ensure_ascii=False).encode('utf-8')
        inner=io.BytesIO()
        with zipfile.ZipFile(inner,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for name,data in app.items():z.writestr(name,data)
        files={'app.areupdate':inner.getvalue()}
        root=Path(__file__).resolve().parents[1]
        for name in uc.BUNDLE_FILES-{'app.areupdate'}:
            files[name]=(root/'client'/name).read_bytes()
        outer=io.BytesIO()
        with zipfile.ZipFile(outer,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for name,data in files.items():z.writestr(name,data)
        payload=outer.getvalue()
        signed={
            'product':'AI Race Engineer','tag':tag,'filename':uc.ASSET,
            'sha256':hashlib.sha256(payload).hexdigest(),'size':len(payload),
            'key_id':'primary','data_schema':1,'min_manager':uc.MANAGER_VERSION,
            'bundle_protocol':2,'app_members':sorted(app),'manager_members':sorted(files)
        }
        signature=base64.b64encode(self.key.sign(uc.canonical(signed))).decode('ascii')
        manifest=json.dumps({'signed':signed,'signature':signature}).encode('utf-8')
        self.pkpath.write_bytes(payload)
        self.mfpath.write_bytes(manifest)
        verified=uc.validate_bundle(self.pkpath,manifest,{'primary':self.pub},tag)
        self.assertEqual(verified['signed']['tag'],tag)
        with mock.patch.object(worker,'selftest_manager',return_value=None):
            result=worker.apply(self.base,self.pkpath,self.mfpath,tag)
            self.assertEqual(result['tag'],tag)
            active=worker.verify_present(self.base)
            self.assertNotEqual(active,self.old)
            self.assertEqual(worker.verify_code_folder(self.base/'versions'/active)['entry'],
                             'production_bootstrap_090.py')
            self.assert_data()
            script=self.base/'versions'/active/'production_bootstrap_090.py'
            health=subprocess.run(
                [sys.executable,str(script),'--healthcheck'],
                capture_output=True,text=True,timeout=20)
            self.assertEqual(health.returncode,0,health.stderr)
            self.assertIn('ARE_090_PRODUCTION_BOOTSTRAP_OK 0.9.0',health.stdout)
            restored=worker.rollback(self.base)
        self.assertEqual(restored,self.old)
        self.assertEqual(worker.verify_present(self.base),self.old)
        self.assert_data()
        with self.assertRaises(worker.UpdateError):
            worker.rollback(self.base)


if __name__=='__main__':
    unittest.main()
