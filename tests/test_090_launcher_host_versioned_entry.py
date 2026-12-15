"""Exercise frozen host dispatch to a versioned 0.9 source entrypoint."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
HOST=ROOT/'client'/'launcher_host.py'


class FrozenHost090VersionedEntrypointTests(unittest.TestCase):
    def test_verified_090_entry_executes_and_imports_sibling(self):
        spec=importlib.util.spec_from_file_location('test_launcher_host_090',HOST)
        host=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(host)
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)/'AI Race Engineer'
            key='a'*20
            folder=base/'versions'/key
            folder.mkdir(parents=True)
            (folder/'sibling_090.py').write_text('VALUE=42\n',encoding='utf-8')
            (folder/'production_bootstrap_090.py').write_text(
                'import sibling_090\n'
                'from pathlib import Path\n'
                'Path(__file__).with_name("result.json").write_text('
                'str(sibling_090.VALUE),encoding="utf-8")\n',
                encoding='utf-8')
            manager=types.ModuleType('manager')
            manager.LIB=base/'versions'
            manager.verify=lambda folder: {'entry':'production_bootstrap_090.py'}
            original=sys.modules.get('manager')
            try:
                sys.modules['manager']=manager
                with patch.object(host,'BASE',base),patch.object(host,'_installed_modules',lambda:None):
                    host._run_version(key)
                self.assertEqual((folder/'result.json').read_text(encoding='utf-8'),'42')
            finally:
                if original is None:
                    sys.modules.pop('manager',None)
                else:
                    sys.modules['manager']=original
                sys.modules.pop('sibling_090',None)

    def test_invalid_key_rejected_before_disk_access(self):
        spec=importlib.util.spec_from_file_location('test_launcher_host_090_invalid',HOST)
        host=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(host)
        with self.assertRaises(RuntimeError):
            host._run_version('../unsafe')


if __name__=='__main__':
    unittest.main()
