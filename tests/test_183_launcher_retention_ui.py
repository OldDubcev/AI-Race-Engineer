"""Launcher 1.8.3 retention policy and explicit on-demand check.

No GitHub network, tkinter window, PowerShell, personal data or executable.
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))
import launcher_binary_update as updater
import launcher_host as host


class Launcher183RetentionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.runtimes = self.root / "launcher-runtimes"
        self.runtimes.mkdir()
        self.external = self.root / "manually-extracted-1.8.3"
        self.external.mkdir()
        (self.external / "user-file.txt").write_text("never delete", encoding="utf-8")

    def runtime(self, version, *, verified=True):
        folder = self.runtimes / ("launcher-v" + version)
        child = folder / updater.RUNTIME_FOLDER
        child.mkdir(parents=True)
        exe = child / updater.EXECUTABLE
        exe.write_bytes(b"TEST launcher runtime")
        if verified:
            (folder / updater.MANAGED_MARKER).write_text(updater.SCHEMA, encoding="ascii")
        return exe

    def test_three_versions_keep_current_one_previous_and_no_external_files(self):
        first = self.runtime("1.8.4")
        previous = self.runtime("2.0.0")
        active = self.runtime("2.1.0")
        removed = updater.prune_verified_launcher_history(self.runtimes, active)
        self.assertEqual(removed, [first.parent.parent])
        self.assertFalse(first.exists())
        self.assertTrue(previous.exists())
        self.assertTrue(active.exists())
        self.assertEqual((self.external / "user-file.txt").read_text(), "never delete")
        self.assertEqual(updater.prune_verified_launcher_history(self.runtimes, active), [])

    def test_first_manual_version_is_never_deleted(self):
        first = self.runtime("2.0.0")
        second = self.runtime("2.1.0")
        self.assertEqual(
            updater.prune_verified_launcher_history(self.runtimes,
                                                    self.external / updater.EXECUTABLE), []
        )
        self.assertTrue(first.exists())
        self.assertTrue(second.exists())
        self.assertTrue(self.external.exists())

    def test_dont_delete_unverified_newer_or_malformed_sibling(self):
        old = self.runtime("1.8.4")
        active = self.runtime("2.0.0")
        newer = self.runtime("2.1.0", verified=False)
        strange = self.runtimes / "launcher-v2.0.0-malformed"
        strange.mkdir()
        (strange / "sentinel.txt").write_text("untouched")
        self.assertEqual(updater.prune_verified_launcher_history(self.runtimes, active), [])
        self.assertTrue(old.exists())
        self.assertTrue(newer.exists())
        self.assertTrue((strange / "sentinel.txt").exists())

    def test_only_approved_marker_allows_delete_and_newer_staged_stays(self):
        ancient = self.runtime("1.8.4")
        previous = self.runtime("2.0.0")
        active = self.runtime("2.1.0")
        staged = self.runtime("2.2.0")
        self.assertEqual(updater.prune_verified_launcher_history(self.runtimes, active),
                         [ancient.parent.parent])
        self.assertTrue(previous.exists())
        self.assertTrue(staged.exists())

    def test_unmarked_active_and_marker_symlink_never_trigger_deletion(self):
        ancient = self.runtime("1.8.4")
        active = self.runtime("2.0.0", verified=False)
        self.assertEqual(updater.prune_verified_launcher_history(self.runtimes, active), [])
        self.assertTrue(ancient.exists())

    def test_antivirus_lock_does_not_break_current_launcher(self):
        ancient = self.runtime("1.8.4")
        previous = self.runtime("2.0.0")
        active = self.runtime("2.1.0")
        real = updater.shutil.rmtree
        def deny(path, *args, **kwargs):
            if Path(path) == ancient.parent.parent:
                raise PermissionError("locked by antivirus")
            return real(path, *args, **kwargs)
        with mock.patch.object(updater.shutil, "rmtree", side_effect=deny):
            self.assertEqual(updater.prune_verified_launcher_history(self.runtimes, active), [])
        self.assertTrue(ancient.exists())
        self.assertTrue(previous.exists())
        self.assertTrue(active.exists())

    def test_switch_checks_manual_helper_command(self):
        with mock.patch.object(host, "_launcher_183_identity", return_value="1.8.3"), \
             mock.patch.object(host.sys, "executable", "AI Race Launcher.exe"), \
             mock.patch.object(host.os, "name", "nt"), \
             mock.patch("subprocess.CREATE_NO_WINDOW", 0x08000000, create=True), \
             mock.patch("subprocess.Popen") as popen:
            host._spawn_launcher_update_check(manual=True)
        self.assertEqual(popen.call_args.args[0],
                         ["AI Race Launcher.exe", "--check-launcher-update-manual"])
        self.assertEqual(popen.call_args.kwargs["creationflags"], 0x08000000)

    def test_ui_host_corrects_signed_manager_caption_without_resigning_source(self):
        source = (ROOT / "client" / "launcher_host.py").read_text(encoding="utf-8")
        self.assertIn("Проверить обновления Launcher", source)
        self.assertIn("Launcher v" + '" + version', source)
        self.assertIn("--check-launcher-update-manual", source)
        self.assertIn("root.title(\"AI Race Engineer — Launcher\")", source)
        self.assertIn("prune_verified_launcher_history", source)
        self.assertNotIn("(BASE/'manager.py').write_text", source)


if __name__ == "__main__":
    unittest.main()
