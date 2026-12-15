"""G1 disposable sandbox must not import legacy storage before isolation.

Proves real storage.py's eager ROOT creation and bug-report outbox resolve
into a new TemporaryDirectory, not actual user LOCALAPPDATA.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"ci"/"g1_integration_090.py"


class G1SandboxIsolationTests(unittest.TestCase):
    def test_import_of_cli_has_no_user_storage_side_effect(self):
        with tempfile.TemporaryDirectory() as temp:
            isolated=Path(temp)/"uncreated-user-data"
            env=os.environ.copy()
            env["LOCALAPPDATA"]=str(isolated)
            code="""
import runpy, sys
runpy.run_path(sys.argv[1],run_name='g1_import_check')
assert 'storage' not in sys.modules
assert 'profiles' not in sys.modules
assert 'bug_reports' not in sys.modules
"""
            result=subprocess.run(
                [sys.executable,"-c",code,str(SCRIPT)],
                cwd=ROOT,env=env,capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertFalse(isolated.exists())

    def test_actual_legacy_import_uses_only_disposable_data_root(self):
        with tempfile.TemporaryDirectory() as temp:
            isolated=Path(temp)/"must-remain-untouched"
            sandbox=Path(temp)/"sandbox"
            sandbox.mkdir()
            env=os.environ.copy()
            env["LOCALAPPDATA"]=str(isolated)
            code="""
import runpy, sys, pathlib
name=sys.argv[1]
sandbox=pathlib.Path(sys.argv[2])
ns=runpy.run_path(name,run_name='g1_bootstrap_check')
assert 'storage' not in sys.modules
store,_=ns['sandbox_services'](sandbox)
import storage, bug_reports
expected=sandbox/'AI Race Engineer'/'Data'
assert storage.ROOT.resolve()==expected.resolve()
assert store.data_root.resolve()==expected.resolve()
assert bug_reports.data_folder().resolve()==(expected/'feedback').resolve()
assert storage.RECORDINGS.is_dir()
assert store.db_path.is_file()
"""
            result=subprocess.run(
                [sys.executable,"-c",code,str(SCRIPT),str(sandbox)],
                cwd=ROOT,env=env,capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertFalse(isolated.exists())

    def test_sandbox_flag_is_required_before_importing_user_modules(self):
        with tempfile.TemporaryDirectory() as temp:
            isolated=Path(temp)/"user-folder"
            env=os.environ.copy()
            env["LOCALAPPDATA"]=str(isolated)
            result=subprocess.run(
                [sys.executable,str(SCRIPT)],
                cwd=ROOT,env=env,capture_output=True,text=True,timeout=20)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("--sandbox",result.stderr)
            self.assertFalse(isolated.exists())


if __name__=="__main__":
    unittest.main()
