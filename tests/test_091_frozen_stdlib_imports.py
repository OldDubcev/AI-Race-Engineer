"""Regression for startup via published Launcher 1.8.1 frozen stdlib.

The installed Launcher has no concurrent.futures. A signed source update
must import the COMPLETE application graph without this optional package.
"""
import builtins
from pathlib import Path
import sys
import threading
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
from ui.owned_replay_host_090 import _ImportTask090


class FrozenStdlibCompatTests(unittest.TestCase):
    def test_import_worker_has_no_concurrent_dependency(self):
        source=(ROOT/"app"/"ui"/"owned_replay_host_090.py").read_text(
            encoding="utf-8")
        self.assertNotIn("from concurrent",source)
        self.assertNotIn("ThreadPoolExecutor(",source)
        done=threading.Event()
        task=_ImportTask090(lambda: done.set() or "accepted")
        self.assertTrue(done.wait(5))
        self.assertTrue(task.done())
        self.assertEqual(task.result(),"accepted")

    def test_import_worker_captures_error_on_gui_thread(self):
        def fail():
            raise ValueError("the file was invalid")
        task=_ImportTask090(fail)
        self.assertTrue(task._done.wait(5))
        with self.assertRaisesRegex(ValueError,"the file was invalid"):
            task.result()

    def test_import_worker_is_not_cancelled_in_middle_of_write(self):
        started=threading.Event()
        finish=threading.Event()
        def work():
            started.set()
            finish.wait(5)
            return "transaction committed"
        task=_ImportTask090(work)
        self.assertTrue(started.wait(5))
        self.assertFalse(task.done())
        with self.assertRaisesRegex(RuntimeError,"not finished"):
            task.result()
        finish.set()
        self.assertTrue(task._done.wait(5))
        self.assertEqual(task.result(),"transaction committed")

    def test_frozen_bootstrap_healthcheck_imports_real_host(self):
        code=(ROOT/"app"/"production_bootstrap_090.py").read_text("utf-8")
        pos=code.index("if args.healthcheck:")
        tail=code[pos:code.index("if args.probe_ui:",pos)]
        self.assertIn("from g1_integrated_host_090 import G1IntegratedHost090",tail)
        self.assertIn("from profiles import ProfileStore",tail)


if __name__=="__main__":
    unittest.main()
