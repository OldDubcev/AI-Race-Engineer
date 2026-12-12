"""Replay access contract: only owned, inactive recordings may be read.

Synthetic isolated files; never instantiate or write a user's ProfileStore.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from ui.replay_access_guard_090 import ReplayAccessGuard


class FakeStore:
    def __init__(self, root):
        self.data_root = Path(root)
        self.active_id = "p1"
        self.people = {"p1", "p2"}
        self.ledger = {"p1": [], "p2": []}
        self.legacy = {"p1": [], "p2": []}

    def get(self, profile_id):
        return SimpleNamespace(profile_id=profile_id) if profile_id in self.people else None

    def active(self):
        return self.get(self.active_id)

    def recording_dir(self, profile_id, create=False):
        return self.data_root / "profiles" / profile_id / "recordings"

    def sessions(self, profile_id):
        return [(name,) for name in self.ledger[profile_id]]

    def owned_legacy(self, profile_id):
        return list(self.legacy[profile_id])


class ReplayAccessGuardTests(unittest.TestCase):
    def setUp(self):
        self.context = TemporaryDirectory()
        self.addCleanup(self.context.cleanup)
        self.root = Path(self.context.name)
        self.store = FakeStore(self.root)
        self.path = self.root / "profiles" / "p1" / "recordings" / "race.sqlite"
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"test-fixture")
        self.store.ledger["p1"] = [self.path.relative_to(self.root).as_posix()]
        self.busy = set()
        self.guard = ReplayAccessGuard(
            self.store, is_recording_active=lambda path: path in self.busy)

    def test_registered_recording_allowed(self):
        self.assertIs(self.guard("p1", self.path), True)

    def test_another_profile_or_deleted_profile_denied(self):
        self.assertIs(self.guard("p2", self.path), False)
        self.assertIs(self.guard("deleted", self.path), False)

    def test_inactive_selected_profile_denied(self):
        self.store.active_id = "p2"
        self.assertIs(self.guard("p1", self.path), False)

    def test_unregistered_file_in_own_folder_denied(self):
        other = self.path.with_name("unregistered.sqlite")
        other.write_bytes(b"test-fixture")
        self.assertIs(self.guard("p1", other), False)

    def test_unassigned_legacy_denied_until_explicitly_bound(self):
        legacy = self.root / "recordings" / "older.sqlite"
        legacy.parent.mkdir()
        legacy.write_bytes(b"legacy")
        self.assertIs(self.guard("p1", legacy), False)
        self.store.legacy["p1"] = [legacy]
        self.assertIs(self.guard("p1", legacy), True)
        self.assertIs(self.guard("p2", legacy), False)

    def test_unknown_writer_status_must_fail_closed(self):
        for state in (None, "unknown", 0):
            with self.subTest(state=state):
                guard = ReplayAccessGuard(
                    self.store, is_recording_active=lambda path: state)
                self.assertIs(guard("p1", self.path), False)

    def test_active_recording_denied(self):
        self.busy.add(self.path.resolve())
        self.assertIs(self.guard("p1", self.path), False)

    def test_symlink_recording_denied(self):
        link = self.path.with_name("link.sqlite")
        try:
            link.symlink_to(self.path)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation unsupported by this runner")
        self.assertIs(self.guard("p1", link), False)

    def test_symlinked_parent_denied(self):
        alias = self.root / "alias"
        try:
            alias.symlink_to(self.path.parent, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation unsupported by this runner")
        self.assertIs(self.guard("p1", alias / "race.sqlite"), False)

    def test_bad_file_and_missing_extension_denied(self):
        for value in (None, self.root / "missing.sqlite", self.path.parent):
            with self.subTest(value=value):
                self.assertIs(self.guard("p1", value), False)

    def test_registry_failure_denies_instead_of_opening_file(self):
        self.store.sessions = lambda profile_id: (_ for _ in ()).throw(
            RuntimeError("Registry unavailable"))
        self.assertIs(self.guard("p1", self.path), False)

    def test_live_writer_callback_is_mandatory(self):
        with self.assertRaises(TypeError):
            ReplayAccessGuard(self.store)
        with self.assertRaises(TypeError):
            ReplayAccessGuard(self.store, is_recording_active=False)


if __name__ == "__main__":
    unittest.main()
