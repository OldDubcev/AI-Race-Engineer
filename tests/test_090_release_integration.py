"""Release integration gates with the REAL ProfileStore and Replay worker.

All files and SQLite registry are created under TemporaryDirectory: never
touches LOCALAPPDATA, user profiles, installed 0.8.4, or actual game data.
The fake Replay reader returns synthetic snapshots and never writes to SQLite.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from profiles import ProfileStore
from ui.replay_access_guard_090 import ReplayAccessGuard
from ui.replay_overview_worker import ReplayOverviewWorker
from ui.overview_presentation_090 import read_overview


def synthetic_rows():
    return [
        (0, {"data": {"lap": 1, "lastlap": 0}}),
        (1, {"data": {"lap": 2, "lastlap": 91000}}),
        (2, {"data": {"lap": 3, "lastlap": 89000}}),
    ]


class RealProfileIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = ProfileStore(self.temp.name)
        self.owner = self.store.create("Test Pilot", "Race Engineer")
        self.other = self.store.create("Other Pilot", "Second Engineer")
        self.path = self.store.recording_dir(self.owner.profile_id) / "test.sqlite"
        self.path.write_bytes(b"synthetic-not-an-actual-replay")
        self.store.register_recording(
            self.owner.profile_id, self.path,
            session_uid="a" * 16, packet_format=2025, player_car_index=0)
        self.writing = set()
        self.guard = ReplayAccessGuard(
            self.store, is_recording_active=lambda path: path in self.writing)

    def test_registered_recording_owned_by_selected_profile(self):
        self.assertIs(self.guard(self.owner.profile_id, self.path), True)
        self.assertIs(self.guard(self.other.profile_id, self.path), False)

    def test_revocation_is_effective_when_switching_actual_profile(self):
        self.store.choose(self.other.profile_id)
        self.assertIs(self.guard(self.owner.profile_id, self.path), False)
        self.assertIs(self.guard(self.other.profile_id, self.path), False)

    def test_real_store_rejects_unregistered_and_actively_written_file(self):
        extra = self.path.with_name("unregistered.sqlite")
        extra.write_bytes(b"test")
        self.assertIs(self.guard(self.owner.profile_id, extra), False)
        self.writing.add(self.path.resolve())
        self.assertIs(self.guard(self.owner.profile_id, self.path), False)

    def test_worker_end_to_end_measured_overview_while_authorized(self):
        observations = []
        def loader(path, *, clean):
            observations.append((Path(path).name, clean))
            return synthetic_rows()
        worker = ReplayOverviewWorker(self.guard, loader=loader)
        self.addCleanup(worker.close)
        worker.request(self.owner.profile_id, self.path, selected_laps=(1, 2))
        end = time.monotonic() + 5.0
        event = None
        while time.monotonic() < end:
            event = worker.poll()
            if event is not None:
                break
            time.sleep(.005)
        self.assertIsNotNone(event)
        kind, result = event
        self.assertEqual(kind, "ready")
        view = read_overview(result)
        self.assertEqual(view["status"], "ready")
        self.assertEqual(view["count"], 2)
        self.assertIsNotNone(view["comparison"])
        self.assertEqual(observations, [("test.sqlite", True)])

    def test_worker_blocks_revoked_profile_without_touching_loader(self):
        reads = []
        worker = ReplayOverviewWorker(
            self.guard, loader=lambda path, **kwargs: reads.append(str(path)))
        self.addCleanup(worker.close)
        self.store.choose(self.other.profile_id)
        worker.request(self.owner.profile_id, self.path)
        end = time.monotonic() + 5.0
        event = None
        while time.monotonic() < end:
            event = worker.poll()
            if event is not None:
                break
            time.sleep(.005)
        self.assertIsNotNone(event)
        self.assertEqual(event[0], "error")
        self.assertEqual(reads, [])


class IntegrationBoundaryTests(unittest.TestCase):
    def test_workflow_uses_bounded_explicit_frozen_exe_gate(self):
        workflow = (Path(__file__).resolve().parents[1] /
                    ".github" / "workflows" / "tests.yml").read_text(
                        encoding="utf-8")
        self.assertIn("cancel-in-progress: true", workflow)
        self.assertIn("workflow_dispatch", workflow)
        self.assertIn("github.event.pull_request.draft == false", workflow)
        self.assertIn("timeout-minutes: 18", workflow)

    def test_replay_worker_never_calls_tk_from_background_thread(self):
        worker = (Path(__file__).resolve().parents[1] / "app" / "ui" /
                  "replay_overview_worker.py").read_text(encoding="utf-8")
        self.assertNotIn("import tkinter", worker)
        self.assertNotIn(".after(", worker)


if __name__ == "__main__":
    unittest.main()
