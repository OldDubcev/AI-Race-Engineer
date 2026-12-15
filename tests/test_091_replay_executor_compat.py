"""Frozen 1.8.1 compatibility: no signed 0.9 source may require concurrent.

Existing Launcher has threading and queue, not concurrent.futures. Exercise the
actual one-worker replacement's ordering, asynchronous close and cancellation.
"""
import ast
from pathlib import Path
import sys
import threading
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
from ui.thread_pool_090 import ThreadPoolExecutor, CancelledError


class FrozenLauncherReplayExecutorTests(unittest.TestCase):
    def test_every_shipped_app_module_avoids_concurrent_import(self):
        for path in (ROOT/"app").rglob("*.py"):
            tree=ast.parse(path.read_text(encoding="utf-8"),filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node,ast.ImportFrom):
                    self.assertFalse((node.module or "").startswith("concurrent"),
                                     str(path))
                if isinstance(node,ast.Import):
                    self.assertFalse(any(x.name.startswith("concurrent")
                                         for x in node.names),str(path))

    def test_serial_ordering_and_nonblocking_result_poll(self):
        names=[]
        executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix="test-replay")
        try:
            def task(n):
                names.append(n)
                return n*3
            f1=executor.submit(task,1)
            f2=executor.submit(task,2)
            self.assertEqual(f1.result(timeout=5),3)
            self.assertEqual(f2.result(timeout=5),6)
            self.assertEqual(names,[1,2])
            self.assertTrue(f1.done())
        finally:
            executor.shutdown(wait=True)
        with self.assertRaises(RuntimeError):
            executor.submit(lambda:None)

    def test_running_worker_finishes_but_queued_task_is_cancelled(self):
        started=threading.Event()
        release=threading.Event()
        executor=ThreadPoolExecutor(max_workers=1)
        def work():
            started.set()
            release.wait(5)
            return "finished"
        active=executor.submit(work)
        self.assertTrue(started.wait(5))
        waiting=executor.submit(lambda: "unsafe queued work")
        executor.shutdown(wait=False,cancel_futures=True)
        self.assertTrue(waiting.done())
        with self.assertRaises(CancelledError):
            waiting.result(timeout=0)
        release.set()
        self.assertEqual(active.result(timeout=5),"finished")
        executor.shutdown(wait=True)

    def test_cursor_close_finishes_after_read_even_if_shutdown_nowait(self):
        executor=ThreadPoolExecutor(max_workers=1)
        calls=[]
        try:
            one=executor.submit(lambda:calls.append("read"))
            closed=executor.submit(lambda:calls.append("close"))
            executor.shutdown(wait=False,cancel_futures=False)
            closed.result(timeout=5)
            self.assertEqual(calls,["read","close"])
            self.assertTrue(one.done())
        finally:
            executor.shutdown(wait=True)

    def test_exceptions_are_delivered_to_the_polling_thread(self):
        executor=ThreadPoolExecutor(max_workers=1)
        try:
            def bad():
                raise ValueError("invalid SQLite archive")
            task=executor.submit(bad)
            with self.assertRaisesRegex(ValueError,"invalid SQLite archive"):
                task.result(timeout=5)
        finally:
            executor.shutdown(wait=True)


if __name__=="__main__":
    unittest.main()
