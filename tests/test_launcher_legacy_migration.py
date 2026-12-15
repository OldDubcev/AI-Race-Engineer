"""P0 regression tests for Launcher 1.7 -> Launcher 1.8.1 bootstrap repair.

The hotfix must not mistake old source modules for a new frozen Launcher.
All installation and network operations in these tests are sandboxed/mocked.
Existing Ed25519 validation and transactional rollback have separate tests.
"""
import base64
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'client'))
import launcher_host as host


class _FakeWindow:
    def withdraw(self):
        pass
    def destroy(self):
        pass


class LauncherMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.temp.name)
        self.old_base = host.BASE
        host.BASE = self.base
        self.manager = self.base / 'manager.py'
        self.manager.write_text("LAUNCHER_VERSION='1.7.0'\n", encoding='utf-8')
        self.active = self.base / 'active-version.txt'
        self.active.write_text('a' * 20, encoding='ascii')
        self.data = self.base / 'Data' / 'recordings'
        self.data.mkdir(parents=True)
        self.recording = self.data / 'private.sqlite'
        self.recording.write_bytes(b'NEVER TOUCH RACE RECORDINGS')

    def tearDown(self):
        host.BASE = self.old_base
        self.temp.cleanup()

    def test_detects_old_manager_from_actual_source_text(self):
        self.assertEqual(host._installed_manager_version(), (1, 7, 0))
        self.manager.write_text("LAUNCHER_VERSION='1.8.0'\n", encoding='utf-8')
        self.assertEqual(host._installed_manager_version(), (1, 8, 0))

    def test_declined_migration_changes_nothing(self):
        with mock.patch.object(host.tk, 'Tk', return_value=_FakeWindow()), \
             mock.patch.object(host.messagebox, 'askyesno', return_value=False):
            host._repair_legacy_manager()
        self.assertEqual(host._installed_manager_version(), (1, 7, 0))
        self.assertEqual(self.active.read_text(), 'a' * 20)
        self.assertEqual(self.recording.read_bytes(), b'NEVER TOUCH RACE RECORDINGS')

    def test_matching_manager_skips_migration(self):
        self.manager.write_text("LAUNCHER_VERSION='1.8.0'\n", encoding='utf-8')
        with mock.patch.object(host.tk, 'Tk', side_effect=AssertionError('unexpected dialog')):
            host._repair_legacy_manager()
        self.assertEqual(self.recording.read_bytes(), b'NEVER TOUCH RACE RECORDINGS')

    def test_bad_trust_root_rejects_before_downloading(self):
        import update_crypto
        key = b'x' * 32
        (self.base / 'update_trust.json').write_text(
            json.dumps({'primary': base64.b64encode(key).decode()}), encoding='utf-8')
        with mock.patch.object(host.tk, 'Tk', return_value=_FakeWindow()), \
             mock.patch.object(host.messagebox, 'askyesno', return_value=True), \
             mock.patch.object(host, 'packaged_source', return_value=self.base / 'update_trust.json'), \
             mock.patch('update_center.stage_download') as download:
            # Now intentionally change the embedded root before migration.
            embedded = self.base / 'embedded-key.json'
            embedded.write_text(json.dumps({'primary':base64.b64encode(b'y' * 32).decode()}))
            with mock.patch.object(host, 'packaged_source', return_value=embedded):
                with self.assertRaises(RuntimeError):
                    host._repair_legacy_manager()
            download.assert_not_called()
        self.assertEqual(self.active.read_text(), 'a' * 20)
        self.assertEqual(self.recording.read_bytes(), b'NEVER TOUCH RACE RECORDINGS')

    def test_consent_uses_pinned_signed_v084_then_changes_manager(self):
        import update_center
        import update_crypto
        import update_worker
        key = b'z' * 32
        trust = self.base / 'update_trust.json'
        trust.write_text(json.dumps({'primary': base64.b64encode(key).decode()}))
        archive = self.base / 'bundle.zip'
        archive.write_bytes(b'disposable test bundle')
        manifest = self.base / 'manifest.json'
        manifest.write_text('{}')
        (self.base/'versions'/('a'*20)).mkdir(parents=True)
        (self.base/'versions'/('a'*20)/'version.json').write_text('{\"version\":\"0.8.3\"}',encoding='utf-8')
        events = []

        def validate(*args):
            events.append('signed-verify')
            return {'signed': {'tag': 'v0.8.4'}}

        def install(base, pkg, mf, tag):
            self.assertEqual(events, ['signed-verify'])
            self.assertEqual(tag, 'v0.8.4')
            self.assertEqual(base, self.base)
            self.manager.write_text("LAUNCHER_VERSION='1.8.0'\n", encoding='utf-8')
            events.append('install')

        with mock.patch.object(host.tk, 'Tk', return_value=_FakeWindow()), \
             mock.patch.object(host.messagebox, 'askyesno', return_value=True), \
             mock.patch.object(host, 'packaged_source', return_value=trust), \
             mock.patch.object(update_center, 'stage_download', return_value=(archive, manifest)), \
             mock.patch.object(update_crypto, 'validate_bundle', side_effect=validate), \
             mock.patch.object(update_worker, 'verify_present', return_value='a'*20), \
             mock.patch.object(update_worker, 'apply', side_effect=install):
            host._repair_legacy_manager()
        self.assertEqual(events, ['signed-verify', 'install'])
        self.assertEqual(host._installed_manager_version(), (1, 8, 0))
        self.assertEqual(self.active.read_text(), 'a' * 20)  # Test mock does not activate.
        self.assertEqual(self.recording.read_bytes(), b'NEVER TOUCH RACE RECORDINGS')


    def test_current_app_084_repairs_manager_without_installing_app_again(self):
        import update_center
        import update_crypto
        import update_worker
        key=b'z'*32
        trust=self.base/'update_trust.json'
        trust.write_text(json.dumps({'primary':base64.b64encode(key).decode()}))
        old_key='a'*20
        folder=self.base/'versions'/old_key
        folder.mkdir(parents=True)
        (folder/'version.json').write_text('{"version":"0.8.4"}')
        archive=self.base/'bundle.zip'
        archive.write_bytes(b'fake verified bundle')
        manifest=self.base/'manifest.json'
        manifest.write_bytes(b'{}')
        calls=[]

        def repair(base,pkg,mf,tag):
            self.assertEqual(tag,'v0.8.4')
            self.assertEqual(base,self.base)
            self.assertEqual((self.base/'active-version.txt').read_text(),old_key)
            self.assertEqual(self.recording.read_bytes(),b'NEVER TOUCH RACE RECORDINGS')
            self.manager.write_text("LAUNCHER_VERSION='1.8.0'\\n",encoding='utf-8')
            calls.append('manager-only')

        with mock.patch.object(host.tk,'Tk',return_value=_FakeWindow()), \\
             mock.patch.object(host.messagebox,'askyesno',return_value=True), \\
             mock.patch.object(host,'packaged_source',return_value=trust), \\
             mock.patch.object(update_worker,'verify_present',return_value=old_key), \\
             mock.patch.object(update_center,'stage_download',return_value=(archive,manifest)) as dl, \\
             mock.patch.object(update_crypto,'validate_bundle',return_value={'signed':{}}), \\
             mock.patch.object(update_worker,'apply',side_effect=AssertionError('same-version app reinstall')) as app, \\
             mock.patch.object(update_worker,'repair_manager_only',side_effect=repair):
            host._repair_legacy_manager()
        dl.assert_called_once_with('v0.8.4',self.base)
        app.assert_not_called()
        self.assertEqual(calls,['manager-only'])
        self.assertEqual(self.recording.read_bytes(),b'NEVER TOUCH RACE RECORDINGS')

    def test_newer_app_090_must_never_downgrade_for_manager_repair(self):
        import update_center
        import update_crypto
        import update_worker
        key=b'z'*32
        trust=self.base/'update_trust.json'
        trust.write_text(json.dumps({'primary':base64.b64encode(key).decode()}))
        old_key='a'*20
        folder=self.base/'versions'/old_key
        folder.mkdir(parents=True)
        (folder/'version.json').write_text('{"version":"0.9.0"}')
        archive=self.base/'bundle.zip'
        archive.write_bytes(b'signed fixture')
        manifest=self.base/'manifest.json'
        manifest.write_bytes(b'{}')
        seen=[]
        def repair(base,pkg,mf,tag):
            seen.append(tag)
            self.manager.write_text("LAUNCHER_VERSION='1.8.0'\\n",encoding='utf-8')
        with mock.patch.object(host.tk,'Tk',return_value=_FakeWindow()), \\
             mock.patch.object(host.messagebox,'askyesno',return_value=True), \\
             mock.patch.object(host,'packaged_source',return_value=trust), \\
             mock.patch.object(update_worker,'verify_present',return_value=old_key), \\
             mock.patch.object(update_center,'stage_download',return_value=(archive,manifest)) as dl, \\
             mock.patch.object(update_crypto,'validate_bundle',return_value={'signed':{}}), \\
             mock.patch.object(update_worker,'apply',side_effect=AssertionError('downgrade')) as app, \\
             mock.patch.object(update_worker,'repair_manager_only',side_effect=repair):
            host._repair_legacy_manager()
        dl.assert_called_once_with('v0.9.0',self.base)
        app.assert_not_called()
        self.assertEqual(seen,['v0.9.0'])
        self.assertEqual(self.active.read_text(),old_key)
        self.assertEqual(self.recording.read_bytes(),b'NEVER TOUCH RACE RECORDINGS')


if __name__ == '__main__':
    unittest.main()
