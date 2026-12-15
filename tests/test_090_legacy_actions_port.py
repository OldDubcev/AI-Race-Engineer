"""Use the existing v0.8.4 ProfileStore and feedback actions in the 0.9 port.

All profile operations are performed in an isolated temporary directory.
No LIVE UDP port, user ProfileStore, actual report submission or Data/ touched.
"""
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from profiles import ProfileStore
from ui.legacy_actions_port_090 import LegacyActionsPort090


class FakeShell:
    def __init__(self):
        self.actions = None
        self.identities = []
    def install_production_actions(self, **kw):
        self.actions = kw
    def update_production_identity(self, **kw):
        self.identities.append(kw)


class LegacyActionsPortTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = ProfileStore(Path(self.tmp.name) / "Data")
        self.first = self.store.create("Пилот А", "Инженер А")
        self.second = self.store.create("Пилот Б", "Инженер Б")
        self.store.choose(self.first.profile_id)
        self.recording = False
        self.transition = []
        self.root = Mock()
        self.port = LegacyActionsPort090(
            root=self.root, store=self.store, identity=self.first,
            is_recording=lambda: self.recording,
            on_profile_changed=lambda old, new: self.transition.append(
                (old.profile_id, new.profile_id)),
            app_version="v0.9.0")
        self.shell = FakeShell()
        self.port.mount(self.shell)

    def test_adapter_mounts_actual_callbacks_not_stubs(self):
        self.assertEqual(self.shell.actions["on_change_profile"],
                         self.port.change_profile)
        self.assertEqual(self.shell.actions["on_report_bug"],
                         self.port.report_bug)
        self.assertEqual(self.shell.actions["pilot"], "Пилот А")
        with self.assertRaises(RuntimeError):
            self.port.mount(FakeShell())

    def test_recording_prohibits_switch_before_dialog(self):
        self.recording = True
        with patch("ui.legacy_actions_port_090.choose_profile") as choose:
            with patch("ui.legacy_actions_port_090.messagebox.showwarning") as warn:
                self.assertFalse(self.port.change_profile())
                choose.assert_not_called()
                warn.assert_called_once()
        self.assertEqual(self.store.active().profile_id, self.first.profile_id)
        self.assertEqual(self.transition, [])

    def test_verified_switch_uses_real_store_and_clears_context_via_host(self):
        def choose(root, store, protected_profile_id=None):
            self.assertEqual(protected_profile_id, self.first.profile_id)
            return store.choose(self.second.profile_id)
        with patch("ui.legacy_actions_port_090.choose_profile", side_effect=choose):
            self.assertTrue(self.port.change_profile())
        self.assertEqual(self.store.active().profile_id, self.second.profile_id)
        self.assertEqual(self.port.identity.profile_id, self.second.profile_id)
        self.assertEqual(self.transition,
                         [(self.first.profile_id, self.second.profile_id)])
        self.assertEqual(self.shell.identities[-1]["pilot"], "Пилот Б")

    def test_cancel_does_not_change_identity(self):
        with patch("ui.legacy_actions_port_090.choose_profile", return_value=None):
            self.assertFalse(self.port.change_profile())
        self.assertEqual(self.store.active().profile_id, self.first.profile_id)
        self.assertEqual(self.shell.identities, [])

    def test_context_callback_failure_restores_old_profile_preference(self):
        self.port.on_profile_changed = Mock(side_effect=RuntimeError("host busy"))
        with patch("ui.legacy_actions_port_090.choose_profile",
                   side_effect=lambda *a, **k: self.store.choose(self.second.profile_id)):
            with self.assertRaisesRegex(RuntimeError, "host busy"):
                self.port.change_profile()
        self.assertEqual(self.store.active().profile_id, self.first.profile_id)
        self.assertEqual(self.port.identity.profile_id, self.first.profile_id)
        self.assertEqual(self.shell.identities, [])

    def test_recording_begins_while_modal_is_open_rolls_back_choice(self):
        def choose(*args, **kwargs):
            result = self.store.choose(self.second.profile_id)
            self.recording = True
            return result
        with patch("ui.legacy_actions_port_090.choose_profile",
                   side_effect=choose):
            with patch("ui.legacy_actions_port_090.messagebox.showwarning") as warn:
                self.assertFalse(self.port.change_profile())
                warn.assert_called_once()
        self.assertEqual(self.store.active().profile_id, self.first.profile_id)
        self.assertEqual(self.port.identity.profile_id, self.first.profile_id)
        self.assertEqual(self.transition, [])
        self.assertEqual(self.shell.identities, [])

    def test_dialog_result_must_match_real_persisted_identity(self):
        # A stale/malicious dialog result must never swap the archive owner.
        with patch("ui.legacy_actions_port_090.choose_profile",
                   return_value=self.second):
            with self.assertRaisesRegex(RuntimeError, "Реестр профилей"):
                self.port.change_profile()
        self.assertEqual(self.store.active().profile_id, self.first.profile_id)
        self.assertEqual(self.port.identity.profile_id, self.first.profile_id)
        self.assertEqual(self.transition, [])

    def test_recorder_race_and_conflicting_registry_fail_closed(self):
        def choose(*args, **kwargs):
            self.recording = True
            return self.second
        with patch("ui.legacy_actions_port_090.choose_profile",
                   side_effect=choose):
            with self.assertRaisesRegex(RuntimeError, "активной записи"):
                self.port.change_profile()
        self.assertEqual(self.store.active().profile_id, self.first.profile_id)
        self.assertEqual(self.transition, [])

    def test_report_uses_local_form_and_disables_public_submission(self):
        import bug_reports
        from ui import bug_report
        original=bug_reports.submit_report
        original_dialog=bug_report.submit_report
        self.addCleanup(setattr,bug_reports,"submit_report",original)
        self.addCleanup(setattr,bug_report,"submit_report",original_dialog)
        with patch("ui.legacy_actions_port_090.messagebox.showwarning") as warn:
            with patch("ui.legacy_actions_port_090.show_report_dialog",
                       return_value="dialog") as report:
                self.assertEqual(self.port.report_bug(), "dialog")
                report.assert_called_once_with(self.root, "v0.9.0")
                warn.assert_called_once()
                with self.assertRaises(bug_reports.ReportError):
                    bug_report.submit_report("REPORT-123456789ABC")


if __name__ == "__main__":
    unittest.main()
