"""Simulated race terminal evidence -> real SQLite Replay library; no PS5."""
import sqlite3
from contextlib import closing
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from profiles import ProfileStore
from replay import Archive, load
from replay_flashback_090 import build_clean_index_090
from recording_sink_090 import RecordingSink090


UID = 0x123456789ABC


def frame(packet_id, *, size, event=None):
    raw = bytearray(size)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = packet_id
    struct.pack_into("<Q", raw, 7, UID)
    raw[27] = 0
    if packet_id == 1:
        raw[35] = 15  # Race
        raw[36] = 3   # Bahrain
    if packet_id == 6:
        struct.pack_into("<H", raw, 29, 285)
    if packet_id == 2:
        raw[62] = 1  # player position
        raw[63] = 2  # lap
    if event:
        raw[29:33] = event
    return bytes(raw)


class SimulatedRaceRecording090Tests(unittest.TestCase):
    def test_multi_lap_race_preserves_flashback_and_safety_car_packets(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "Data")
            identity = store.choose(store.create("Smoke Pilot", "Smoke Engineer").profile_id)
            root = store.recording_dir(identity.profile_id, create=True)
            stage = root / ".pending"
            stage.mkdir()
            sink = RecordingSink090(
                store=store, identity=identity, archive=Archive(stage),
                completed_only=True)
            uid = UID.to_bytes(8, "little").hex()
            now = 1000.0
            def send(payload, *, lap=None, clock=None):
                nonlocal now
                now += 1.1
                if clock is not None:
                    raw = bytearray(payload)
                    struct.pack_into("<f", raw, 15, clock)
                    payload = bytes(raw)
                state = (SimpleNamespace(
                    status="LIVE", session_uid=uid, player_car_index=0,
                    data={"speed": 285, "lap": lap}, field={})
                    if lap is not None else None)
                return sink.accept(payload, now, snapshot=state)

            send(frame(1, size=926), clock=0.0)
            send(frame(6, size=1448), lap=1, clock=10.0)
            send(frame(6, size=1448), lap=99, clock=40.0)
            flashback = bytearray(frame(3, size=45, event=b"FLBK"))
            struct.pack_into("<If", flashback, 33, 5, 20.0)
            send(bytes(flashback), clock=41.0)
            send(frame(6, size=1448), lap=2, clock=20.5)
            send(frame(6, size=1448), lap=2, clock=22.0)
            safety = bytearray(frame(3, size=45, event=b"SCAR"))
            safety[33] = 1
            send(bytes(safety), clock=25.0)
            send(frame(6, size=1448), lap=3, clock=65.0)
            self.assertEqual(sink.completed_count, 0)
            send(frame(3, size=45, event=b"CHQF"), clock=80.0)
            send(frame(3, size=45, event=b"SEND"), clock=81.0)
            send(frame(8, size=1134), clock=82.0)
            self.assertEqual(sink.completed_count, 1)
            saved = list(root.glob("*.sqlite"))
            self.assertEqual(len(saved), 1)
            self.assertEqual(list(stage.glob("*.sqlite")), [])
            with closing(sqlite3.connect(saved[0])) as db:
                raw_types = [__import__("zlib").decompress(blob)[6]
                             for (blob,) in db.execute("select b from packets order by rowid")]
            self.assertIn(3, raw_types)
            self.assertIn(8, raw_types)
            self.assertGreaterEqual(raw_types.count(6), 4)
            self.assertGreaterEqual(len(load(saved[0])), 3)
            # This is the actual production Replay Studio index, not the
            # legacy snapshot loader. Verify retained RAW game chronology.
            index = build_clean_index_090(
                saved[0], profile_id=identity.profile_id,
                authorize=lambda profile_id, path: (
                    profile_id == identity.profile_id and path == saved[0]))
            self.assertFalse(index.unresolved_flashback)
            self.assertEqual(index.flashback_count, 1)
            game_times = [ref.game_seconds for ref in index.references]
            self.assertEqual(game_times, sorted(game_times))
            self.assertNotIn(40.0, game_times)
            self.assertIn(20.5, game_times)
            self.assertIn(22.0, game_times)
            self.assertIn(65.0, game_times)
            self.assertGreater(index.discarded_references, 0)
            sink.close()

    def test_early_exit_does_not_publish_incomplete_race(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "Data")
            identity = store.create("Smoke Pilot", "Smoke Engineer")
            identity = store.choose(identity.profile_id)
            root = store.recording_dir(identity.profile_id, create=True)
            stage = root / ".pending"
            stage.mkdir()
            sink = RecordingSink090(
                store=store, identity=identity, archive=Archive(stage),
                completed_only=True)
            sink.accept(frame(1, size=926), 1000.0)
            sink.accept(frame(3, size=45, event=b"SEND"), 1000.1)
            self.assertEqual(len(list(stage.glob("*.sqlite"))), 1)
            sink.close()
            self.assertEqual(list(stage.glob("*.sqlite")), [])
            self.assertEqual(list(root.glob("*.sqlite")), [])
            self.assertEqual(sink.completed_count, 0)
            self.assertEqual(sink.discarded_count, 1)
            with closing(sqlite3.connect(store.db_path)) as registry:
                self.assertEqual(registry.execute(
                    "select count(*) from sessions where profile_id=?",
                    (identity.profile_id,)).fetchone()[0], 0)

    def test_pending_not_published_until_verified_finish(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "Data")
            identity = store.create("Smoke Pilot", "Smoke Engineer")
            identity = store.choose(identity.profile_id)
            root = store.recording_dir(identity.profile_id, create=True)
            stage = root / ".pending"
            stage.mkdir()
            sink = RecordingSink090(
                store=store, identity=identity, archive=Archive(stage),
                completed_only=True)
            now = 1000.0
            snapshot = SimpleNamespace(
                status="LIVE", session_uid=UID.to_bytes(8, "little").hex(),
                player_car_index=0,
                data={"speed": 285, "lap": 2}, field={})
            def accept(payload, state=None):
                nonlocal now
                now += 0.1
                return sink.accept(payload, now, snapshot=state)

            accept(frame(1, size=926))
            accept(frame(6, size=1448), snapshot)
            accept(frame(3, size=45, event=b"SEND"))
            self.assertEqual(sink.completed_count, 0)
            self.assertEqual(list(root.glob("*.sqlite")), [])
            self.assertEqual(len(list(stage.glob("*.sqlite"))), 1)

            accept(frame(3, size=45, event=b"CHQF"))
            self.assertEqual(sink.completed_count, 0)
            accept(frame(8, size=1134))
            self.assertEqual(sink.completed_count, 1)
            self.assertEqual(list(stage.glob("*.sqlite")), [])
            saved = list(root.glob("*.sqlite"))
            self.assertEqual(len(saved), 1)
            with closing(sqlite3.connect(saved[0])) as db:
                self.assertGreater(db.execute("select count(*) from packets").fetchone()[0], 0)
                self.assertGreater(db.execute("select count(*) from snapshots").fetchone()[0], 0)
            self.assertEqual(len(load(saved[0])), 1)
            with closing(sqlite3.connect(store.db_path)) as registry:
                self.assertEqual(registry.execute("select count(*) from sessions where profile_id=?", (identity.profile_id,)).fetchone()[0], 1)
            sink.close()


if __name__ == "__main__":
    unittest.main()
