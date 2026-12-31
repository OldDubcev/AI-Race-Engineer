"""G3-C3 synthetic Flashback clean chronology contract and access guard."""
from contextlib import closing
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from replay_flashback_090 import FlashbackCleaner090, build_clean_index_090
from replay_stream_090 import ReplayRawFrame090, ReplayTimelineError090


def packet(game_time, *, flashback_target=None, uid=b"RACEUID1"):
    raw = bytearray(45 if flashback_target is not None else 1448)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = 3 if flashback_target is not None else 6
    raw[7:15] = uid
    struct.pack_into("<fII", raw, 15, float(game_time), 20, 20)
    raw[27] = 1
    if flashback_target is not None:
        raw[29:33] = b"FLBK"
        struct.pack_into("<If", raw, 33, 18, float(flashback_target))
    return bytes(raw)


def frame(n, t, game, target=None):
    return ReplayRawFrame090(n, t, packet(game, flashback_target=target))


class FlashbackCleanerTests(unittest.TestCase):
    def test_removes_abandoned_branch_and_keeps_replayed_branch(self):
        # Branch A: game t=1..4. FLBK to t=2.5. Branch B resumes at 2.5.
        rows = [frame(1, .1, 1), frame(2, .2, 2),
                frame(3, .3, 3), frame(4, .4, 4),
                frame(5, .5, 4, target=2.5),
                frame(6, .6, 4.1),  # old-clock transition packet: discard
                frame(7, .7, 2.5), frame(8, .8, 3.2),
                frame(9, .9, 4.1)]
        clean = FlashbackCleaner090()
        for row in rows:
            clean.ingest(row)
        result = clean.finish()
        self.assertEqual([x.sequence for x in result.references],
                         [1, 2, 7, 8, 9])
        self.assertEqual(result.flashback_count, 1)
        self.assertEqual(result.discarded_references, 3)
        self.assertFalse(result.unresolved_flashback)
        self.assertAlmostEqual(result.last_game_seconds, 4.1, places=5)

    def test_repeated_flashbacks_cut_previous_replacement(self):
        rows = [frame(1, .1, 1), frame(2, .2, 2), frame(3, .3, 3),
                frame(4, .4, 3, target=2),
                frame(5, .5, 2), frame(6, .6, 3),
                frame(7, .7, 3, target=1.5),
                frame(8, .8, 1.5), frame(9, .9, 2)]
        clean = FlashbackCleaner090()
        for row in rows:
            clean.ingest(row)
        self.assertEqual([x.sequence for x in clean.finish().references],
                         [1, 8, 9])

    def test_short_rewind_button_event_does_not_confirm_return(self):
        clean = FlashbackCleaner090()
        clean.ingest(frame(1, .1, 10.0))
        clean.ingest(frame(2, .2, 10.8))
        clean.ingest(frame(3, .3, 10.8, target=10.1))
        # During the paused flashback, button events retain the previous
        # clock, which is within target+1. Do not retain these or end pending.
        for n in (4, 5):
            raw = bytearray(packet(10.8, flashback_target=10.1))
            raw[29:33] = b"BUTN"
            clean.ingest(ReplayRawFrame090(n, n / 10, bytes(raw)))
        self.assertTrue(clean.finish().unresolved_flashback)
        clean.ingest(frame(6, .6, 10.12))
        clean.ingest(frame(7, .7, 10.2))
        result = clean.finish()
        self.assertEqual([r.sequence for r in result.references], [1, 6, 7])
        self.assertEqual(result.discarded_references, 3)
        self.assertFalse(result.unresolved_flashback)

    def test_missing_return_path_disclosed_as_unresolved(self):
        clean = FlashbackCleaner090()
        for row in (frame(1, 0, 1), frame(2, .1, 2),
                    frame(3, .2, 2, target=1.5),
                    frame(4, .3, 3), frame(5, .4, 4)):
            clean.ingest(row)
        result = clean.finish()
        self.assertTrue(result.unresolved_flashback)
        self.assertEqual([x.sequence for x in result.references], [1])

    def test_live_event_without_game_clock_is_not_a_rewind(self):
        # A real Bahrain SCAR/PMDI header has sessionTime=0 while
        # car UDP packets still report game time ~161 seconds.
        cleaner = FlashbackCleaner090()
        cleaner.ingest(frame(1, .1, 160.0))
        for rowid, code in ((2, b"SCAR"), (3, b"PMDI")):
            pkt = bytearray(packet(0, flashback_target=1))
            pkt[29:33] = code
            cleaner.ingest(ReplayRawFrame090(rowid, .2, bytes(pkt)))
        cleaner.ingest(frame(4, .3, 161.0))
        clean = cleaner.finish()
        self.assertEqual([x.sequence for x in clean.references], [1, 4])
        self.assertEqual(clean.untimed_events, 2)
        self.assertAlmostEqual(clean.references[-1].game_seconds, 161.0)

    def test_compact_clean_reference_view_and_long_race_limit(self):
        cleaner = FlashbackCleaner090(max_refs=1_500_000)
        for i in range(12000):
            cleaner.ingest(frame(i + 1, i / 100, i / 100))
        index = cleaner.finish()
        self.assertEqual(len(index.references), 12000)
        self.assertEqual(index.references[42].sequence, 43)
        self.assertEqual(index.references.game_times[42], index.references[42].game_seconds)
        self.assertEqual([r.sequence for r in index.references[40:43]],
                         [41, 42, 43])

    def test_unannounced_rewind_fails_closed(self):
        clean = FlashbackCleaner090()
        clean.ingest(frame(1, 0, 4))
        with self.assertRaises(ReplayTimelineError090):
            clean.ingest(frame(2, .2, 3))

    def test_sustained_game_clock_restart_is_a_new_verified_epoch(self):
        clean = FlashbackCleaner090()
        clean.ingest(frame(1, .1, 150))
        clean.ingest(frame(2, .2, 161))
        for i in range(128):
            clean.ingest(frame(i + 3, 1 + i * .01, i / 128))
        clean.ingest(frame(131, 3.0, 2.0))
        result = clean.finish()
        self.assertEqual(result.game_clock_restarts, 1)
        self.assertEqual(result.discarded_previous_epoch, 2)
        self.assertEqual(result.references[0].sequence, 3)
        self.assertEqual(result.references[-1].sequence, 131)
        self.assertFalse(result.unresolved_restart)

    def test_single_zero_game_clock_must_not_erase_a_race(self):
        clean = FlashbackCleaner090()
        clean.ingest(frame(1, .1, 161))
        clean.ingest(frame(2, .2, 0))
        self.assertTrue(clean.finish().unresolved_restart)
        with self.assertRaises(ReplayTimelineError090):
            clean.ingest(frame(3, .3, 161.1))

    def test_bad_flashback_target_fails(self):
        clean = FlashbackCleaner090()
        with self.assertRaises(ReplayTimelineError090):
            clean.ingest(frame(1, 0, 3, float("nan")))

    def test_index_size_limit_fails_not_silently_truncates(self):
        clean = FlashbackCleaner090(max_refs=2)
        clean.ingest(frame(1, 0, 1))
        clean.ingest(frame(2, .1, 2))
        with self.assertRaises(ReplayTimelineError090):
            clean.ingest(frame(3, .2, 3))

    def test_sqlite_readonly_authorization_and_rewind(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "race.sqlite"
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
                db.execute("CREATE TABLE packets(t REAL,b BLOB)")
                for row in (frame(1, .1, 1), frame(2, .2, 2),
                            frame(3, .3, 3),
                            frame(4, .4, 3, target=2),
                            frame(5, .5, 2), frame(6, .6, 3)):
                    db.execute("INSERT INTO packets VALUES (?,?)",
                               (row.capture_seconds, zlib.compress(row.packet)))
                db.commit()
            original = path.read_bytes()
            valid = lambda pid, p: pid == "pilot" and p == path
            clean = build_clean_index_090(
                path, profile_id="pilot", authorize=valid)
            self.assertEqual([r.sequence for r in clean.references],
                             [1, 5, 6])
            self.assertEqual(path.read_bytes(), original)
            with self.assertRaises(ReplayTimelineError090):
                build_clean_index_090(
                    path, profile_id="foreign", authorize=valid)


if __name__ == "__main__":
    unittest.main()
