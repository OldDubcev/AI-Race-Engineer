"""Contract checks for the 0.9 source-based Launcher installation path."""
import ast
import pathlib
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]


class Launcher090EntrypointTests(unittest.TestCase):
    def test_manager_selects_integrated_entrypoint_for_090(self):
        source=(ROOT/'client'/'manager.py').read_text(encoding='utf-8')
        ast.parse(source)
        self.assertIn("version.startswith('0.9.')",source)
        self.assertIn("entry!='production_bootstrap_090.py'",source)
        self.assertIn("str(work/m['entry'])",source)

    def test_updater_stages_and_verifies_integrated_entrypoint(self):
        source=(ROOT/'client'/'update_worker.py').read_text(encoding='utf-8')
        ast.parse(source)
        self.assertIn("tag.startswith('v0.9.')",source)
        self.assertIn("m['entry']!=expected",source)
        # Existing installed v0.8.4 worker requires race.py; the new
        # worker accepts an authenticated v0.9 launcher_entry for bridging.
        self.assertIn("entry=manifest.get('launcher_entry',default_entry)",source)
        self.assertIn("'entry':entry",source)
        self.assertIn("if expected=='race.py'",source)

    def test_signed_bundle_still_requires_verified_release_gate(self):
        source=(ROOT/'ci'/'build_release.py').read_text(encoding='utf-8')
        self.assertIn('assert_release_ready(ROOT, meta)',source)


if __name__=='__main__':
    unittest.main()
