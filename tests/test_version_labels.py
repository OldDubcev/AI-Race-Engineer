"""Regression: main application must never use a hardcoded release label."""
import ast
import json
import pathlib
import re
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]

def extracted_function(path, name, environment):
    tree=ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    fn=next(item for item in tree.body if isinstance(item,ast.FunctionDef) and item.name==name)
    compiled=compile(ast.Module(body=[fn],type_ignores=[]),str(path),'exec')
    exec(compiled,environment)
    return environment[name]

class VersionLabelTests(unittest.TestCase):
    def test_application_label_matches_package(self):
        fn=extracted_function(ROOT/'app/race.py','read_app_version',{'ROOT':ROOT/'app','json':json,'re':re})
        self.assertEqual(fn(), 'v'+json.loads((ROOT/'app/version.json').read_text(encoding='utf-8'))['version'])
    def test_dynamic_label_for_future_release(self):
        fn=extracted_function(ROOT/'app/race.py','read_app_version',{'ROOT':ROOT/'app','json':json,'re':re})
        with tempfile.TemporaryDirectory() as td:
            folder=pathlib.Path(td)
            (folder/'version.json').write_text(json.dumps({'product':'AI Race Engineer','version':'1.12.3'}),encoding='utf-8')
            self.assertEqual(fn(folder),'v1.12.3')
            (folder/'version.json').write_text('incorrect JSON',encoding='utf-8')
            self.assertIn('не определена',fn(folder))
    def test_no_hardcoded_ui_version(self):
        code=(ROOT/'app/race.py').read_text(encoding='utf-8')
        self.assertNotIn('v0.4.0',code)
        self.assertIn("r.title(f'AI Race Engineer | {APP_VERSION}')",code)
        self.assertIn("lab(r,f'RACE CONTROL     /     F1 2026     /     {APP_VERSION}'",code)
    def test_manager_consistent_version_prefix(self):
        fn=extracted_function(ROOT/'client/manager.py','display',{'re':re})
        self.assertEqual(fn('0.4.2'),'v0.4.2')
        self.assertEqual(fn('0.3.0 Acceptance Build 3'),'v0.3.2')
        self.assertEqual(fn('v0.4.2'),'v0.4.2')
        self.assertEqual(fn('AI Race Engineer v0.2.5'),'AI Race Engineer v0.2.5')
    def test_manifest_hashes(self):
        meta=json.loads((ROOT/'app/version.json').read_text(encoding='utf-8'))
        import hashlib
        self.assertRegex(meta['version'], r'^\d+\.\d+\.\d+
        for name,value in meta['sha256'].items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((ROOT/'app'/name).read_bytes()).hexdigest(),value)

if __name__=='__main__':unittest.main()
)
        for name,value in meta['sha256'].items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((ROOT/'app'/name).read_bytes()).hexdigest(),value)

if __name__=='__main__':unittest.main()
