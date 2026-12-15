"""Launcher #14: subprocess window prevention without real process launches."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"client"))
import manager
import update_worker as worker


class LauncherWorkerConsoleTests(unittest.TestCase):
    def test_creation_flags_are_windows_only(self):
        with mock.patch.object(manager.os,"name","nt"), \
             mock.patch.object(manager.subprocess,"CREATE_NO_WINDOW",0x08000000,create=True):
            self.assertEqual(manager.hidden_child_flags(),0x08000000)
            self.assertEqual(worker.hidden_child_flags(),0x08000000)
        with mock.patch.object(manager.os,"name","posix"):
            self.assertEqual(manager.hidden_child_flags(),0)
            self.assertEqual(worker.hidden_child_flags(),0)

    def test_frozen_launcher_starts_app_without_console(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)
            key="a"*20
            versions=base/"versions"/key
            versions.mkdir(parents=True)
            (versions/"production_bootstrap_090.py").write_text("pass",encoding="utf-8")
            (base/"active-version.txt").write_text(key,encoding="ascii")
            with mock.patch.object(manager,"BASE",base), \
                 mock.patch.object(manager,"LIB",base/"versions"), \
                 mock.patch.object(manager,"ACTIVE",base/"active-version.txt"), \
                 mock.patch.object(manager,"verify",return_value={
                     "version":"0.9.1","legacy":False,
                     "hashes":{"production_bootstrap_090.py":"synthetic"}}), \
                 mock.patch.object(manager,"log"), \
                 mock.patch.object(manager.sys,"frozen",True,create=True), \
                 mock.patch.object(manager.sys,"executable","AI Race Launcher.exe"), \
                 mock.patch.object(manager,"hidden_child_flags",return_value=0x08000000), \
                 mock.patch.object(manager.subprocess,"call",return_value=0) as call:
                self.assertEqual(manager.launch(key),0)
            args,kwargs=call.call_args
            self.assertEqual(args[0],["AI Race Launcher.exe","--run-version",key])
            self.assertEqual(kwargs["creationflags"],0x08000000)
            self.assertEqual(kwargs["env"]["ARE_LAUNCHER_BASE"],str(base))

    def test_manager_selftest_does_not_flash_console(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(worker,"hidden_child_flags",return_value=0x08000000), \
                 mock.patch.object(worker.subprocess,"run") as run, \
                 mock.patch.object(worker.sys,"frozen",True,create=True):
                run.return_value.returncode=0
                worker.selftest_manager(Path(td))
            self.assertEqual(run.call_args.kwargs["creationflags"],0x08000000)
            self.assertTrue(run.call_args.kwargs["capture_output"])
            self.assertEqual(run.call_args.kwargs["timeout"],25)

    def test_worker_reopens_launcher_hidden_after_install(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(worker.sys,"argv",["update_worker.py","--rollback",td]), \
                 mock.patch.object(worker,"rollback",return_value="a"*20), \
                 mock.patch.object(worker,"atomic_write"), \
                 mock.patch.object(worker,"hidden_child_flags",return_value=0x08000000), \
                 mock.patch.object(worker.sys,"frozen",True,create=True), \
                 mock.patch.object(worker.subprocess,"Popen") as popen:
                self.assertEqual(worker.run(),0)
            popen.assert_called_once()
            self.assertEqual(popen.call_args.kwargs["creationflags"],0x08000000)

    def test_gui_worker_spawn_uses_hidden_flags(self):
        source=(ROOT/"client"/"manager.py").read_text(encoding="utf-8")
        self.assertIn("subprocess.Popen(command,cwd=BASE,creationflags=hidden_child_flags())",source)


if __name__=="__main__":
    unittest.main()
