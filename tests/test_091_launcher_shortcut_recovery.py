"""0.9.1 Launcher maintenance: shortcut target/icon/hidden PowerShell regressions.

The desktop is never modified. PowerShell is mocked and app Data is untouched.
"""
import pathlib
import sys
import unittest
from unittest import mock

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"client"))
import manager
import update_center


class LauncherShortcut091Tests(unittest.TestCase):
    def test_windows_frozen_shortcut_targets_current_exe_and_icon(self):
        with mock.patch.object(manager.os,"name","nt"), \
             mock.patch.object(manager.sys,"frozen",True,create=True), \
             mock.patch.object(manager.sys,"executable",r"C:\\New Build\\AI Race Launcher.exe"), \
             mock.patch.object(manager.subprocess,"CREATE_NO_WINDOW",0x08000000,create=True), \
             mock.patch.object(manager.subprocess,"run") as run, \
             mock.patch.object(manager,"log") as log:
            manager.shortcut()
        args,kwargs=run.call_args
        self.assertEqual(args[0][:3],
                         ["powershell.exe","-NoProfile","-NonInteractive"])
        self.assertEqual(args[0][3:5],["-WindowStyle","Hidden"])
        self.assertNotIn("shell",kwargs)
        self.assertEqual(kwargs["creationflags"],0x08000000)
        self.assertTrue(kwargs["check"])
        env=kwargs["env"]
        self.assertEqual(env["ARE_LAUNCH"],r"C:\\New Build\\AI Race Launcher.exe")
        self.assertEqual(env["ARE_LAUNCH_ICON"],
                         r"C:\\New Build\\AI Race Launcher.exe,0")
        script=args[0][-1]
        self.assertIn("Test-Path -LiteralPath $target -PathType Leaf",script)
        self.assertIn("$s.TargetPath=$target",script)
        self.assertIn("$s.WorkingDirectory=Split-Path -Parent $target",script)
        self.assertIn("$s.IconLocation=$env:ARE_LAUNCH_ICON",script)
        self.assertIn("Shortcut target mismatch",script)
        self.assertIn("$s.Save()",script)
        self.assertNotIn(r"C:\\New Build",script)  # paths via env, not shell injection
        log.assert_called_once_with("Ярлык восстановлен")

    def test_nonfrozen_fallback_keeps_development_target(self):
        with mock.patch.object(manager.os,"name","nt"), \
             mock.patch.object(manager.sys,"frozen",False,create=True), \
             mock.patch.object(manager.subprocess,"run") as run, \
             mock.patch.object(manager,"log"):
            manager.shortcut()
        env=run.call_args.kwargs["env"]
        self.assertTrue(env["ARE_LAUNCH"].endswith("LAUNCH.bat"))
        self.assertEqual(env["ARE_LAUNCH_ICON"],"")

    def test_nonwindows_refuses_without_changing_shortcut(self):
        with mock.patch.object(manager.os,"name","posix"), \
             mock.patch.object(manager.subprocess,"run") as run:
            with self.assertRaisesRegex(ValueError,"Windows"):
                manager.shortcut()
            run.assert_not_called()

    def test_gh_cli_already_has_console_suppression(self):
        # #14 requires real Windows repro as well, but startup gh is not
        # allowed to lose its prior CREATE_NO_WINDOW protection.
        with mock.patch.object(update_center.os,"name","nt"), \
             mock.patch.object(update_center,"gh_exe",return_value="gh.exe"), \
             mock.patch.object(update_center.subprocess,"CREATE_NO_WINDOW",
                               0x08000000,create=True), \
             mock.patch.object(update_center.subprocess,"run") as run:
            run.return_value.returncode=0
            run.return_value.stdout=b"[]"
            self.assertEqual(update_center.run_gh(["api","repos/x"]),b"[]")
        self.assertEqual(run.call_args.kwargs["creationflags"],0x08000000)
        self.assertEqual(run.call_args.kwargs["timeout"],45)
        self.assertTrue(run.call_args.kwargs["capture_output"])


if __name__=="__main__":
    unittest.main()
