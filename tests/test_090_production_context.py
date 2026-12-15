"""Full original services (not fake profiles) in a temporary Data/ directory."""
from pathlib import Path
import tempfile
import sys
import time
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from profiles import ProfileStore
from production_context_090 import ProductionContext090


class FakeShell:
    def __init__(self):
        self.actions = None
        self.identities = []
    def install_production_actions(self, **kw):
        self.actions = kw
    def update_production_identity(self, **kw):
        self.identities.append(kw)


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = ProfileStore(Path(self.temp.name) / "Data")
        self.pilot_a = self.store.create("Test A", "Engineer A")
        self.pilot_b = self.store.create("Test B", "Engineer B")
        self.store.choose(self.pilot_a.profile_id)
        self.calls = []
        self.context = ProductionContext090(
            store=self.store, identity=self.pilot_a,
            before_replay_change=lambda: self.calls.append("replay"),
            reset_live=lambda: self.calls.append("live"),
            reset_analysis=lambda: self.calls.append("analysis"))
        self.addCleanup(self.context.close)

    def test_existing_archive_is_owned_by_original_profile(self):
        expected = self.store.recording_dir(self.pilot_a.profile_id,
                                             create=False)
        self.assertEqual(self.context.archive.root, expected)
        self.assertFalse(self.context.is_recording())

    def test_actual_original_archive_blocks_profile_switch(self):
        # Archive.add() from v0.8.4 creates a real SQLite recording.
        packet = bytearray(32)
        packet[7:15] = bytes.fromhex("0102030405060708")
        self.context.archive.add(bytes(packet), time.monotonic())
        self.assertTrue(self.context.is_recording())
        self.store.choose(self.pilot_b.profile_id)
        with self.assertRaisesRegex(RuntimeError, "recording"):
            self.context.on_profile_changed(self.pilot_a, self.pilot_b)
        self.assertEqual(self.context.identity.profile_id,
                         self.pilot_a.profile_id)
        self.assertEqual(self.calls, [])
        self.assertTrue(self.context.is_recording())
        self.store.choose(self.pilot_a.profile_id)

    def test_switch_reinitializes_original_archive_and_resets_dependencies(self):
        old = self.context.archive
        self.store.choose(self.pilot_b.profile_id)
        self.context.on_profile_changed(self.pilot_a, self.pilot_b)
        self.assertEqual(self.calls, ["replay", "live", "analysis"])
        self.assertIsNot(self.context.archive, old)
        self.assertEqual(self.context.archive.root,
                         self.store.recording_dir(self.pilot_b.profile_id,
                                                  create=False))
        self.assertFalse(self.context.is_recording())
        self.assertEqual(self.context.identity.profile_id,
                         self.pilot_b.profile_id)

    def test_callback_failure_poisoned_context_blocks_unsafe_reuse(self):
        self.context._reset_live = Mock(side_effect=RuntimeError("fail"))
        self.store.choose(self.pilot_b.profile_id)
        with self.assertRaisesRegex(RuntimeError, "fail"):
            self.context.on_profile_changed(self.pilot_a, self.pilot_b)
        self.store.choose(self.pilot_a.profile_id)
        self.assertEqual(self.context.identity.profile_id,
                         self.pilot_a.profile_id)
        with self.assertRaisesRegex(RuntimeError, "requires restart"):
            self.context.on_profile_changed(self.pilot_a, self.pilot_b)
        with self.assertRaisesRegex(RuntimeError, "unavailable"):
            self.context.mount_actions(root=Mock(), shell=FakeShell(),
                                       app_version="v0.9.0")

    def test_reset_callbacks_cannot_silently_close_new_recorder(self):
        for stage in ("replay", "live", "analysis"):
            with self.subTest(stage=stage):
                self.context._failed = False
                self.context.archive.close()
                self.calls.clear()
                packet = bytearray(32)
                packet[7:15] = bytes.fromhex("0102030405060708")
                def open_recording():
                    self.context.archive.add(bytes(packet), time.monotonic())
                callbacks = {
                    "replay": lambda: self.calls.append("replay"),
                    "live": lambda: self.calls.append("live"),
                    "analysis": lambda: self.calls.append("analysis")
                }
                callbacks[stage] = open_recording
                self.context._before_replay_change = callbacks["replay"]
                self.context._reset_live = callbacks["live"]
                self.context._reset_analysis = callbacks["analysis"]
                self.store.choose(self.pilot_b.profile_id)
                with self.assertRaisesRegex(RuntimeError, "Recording started"):
                    self.context.on_profile_changed(self.pilot_a, self.pilot_b)
                self.assertTrue(self.context.is_recording())
                self.assertEqual(self.context.identity.profile_id,
                                 self.pilot_a.profile_id)
                self.assertTrue(self.context._failed)
                self.store.choose(self.pilot_a.profile_id)

    def test_real_actions_link_context_store_and_original_feedback(self):
        shell = FakeShell()
        port = self.context.mount_actions(root=Mock(), shell=shell,
                                          app_version="v0.9.0")
        def choose(*args, **kwargs):
            return self.store.choose(self.pilot_b.profile_id)
        with patch("ui.legacy_actions_port_090.choose_profile",
                   side_effect=choose):
            self.assertTrue(shell.actions["on_change_profile"]())
        # Replay is invalidated before the modal can change ProfileStore,
        # and rechecked again during the actual owner transition.
        self.assertEqual(self.calls, ["replay", "replay", "live", "analysis"])
        self.assertEqual(self.context.identity.profile_id,
                         self.pilot_b.profile_id)
        self.assertEqual(port.identity.profile_id, self.pilot_b.profile_id)
        self.assertEqual(shell.identities[-1]["pilot"], "Test B")
        # Production 0.9 shows a public-repository safety warning before
        # opening the local-only legacy form. This unit runs headless.
        import bug_reports
        from ui import bug_report
        original=bug_reports.submit_report
        original_ui=bug_report.submit_report
        try:
            with patch("ui.legacy_actions_port_090.messagebox.showwarning") as warn:
                with patch("ui.legacy_actions_port_090.show_report_dialog") as report:
                    shell.actions["on_report_bug"]()
                    report.assert_called_once()
                    warn.assert_called_once()
                    with self.assertRaises(bug_reports.ReportError):
                        bug_report.submit_report("REPORT-123456789ABC")
        finally:
            bug_reports.submit_report=original
            bug_report.submit_report=original_ui

    def test_constructor_requires_verified_host_dependencies(self):
        with self.assertRaises(TypeError):
            ProductionContext090(
                store=self.store, identity=self.pilot_a,
                before_replay_change=None, reset_live=lambda: None,
                reset_analysis=lambda: None)
        self.store.choose(self.pilot_b.profile_id)
        with self.assertRaisesRegex(RuntimeError, "disagree"):
            ProductionContext090(
                store=self.store, identity=self.pilot_a,
                before_replay_change=lambda: None, reset_live=lambda: None,
                reset_analysis=lambda: None)


if __name__ == "__main__":
    unittest.main()
