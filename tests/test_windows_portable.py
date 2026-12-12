"""Static and source-level gates for the first Windows portable EXE release."""
import ast
import json
import pathlib
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
APP=ROOT/'app'


class WindowsPortableTests(unittest.TestCase):
    def test_build_script_targets_onedir_windowed_and_bundles_version(self):
        src=(ROOT/'ci/build_windows_exe.py').read_text(encoding='utf-8')
        compile(src,'ci/build_windows_exe.py','exec')
        self.assertIn("'--onedir', '--windowed'",src)
        self.assertIn("'--add-data'",src)
        self.assertIn('version.json',src)
        self.assertIn("'AI Race Engineer'",src)

    def test_exe_healthcheck_exits_before_tk_initialization(self):
        tree=ast.parse((APP/'race.py').read_text(encoding='utf-8'))
        tests=[i for i,n in enumerate(tree.body) if isinstance(n,ast.If)
               and isinstance(n.test,ast.Compare) and 'healthcheck' in ast.unparse(n.test)]
        gui=[i for i,n in enumerate(tree.body)
             if isinstance(n,ast.Assign) and any(
                 isinstance(t,ast.Name) and t.id=='r' for t in n.targets)]
        self.assertEqual(len(tests),1)
        self.assertEqual(len(gui),1)
        self.assertLess(tests[0],gui[0])

    def test_release_smokes_both_windows_exes_before_atomic_signed_publication(self):
        workflow=(ROOT/'.github/workflows/publish-release.yml').read_text(encoding='utf-8')
        self.assertIn('portable-windows:',workflow)
        self.assertIn('needs: verify',workflow)
        self.assertIn('needs: [verify, portable-windows]',workflow)
        self.assertIn('actions/upload-artifact@v4',workflow)
        self.assertIn('actions/download-artifact@v4',workflow)
        self.assertIn('WaitForExit(45000)',workflow)
        self.assertIn('pyinstaller==6.16.0',workflow)
        self.assertIn('AI Race Engineer.exe',workflow)
        self.assertIn('--healthcheck',workflow)
        self.assertIn('Get-FileHash $zip -Algorithm SHA256',workflow)
        self.assertIn('gh release create',workflow)
        self.assertNotIn('gh release upload',workflow)
        self.assertIn('sha256sum --check',workflow)
        self.assertIn('not Authenticode-signed',workflow)
        self.assertNotIn('--onefile',workflow)

    def test_race_control_banner_keeps_existing_metrics(self):
        src=(APP/'race.py').read_text(encoding='utf-8')
        self.assertIn("text='01  /  RACE CONTROL'",src)
        self.assertIn("'RACE CONTROL  /  ПАНЕЛЬ ПИЛОТА'",src)
        self.assertIn("source_indicator.config(",src)
        for key in ('speed','gear','rpm','position','ers','fuel','lap'):
            self.assertIn("'"+key+"'",src)

    def test_metadata_still_data_schema_one(self):
        meta=json.loads((APP/'version.json').read_text(encoding='utf-8'))
        self.assertEqual(meta['data_schema'],1)
        self.assertEqual(meta['bundle_protocol'],2)


if __name__=='__main__':
    unittest.main()
