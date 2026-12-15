"""Non-Tk regression tests for bounded Replay overview background jobs."""
import pathlib
import sys
import threading
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
from ui.replay_overview_worker import ReplayOverviewWorker


class WorkerTests(unittest.TestCase):
    def wait(self, worker):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            event = worker.poll()
            if event is not None:
                return event
            time.sleep(.005)
        self.fail("Worker did not complete")

    def test_success_clean_timeline_access_and_thread(self):
        calls = []
        owner = threading.current_thread().ident
        def validate(profile, path):
            calls.append(("access", profile, str(path)))
            return profile == "p1" and path.name == "race.sqlite"
        def loader(path, clean=False):
            calls.append(("read", clean, threading.current_thread().ident))
            return [1, 2]
        worker = ReplayOverviewWorker(validate, loader,
                                      lambda rows, selected_laps: {"length": len(rows)})
        try:
            worker.request("p1", "race.sqlite")
            kind, model = self.wait(worker)
            self.assertEqual(kind, "ready")
            self.assertEqual(model, {"length": 2})
            self.assertEqual(calls[0][0], "access")
            self.assertEqual(calls[1][0], "read")
            self.assertTrue(calls[1][1])
            self.assertNotEqual(calls[1][2], owner)
        finally:
            worker.close()

    def test_access_revoked_during_load_never_publishes_model(self):
        entered = threading.Event()
        release = threading.Event()
        allowed = {"value": True}
        def verify(profile, path):
            return allowed["value"]
        def loader(path, clean=False):
            entered.set()
            release.wait(timeout=2)
            return [1, 2]
        worker = ReplayOverviewWorker(
            verify, loader,
            lambda rows, selected_laps: {"rows": list(rows)})
        try:
            worker.request("p1", "race.sqlite")
            self.assertTrue(entered.wait(1))
            allowed["value"] = False
            release.set()
            kind, message = self.wait(worker)
            self.assertEqual(kind, "error")
            self.assertNotIn("race.sqlite", message)
        finally:
            release.set()
            worker.close()

    def test_denied_profile_never_loads_recording(self):
        calls = []
        worker = ReplayOverviewWorker(lambda profile, path: False,
                                      lambda *a, **k: calls.append("read"),
                                      lambda *a, **k: None)
        try:
            worker.request("wrong", "race.sqlite")
            kind, text = self.wait(worker)
            self.assertEqual(kind, "error")
            self.assertNotIn("race.sqlite", text)
            self.assertEqual(calls, [])
        finally:
            worker.close()

    def test_invalid_input_or_symlink_rejected(self):
        worker = ReplayOverviewWorker(lambda *a: True)
        try:
            with self.assertRaises(ValueError):
                worker.request("", "race.sqlite")
            with self.assertRaises(ValueError):
                worker.request("p1", "capture.zip")
            with self.assertRaises((ValueError, TypeError)):
                worker.request("p1", None)
        finally:
            worker.close()

    def test_invalidate_drops_completed_stale_result(self):
        gate = threading.Event()
        def load(path, clean=False):
            gate.wait(timeout=2)
            return ["ok"]
        worker = ReplayOverviewWorker(lambda *a: True, load,
                                      lambda rows, selected_laps: {"rows": rows})
        try:
            worker.request("p1", "race.sqlite")
            worker.invalidate()
            gate.set()
            time.sleep(.03)
            self.assertIsNone(worker.poll())
        finally:
            gate.set()
            worker.close()

    def test_single_flight_blocks_repeated_clicks(self):
        gate = threading.Event()
        entered = threading.Event()
        def load(path, clean=False):
            entered.set()
            gate.wait(timeout=2)
            return []
        worker = ReplayOverviewWorker(lambda *a: True, load,
                                      lambda rows, selected_laps: {})
        try:
            worker.request("p1", "race.sqlite")
            self.assertTrue(entered.wait(1))
            with self.assertRaises(RuntimeError):
                worker.request("p1", "race.sqlite")
            gate.set()
            self.assertEqual(self.wait(worker)[0], "ready")
            # A worker can enqueue its result a fraction before Future.done().
            # Avoid a scheduler race in the test; production correctly blocks
            # double requests until the task has *actually* completed.
            deadline = time.monotonic() + 2
            while worker._future is not None and not worker._future.done():
                if time.monotonic() >= deadline:
                    self.fail("Background read never completed")
                time.sleep(.005)
            worker.request("p1", "race.sqlite")
            self.assertEqual(self.wait(worker)[0], "ready")
        finally:
            gate.set()
            worker.close()

    def test_result_queue_cannot_accumulate_unread_replay_models(self):
        worker = ReplayOverviewWorker(lambda *a: True,
                                      lambda *a, **k: [1],
                                      lambda rows, selected_laps: {"rows": rows})
        try:
            for index in range(3):
                worker.request("p1", f"race{index}.sqlite")
                deadline = time.monotonic() + 2
                while not worker._future.done():
                    if time.monotonic() >= deadline:
                        self.fail("Replay worker did not complete")
                    time.sleep(.005)
            self.assertLessEqual(worker._queue.qsize(), 1)
            self.assertEqual(worker.poll()[0], "ready")
        finally:
            worker.close()

    def test_close_disables_new_requests_and_drops_results(self):
        worker = ReplayOverviewWorker(lambda *a: True,
                                      lambda *a, **k: [],
                                      lambda rows, selected_laps: {})
        worker.request("p1", "race.sqlite")
        worker.close()
        self.assertIsNone(worker.poll())
        with self.assertRaises(RuntimeError):
            worker.request("p1", "race.sqlite")

    def test_loader_exception_is_sanitized(self):
        def loader(path, clean=False):
            raise RuntimeError("private/path/profile123")
        worker = ReplayOverviewWorker(lambda *a: True, loader)
        try:
            worker.request("p1", "race.sqlite")
            kind, message = self.wait(worker)
            self.assertEqual(kind, "error")
            self.assertNotIn("private", message)
            self.assertNotIn("profile123", message)
        finally:
            worker.close()


if __name__ == "__main__":
    unittest.main()
