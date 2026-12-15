"""0.9 versioned source install and rollback on disposable directories.

This tests the updater's verified-file handoff; signing is covered separately
by test_autoupdater and test_windows_update_recovery.
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'client'))
import update_worker as worker


def signed_handoff(tag,files):
    # Stand-in for files already returned by validate_bundle, NOT a signature bypass.
    return {'app_files':files,'manager_files':{}}


class Launcher090InstallRollbackTests(unittest.TestCase):
    def test_versioned_090_install_then_rollback_preserves_user_data(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)
            (base/'versions').mkdir()
            (base/'Data'/'recordings').mkdir(parents=True)
            data=base/'Data'/'recordings'/'race.sqlite'
            data.write_bytes(b'PRESERVE USER RACE DATA')
            old_files={
                'race.py':b'print("legacy")\n',
                'version.json':b'{"product":"AI Race Engineer","version":"0.8.4","data_schema":1}',
            }
            old=worker.prepare_new_version(base,signed_handoff('v0.8.4',old_files),'v0.8.4')
            (base/'active-version.txt').write_text(old,encoding='utf-8')
            new_files={
                'production_bootstrap_090.py':b'def main(): return 0\n',
                'version.json':b'{"product":"AI Race Engineer","version":"0.9.0","data_schema":1}',
            }
            new=worker.prepare_new_version(base,signed_handoff('v0.9.0',new_files),'v0.9.0')
            self.assertNotEqual(old,new)
            self.assertEqual(worker.verify_code_folder(base/'versions'/new)['entry'],
                             'production_bootstrap_090.py')
            backup=worker.backup_copy(base,old)
            worker.atomic_write(base/'active-version.txt',new.encode('ascii'))
            worker.atomic_write(backup/'update.json',json.dumps({
                'from':old,'to':new,'tag':'v0.9.0',
                'backup':str(backup),'rolled_back':False
            }).encode('utf-8'))
            with mock.patch.object(worker,'selftest_manager',return_value=None):
                restored=worker.rollback(base)
            self.assertEqual(restored,old)
            self.assertEqual(worker.verify_present(base),old)
            self.assertEqual(data.read_bytes(),b'PRESERVE USER RACE DATA')
            self.assertEqual(worker.verify_code_folder(base/'versions'/old)['entry'],'race.py')
            with self.assertRaises(worker.UpdateError):
                worker.rollback(base)

    def test_090_refuses_legacy_entrypoint_and_corrupted_payload(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)
            files={'race.py':b'pass\n',
                   'version.json':b'{"product":"AI Race Engineer","version":"0.9.0"}'}
            with self.assertRaises(worker.UpdateError):
                worker.prepare_new_version(base,signed_handoff('v0.9.0',files),'v0.9.0')
            good={'production_bootstrap_090.py':b'pass\n',
                  'version.json':files['version.json']}
            key=worker.prepare_new_version(base,signed_handoff('v0.9.0',good),'v0.9.0')
            (base/'versions'/key/'production_bootstrap_090.py').write_bytes(b'altered\n')
            with self.assertRaises(worker.UpdateError):
                worker.verify_code_folder(base/'versions'/key)


if __name__=='__main__':
    unittest.main()
