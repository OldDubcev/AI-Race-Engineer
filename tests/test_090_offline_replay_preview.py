"""Offline live-data preview tests; all registries and race frames are synthetic.

The production profile store is used ONLY to prepare temp fixtures; preview
adapter never instantiates it, creates user data, or modifies a registry.
"""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import json
import os
import sqlite3
import struct
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from profiles import ProfileStore
from ui.offline_registry_090 import OfflineProfileRegistry090, OfflineRegistryError
from ui.owned_replay_host_090 import OwnedReplayHost090
from ui.replay_access_guard_090 import ReplayAccessGuard
from ui.replay_readonly_090 import load_readonly
from ui.overview_model import build_overview

spec = importlib.util.spec_from_file_location(
    "offline_preview_090", ROOT / "ci" / "preview_owned_replay_090.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def make_packet(clock):
    data = bytearray(48)
    data[:2] = b"\\xea\\x07"
    data[6] = 1
    struct.pack_into("<fII", data, 15, clock, 0, 0)
    return bytes(data)


class OfflineReplayTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        store = ProfileStore(self.root)
        self.owner = store.create("Driver One", "Engineer")
        self.foreign = store.create("Driver Two", "Engineer")
        self.path = store.recording_dir(self.owner.profile_id) / "complete.sqlite"
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE snapshots(t REAL, state TEXT)")
            db.execute("CREATE TABLE packets(t REAL, b BLOB)")
            for i, lap in enumerate([1, 2, 3, 4]):
                state = {"data": {"lap": lap, "lastlap": 0 if i == 0 else
                                  [0, 91000, 89500, 89000][i]}}
                db.execute("INSERT INTO snapshots VALUES (?,?)",
                           (float(i), json.dumps(state)))
            for clock in (0.25, 1.25, 2.25, 3.25, 4.25):
                db.execute("INSERT INTO packets VALUES (?,?)",
                           (clock, make_packet(clock)))
            db.commit()
        store.register_recording(self.owner.profile_id, self.path,
                                 session_uid="a" * 16,
                                 packet_format=2025, player_car_index=0)
        self.store = store
        self.offline = OfflineProfileRegistry090(self.root)
        self.start_bytes = (self.root / "registry.sqlite").read_bytes()
        os.utime(self.path, (time.time() - 300, time.time() - 300))

    def test_adapter_reads_existing_profile_without_modifying_registry(self):
        self.assertEqual(self.offline.active().profile_id, self.owner.profile_id)
        self.assertEqual(len(self.offline.sessions(self.owner.profile_id)), 1)
        self.assertEqual(self.start_bytes, (self.root / "registry.sqlite").read_bytes())
        self.assertEqual(self.offline.owned_legacy(self.owner.profile_id), ())
        with self.assertRaises(OfflineRegistryError):
            self.offline.recording_dir(self.owner.profile_id, create=True)

    def test_missing_registry_fail_closed_does_not_create_it(self):
        sub = self.root / "missing_data"
        sub.mkdir()
        with self.assertRaises(OfflineRegistryError):
            OfflineProfileRegistry090(sub)
        self.assertFalse((sub / "registry.sqlite").exists())

    def test_only_owned_registered_sources_in_browser(self):
        class MockShell:
            renderers = None
            def __init__(self): self.screens = {}
            def register_screen(self, key, fn): self.screens[key] = fn
            def unregister_screen(self, key): self.screens.pop(key, None)
            def set_source_status(self, message): pass
            def select(self, key): pass
        class MockController:
            def invalidate(self): pass
            def close(self): pass
        shell = MockShell()
        host = OwnedReplayHost090(
            shell, self.offline, is_recording_active=module.is_safe_completed_recording,
            controller=MockController())
        self.assertEqual(host.sources(), (("complete.sqlite", self.path),))
        self.assertFalse(host.guard(self.foreign.profile_id, self.path))
        host.close()

    def test_recently_modified_recording_not_accepted(self):
        os.utime(self.path, None)
        self.assertTrue(module.is_safe_completed_recording(self.path))
        os.utime(self.path, (time.time()-300, time.time()-300))
        self.assertFalse(module.is_safe_completed_recording(self.path))

    def test_sidecar_blocks_unsafe_replay(self):
        for suffix in ("-wal", "-shm", "-journal"):
            with self.subTest(suffix=suffix):
                sidecar = Path(str(self.path) + suffix)
                sidecar.write_bytes(b"busy")
                self.assertTrue(module.is_safe_completed_recording(self.path))
                sidecar.unlink()

    def test_preview_cli_requires_explicit_offline_and_root(self):
        for arguments in ([], ["--offline"], ["--data-root", str(self.root)]):
            with self.subTest(arguments=arguments), self.assertRaises(SystemExit):
                module.parse_args(arguments)
        args = module.parse_args(["--offline", "--data-root", str(self.root)])
        self.assertEqual(args.data_root, self.root)

    def test_readonly_real_sqlite_clean_replay_produces_measured_laps(self):
        registry_before = (self.root / "registry.sqlite").read_bytes()
        recording_before = self.path.read_bytes()
        policy = ReplayAccessGuard(
            self.offline, is_recording_active=module.is_safe_completed_recording)
        self.assertIs(policy(self.owner.profile_id, self.path), True)
        rows = load_readonly(self.path, clean=True)
        model = build_overview(rows)
        self.assertGreaterEqual(model["lap_count"], 2)
        self.assertEqual(model["availability"], "ready")
        self.assertEqual(recording_before, self.path.read_bytes())
        self.assertEqual(registry_before, (self.root / "registry.sqlite").read_bytes())

    def test_no_profile_switch_mutation_offline(self):
        self.store.choose(self.foreign.profile_id)
        self.assertEqual(self.offline.active().profile_id, self.foreign.profile_id)
        self.assertEqual(self.offline.sessions(self.foreign.profile_id), [])
        self.assertIsNone(self.offline.get("00000000-0000-0000-0000-000000000000"))


if __name__ == "__main__":
    unittest.main()
