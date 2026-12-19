"""Regression: frozen Launcher _MEIPASS must not shadow signed 0.9 metadata."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


class BootstrapLauncherRootTests(unittest.TestCase):
    def test_091_candidate_keeps_real_profile_registry_outside_qa(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "version.json").write_text(json.dumps({
                "product": "AI Race Engineer", "version": "0.9.1",
                "candidate_only": True, "signed": False,
            }), encoding="utf-8")
            stable = root / "AI Race Engineer" / "Data" / "registry.sqlite"
            stable.parent.mkdir(parents=True)
            stable.write_bytes(b"existing installation")
            cmd = [sys.executable, "-c",
                   "import os,runpy,sys;sys._MEIPASS=sys.argv[1];"
                   "sys.path.insert(0,os.path.dirname(sys.argv[2]));"
                   "sys.argv=[sys.argv[2],'--probe-profiles'];"
                   "runpy.run_path(sys.argv[0],run_name='__main__')",
                   str(root), str(ROOT / "app" / "production_bootstrap_090.py")]
            env = dict(os.environ, LOCALAPPDATA=str(root))
            result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(stable.read_bytes(), b"existing installation")
            qa_db = root / "AI Race Engineer 0.9.1 QA" / stable.relative_to(root)
            self.assertTrue(qa_db.is_file())

    def test_signed_source_healthcheck_uses_its_own_version(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            version=root/'versions'/'0123456789abcdefabcd'
            version.mkdir(parents=True)
            (version/'manifest.json').write_text('{}',encoding='utf-8')
            (version/'version.json').write_text(json.dumps({
                'product':'AI Race Engineer','version':'0.9.0'
            }),encoding='utf-8')
            (root/'version.json').write_text(json.dumps({
                'product':'AI Race Engineer','version':'0.8.4'
            }),encoding='utf-8')
            script=(ROOT/'app'/'production_bootstrap_090.py').read_text(encoding='utf-8')
            (version/'production_bootstrap_090.py').write_text(script,encoding='utf-8')
            # Simulate PyInstaller setting _MEIPASS to the launcher's assets.
            cmd=[sys.executable,'-c',
                 'import runpy,sys;sys._MEIPASS=sys.argv[1];'
                 'sys.argv=[sys.argv[2],"--healthcheck"];'
                 'runpy.run_path(sys.argv[0],run_name="__main__")',
                 str(root),str(version/'production_bootstrap_090.py')]
            result=subprocess.run(cmd,capture_output=True,text=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('ARE_090_PRODUCTION_BOOTSTRAP_OK 0.9.0',result.stdout)


if __name__=='__main__':
    unittest.main()
