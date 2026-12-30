"""G3.1: persistent clean-index cache acceptance and fail-closed regression."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from replay_index_cache_090 import load_clean_index_cached_090
from replay_stream_090 import ReplayPacketCursor090, ReplayTimelineError090


def packet(game, *, event=None):
    raw = bytearray(45 if event else 1448)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = 3 if event else 6
    raw[7:15] = b"RACEUID1"
    struct.pack_into("<fII", raw, 15, game, 4, 4)
    raw[27] = 4
    if event is not None:
        raw[29:33] = b"FLBK"
        struct.pack_into("<If", raw, 33, 0, event)
    return bytes(raw)


class PersistentIndexCacheTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.path = Path(self.home.name) / "recordings" / "bahrain.sqlite"
        self.path.parent.mkdir()
        self.cache_root = Path(self.home.name) / "replay-index-cache"
        self.allowed = True
        self.records = [packet(1), packet(2), packet(3),
                        packet(3, event=2.5), packet(4.1),
                        packet(2.5), packet(3), packet(4)]
        self.write_database()

    def write_database(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
            db.execute("CREATE TABLE packets(t REAL,b BLOB)")
            for i, raw in enumerate(self.records):
                db.execute("INSERT INTO packets VALUES (?,?)",
                           (i / 10, zlib.compress(raw)))
            db.commit()

    def open_index(self, *, profile_id="pilot"):
        authorization = lambda p, path: (
            self.allowed and p == profile_id and path == self.path)
        with ReplayPacketCursor090(
                self.path, profile_id=profile_id,
                authorize=authorization) as cursor:
            return load_clean_index_cached_090(
                self.path, profile_id=profile_id, authorize=authorization,
                cursor=cursor, cache_root=self.cache_root)

    def test_miss_then_hit_without_rebuilding_and_preserves_flashback(self):
        before = hashlib.sha256(self.path.read_bytes()).digest()
        first, status = self.open_index()
        self.assertEqual(status, "MISS")
        self.assertEqual(first.flashback_count, 1)
        self.assertEqual(len(first.references), 5)
        self.assertEqual([r.sequence for r in first.references], [1, 2, 6, 7, 8])
        with patch("replay_index_cache_090.build_clean_index_090",
                   side_effect=AssertionError("Rescan forbidden on HIT")):
            again, status = self.open_index()
        self.assertEqual(status, "HIT")
        self.assertEqual(list(first.references), list(again.references))
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), before)

    def test_prior_algorithm_cache_is_not_reused(self):
        with patch("replay_index_cache_090.ALGORITHM","flashback-clean-g3-c3-v1"):
            _, status = self.open_index()
        self.assertEqual(status,"MISS")
        _, status = self.open_index()
        self.assertIn(status,("MISS","INVALID"))
        _, status = self.open_index()
        self.assertEqual(status,"HIT")

    def test_cache_bitflip_forces_safe_rebuild(self):
        self.open_index()
        file = next(self.cache_root.glob("*.areidx"))
        data = bytearray(file.read_bytes())
        data[-40] ^= 0x7f
        file.write_bytes(data)
        index, status = self.open_index()
        self.assertEqual(status, "INVALID")
        self.assertEqual(index.flashback_count, 1)
        _, status = self.open_index()
        self.assertEqual(status, "HIT")

    def test_source_update_invalidates_even_with_identical_mtime(self):
        self.open_index()
        before = self.path.stat()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE packets SET b=? WHERE rowid=8",
                       (zlib.compress(packet(5)),))
            db.commit()
        os.utime(self.path, ns=(before.st_atime_ns, before.st_mtime_ns))
        _, status = self.open_index()
        self.assertEqual(status, "INVALID")

    def test_profile_isolation_and_access_revocation(self):
        self.open_index()
        _, status = self.open_index(profile_id="other-pilot")
        self.assertEqual(status, "MISS")
        self.allowed = False
        with self.assertRaises(ReplayTimelineError090):
            self.open_index()
        with self.assertRaises(ReplayTimelineError090):
            self.open_index(profile_id="other-pilot")

    def test_sqlite_wal_sidecar_disables_cache_hit(self):
        self.open_index()
        wal = self.path.with_name(self.path.name + "-wal")
        wal.write_bytes(b"not-a-live-writer")
        try:
            _, status = self.open_index()
            self.assertEqual(status, "INVALID")
        finally:
            wal.unlink(missing_ok=True)
            # SQLite may create a shared-memory sidecar while inspecting a
            # WAL-marked archive; discard it before later test cleanups.
            self.path.with_name(self.path.name + "-shm").unlink(missing_ok=True)
        # Do not assume the source fingerprint survived an artificial WAL.
        # The invariant tested here is that a sidecar never yields HIT.

    def test_cache_symlink_is_not_followed(self):
        self.open_index()
        existing = next(self.cache_root.glob("*.areidx"))
        target = self.cache_root / "other.bin"
        target.write_bytes(b"untouched")
        try:
            existing.unlink()
            existing.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation unavailable")
        _, status = self.open_index()
        self.assertEqual(status, "INVALID")
        self.assertEqual(target.read_bytes(), b"untouched")

    def test_corrupt_semantic_index_is_not_trusted(self):
        self.open_index()
        existing = next(self.cache_root.glob("*.areidx"))
        raw = bytearray(existing.read_bytes())
        # Payload begins after metadata; alter sequence, recompute digest.
        size = struct.unpack_from("<I", raw, 8)[0]
        offset = 12 + size
        struct.pack_into("I", raw, offset, 0)
        raw[-32:] = hashlib.sha256(raw[12:-32]).digest()
        existing.write_bytes(raw)
        _, status = self.open_index()
        self.assertEqual(status, "INVALID")

    def test_incomplete_flashback_is_never_cached(self):
        self.path.unlink()
        self.records = [packet(1), packet(1, event=.5), packet(3)]
        self.write_database()
        first, status = self.open_index()
        self.assertEqual(status, "MISS")
        self.assertTrue(first.unresolved_flashback)
        self.assertEqual(list(self.cache_root.glob("*.areidx")), [])
        _, status = self.open_index()
        self.assertEqual(status, "MISS")

    def test_cache_write_failure_keeps_replay_available(self):
        with patch("replay_index_cache_090.os.replace", side_effect=OSError):
            result, status = self.open_index()
        self.assertEqual(status, "MISS")
        self.assertEqual(result.flashback_count, 1)
        self.assertEqual(list(self.cache_root.glob("*.tmp")), [])
        self.assertEqual(list(self.cache_root.glob("*.areidx")), [])


if __name__ == "__main__":
    unittest.main()
