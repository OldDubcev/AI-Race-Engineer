"""Headless GUI coordinator guards: no Tk root, precise lifecycle tests."""
import pathlib
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
from ui.app_shell_090 import AppShell090
from ui.replay_overview_controller import ReplayOverviewController


class FakeShell:
    def __init__(self):
        self.tasks = {}
        self.next_id = 0
        self.status = []
        self.deleted = []
        self.registered = {}
    def after(self, delay, callback):
        self.next_id += 1
        self.tasks[self.next_id] = callback
        return self.next_id
    def after_cancel(self, task):
        self.tasks.pop(task, None)
    def set_source_status(self, value):
        self.status.append(value)
    def unregister_screen(self, section):
        self.deleted.append(section)
        self.registered.pop(section, None)
    def register_screen(self, section, factory):
        self.registered[section] = factory
    def tick(self):
        if not self.tasks:
            raise AssertionError("No scheduled callback")
        k = min(self.tasks)
        callback = self.tasks.pop(k)
        callback()


class FakeWorker:
    def __init__(self):
        self.calls = []
        self.next_event = None
        self.invalidations = 0
        self.closed = False
    def request(self, *args, **kwargs):
        self.calls.append((args, kwargs))
    def poll(self):
        event = self.next_event
        self.next_event = None
        return event
    def invalidate(self):
        self.invalidations += 1
    def close(self):
        self.closed = True


class ControllerTests(unittest.TestCase):
    def make(self):
        host, worker = FakeShell(), FakeWorker()
        return host, worker, ReplayOverviewController(
            host, lambda *args: True, worker=worker, interval_ms=80)

    def test_request_is_nonblocking_and_tk_polls(self):
        host, worker, ctl = self.make()
        ctl.open("pilot-1", "record.sqlite", (1, 2))
        self.assertEqual(len(worker.calls), 1)
        self.assertIn("загрузка", host.status[-1])
        self.assertEqual(len(host.tasks), 1)
        host.tick()
        self.assertEqual(len(host.tasks), 1)
        worker.next_event = ("error", "private/path")
        host.tick()
        self.assertIn("не удалось", host.status[-1])
        self.assertNotIn("private", host.status[-1])
        self.assertEqual(host.tasks, {})

    def test_ready_result_registers_screen_only_from_poll(self):
        host, worker, ctl = self.make()
        ctl.open("pilot-1", "record.sqlite")
        with patch("ui.replay_overview_controller.register_replay_overview") as reg:
            worker.next_event = ("ready", {"source": "retained-replay"})
            self.assertEqual(reg.call_count, 0)
            host.tick()
            reg.assert_called_once()
        self.assertIn("измеренные", host.status[-1])

    def test_invalid_data_from_worker_does_not_get_fake_screen(self):
        host, worker, ctl = self.make()
        ctl.open("pilot-1", "record.sqlite")
        worker.next_event = ("ready", {})
        with patch("ui.replay_overview_controller.register_replay_overview",
                   side_effect=ValueError("bad")):
            host.tick()
        self.assertIn("недостаточно", host.status[-1])

    def test_profile_switch_cancels_tk_callbacks_and_old_screen(self):
        host, worker, ctl = self.make()
        host.registered["overview"] = object()
        ctl.open("pilot-1", "record.sqlite")
        # Opening a different recording immediately clears the previous view.
        self.assertEqual(host.deleted, ["overview"])
        self.assertEqual(host.registered, {})
        ctl.invalidate()
        self.assertEqual(worker.invalidations, 1)
        self.assertEqual(host.tasks, {})
        self.assertEqual(host.registered, {})
        # Invalidation clears the section again to guarantee stale content
        # cannot survive a profile switch, even when it was already empty.
        self.assertEqual(host.deleted, ["overview", "overview"])
        self.assertEqual(host.status[-1], "Источник не подключён")

    def test_recording_switch_clears_old_chart_before_worker_returns(self):
        host, worker, ctl = self.make()
        host.registered["overview"] = object()
        ctl.open("pilot-1", "new_record.sqlite")
        self.assertEqual(host.registered, {})
        self.assertEqual(host.deleted, ["overview"])
        self.assertEqual(len(worker.calls), 1)
        self.assertEqual(len(host.tasks), 1)

    def test_close_is_idempotent_and_cannot_reopen(self):
        host, worker, ctl = self.make()
        ctl.open("pilot-1", "record.sqlite")
        ctl.close()
        ctl.close()
        self.assertTrue(worker.closed)
        self.assertEqual(host.tasks, {})
        with self.assertRaises(RuntimeError):
            ctl.open("pilot-1", "record.sqlite")

    def test_shell_removes_factory_and_resets_visible_section(self):
        selections = []
        class Fake:
            _nav_buttons = {"overview": True}
            renderers = {"overview": object()}
            current_section = "overview"
            def select(self, section):
                selections.append(section)
        f = Fake()
        AppShell090.unregister_screen(f, "overview")
        self.assertNotIn("overview", f.renderers)
        self.assertEqual(selections, ["overview"])
        with self.assertRaises(ValueError):
            AppShell090.unregister_screen(f, "missing")


if __name__ == "__main__":
    unittest.main()
