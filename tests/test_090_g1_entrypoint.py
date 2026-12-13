"""G1 single-window entrypoint acceptance, subprocess-isolated legacy paths."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"app"/"entrypoint_090.py"


class G1EntrypointTests(unittest.TestCase):
    def test_requires_explicit_mode_and_data_root_before_legacy_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            untouched=Path(tmp)/"installed"
            env=os.environ.copy()
            env["LOCALAPPDATA"]=str(untouched)
            result=subprocess.run([sys.executable,str(SCRIPT)],
                                  cwd=ROOT,env=env,
                                  capture_output=True,text=True,timeout=25)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("--g1-acceptance",result.stderr)
            self.assertFalse(untouched.exists())

    def test_refuses_installed_data_and_arbitrary_existing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            env=os.environ.copy()
            base=Path(tmp)/"installed"
            env["LOCALAPPDATA"]=str(base)
            installed=base/"AI Race Engineer"/"Data"
            installed.mkdir(parents=True)
            for path in (installed,Path(tmp)):
                with self.subTest(path=path):
                    result=subprocess.run([
                        sys.executable,str(SCRIPT),"--g1-acceptance",
                        "--data-root",str(path)],cwd=ROOT,env=env,
                        capture_output=True,text=True,timeout=25)
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn("error:",result.stderr)
            self.assertFalse((installed/"recordings").exists())
            self.assertFalse((installed/"registry.sqlite").exists())

    @unittest.skipUnless(sys.platform=="win32","Windows Tk acceptance")
    def test_actual_single_tk_host_with_real_profile_and_no_socket(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            untouched=base/"not-user-data"
            qa=base/"qa"/"AI Race Engineer"/"Data"
            qa.mkdir(parents=True)
            env=os.environ.copy()
            env["LOCALAPPDATA"]=str(untouched)
            code=r"""
import sys, types, tkinter as tk
sys.path.insert(0,sys.argv[1])
from entrypoint_090 import run
def choose_profile(root,store,initial=False,**kw):
    chosen=store.create("G1 Acceptance Pilot","G1 Acceptance Engineer")
    return store.choose(chosen.profile_id)
shim=types.ModuleType("ui.onboarding")
shim.choose_profile=choose_profile
sys.modules["ui.onboarding"]=shim
def root_factory():
    root=tk.Tk()
    root.after(350,root.quit)
    return root
assert run(["--g1-acceptance","--data-root",sys.argv[2]],
           root_factory=root_factory)==0
"""
            result=subprocess.run([
                sys.executable,"-c",code,str(ROOT/"app"),str(qa)],
                cwd=ROOT,env=env,capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertFalse(untouched.exists())
            self.assertTrue((qa/"registry.sqlite").is_file())
            self.assertTrue((qa/"recordings").is_dir())


if __name__=="__main__":
    unittest.main()
