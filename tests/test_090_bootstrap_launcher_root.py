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
            user_local=root/"pretend-real-localappdata"
            result=subprocess.run(
                cmd,capture_output=True,text=True,timeout=25,
                env={**os.environ,"PYTHONPATH":str(ROOT/"app"),
                     "LOCALAPPDATA":str(user_local)})
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('ARE_090_PRODUCTION_BOOTSTRAP_OK 0.9.0',result.stdout)
            self.assertFalse((user_local/"AI Race Engineer").exists(),
                             "Healthcheck imported legacy storage into real Data")


if __name__=='__main__':
    unittest.main()
