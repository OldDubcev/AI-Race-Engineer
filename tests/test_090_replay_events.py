"""G3-C6: verified event messages, no abandoned-branch markers."""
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
from replay_flashback_090 import build_clean_index_090
from replay_events_090 import (
    build_clean_event_markers_090, CleanEventMarkers090,
    ReplayEventMarker090,
)
from replay_stream_090 import ReplayPacketCursor090, ReplayTimelineError090


def packet(game_time, code=None, target=None):
    raw = bytearray(45 if code is not None else 1448)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = 3 if code is not None else 6
    raw[7:15] = b"RACEUID1"
    struct.pack_into("<fII", raw, 15, game_time, 20, 20)
    raw[27] = 1
    if code is not None:
        raw[29:33] = code.encode("ascii")
        if code == "FLBK":
            struct.pack_into("<If", raw, 33, 5, target)
        elif code == "COLL":
            raw[33:36] = bytes((1, 2, 1))
        elif code == "OVTK":
            raw[33:35] = bytes((1, 2))
        elif code == "SPTP":
            struct.pack_into("<Bf", raw, 33, 1, 280.0)
        elif code == "SCAR":
            raw[33:35] = bytes((1, 0))
        elif code == "RTMT":
            raw[33:35] = bytes((1, 1))
        elif code == "PENA":
            raw[33:40] = bytes((1, 2, 1, 2, 5, 3, 0))
    return bytes(raw)


def lap_packet(game_time, stops, *, status=1, timer=2500):
    raw = bytearray(1399)
    raw[:29] = packet(game_time)[:29]
    raw[6] = 2
    base = 29 + 57
    raw[base + 32:base + 36] = bytes((2, 4, status, stops))
    raw[base + 45] = 2
    struct.pack_into("<H", raw, base + 49, timer)
    return bytes(raw)


class CleanEventTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.path = Path(self.home.name) / "race.sqlite"
        self.owner = True

    def write(self, records):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("create table snapshots(t REAL,state TEXT)")
            db.execute("create table packets(t REAL,b BLOB)")
            for i, raw in enumerate(records):
                db.execute("insert into packets values (?,?)",
                           (i * .1, zlib.compress(raw)))
            db.commit()

    def authorize(self, profile, path):
        return self.owner and profile == "owned" and path == self.path

    def collect(self, *, race_session_uid=None):
        clean = build_clean_index_090(
            self.path, profile_id="owned", authorize=self.authorize)
        with ReplayPacketCursor090(
                self.path, profile_id="owned", authorize=self.authorize) as cursor:
            return build_clean_event_markers_090(
                clean, cursor, race_session_uid=race_session_uid)

    def test_pit_stops_require_count_increment_in_pit_with_timer(self):
        self.write([
            lap_packet(1, 0), lap_packet(2, 0), lap_packet(3, 1),
            packet(3, "COLL"), lap_packet(4, 1), lap_packet(5, 2, status=0),
            lap_packet(6, 2), lap_packet(7, 4), lap_packet(8, 5, timer=0),
            packet(9, "SPTP"), lap_packet(10, 6),
        ])
        self.assertEqual(self.collect().page()["total"], 1)
        catalog = self.collect(race_session_uid=b"RACEUID1")
        self.assertEqual([m.code for m in catalog.journal_markers],
                         ["PIT_STOP", "COLL", "PIT_STOP"])
        stops = catalog.page(code="PIT_STOP")["items"]
        self.assertEqual([m.sequence for m in stops], [3, 11])
        self.assertEqual(stops[0].vehicle_indices, (1,))
        self.assertEqual(stops[0].details, ("car", 1, "lap", 4, "stop_count", 1))

    def test_pit_stop_is_not_inferred_across_flashback_or_from_erased_branch(self):
        self.write([
            lap_packet(1, 0), lap_packet(2, 0), lap_packet(3, 1),
            packet(4, "FLBK", target=2.5), lap_packet(2.5, 1), lap_packet(3, 1),
            lap_packet(4, 2),
        ])
        stops = self.collect(race_session_uid=b"RACEUID1").page(code="PIT_STOP")["items"]
        self.assertEqual([m.sequence for m in stops], [7])

    def test_pit_stop_uses_original_row_between_checkpoints(self):
        self.write([lap_packet(i, int(i >= 95)) for i in range(1, 150)])
        stops = self.collect(race_session_uid=b"RACEUID1").page(code="PIT_STOP")["items"]
        self.assertEqual([(m.sequence, m.game_seconds) for m in stops], [(95, 95.)])

    def test_only_retained_messages_and_windowed_lookup(self):
        self.write([
            packet(1), packet(2, "COLL"), packet(3, "OVTK"),
            packet(4, "FLBK", target=2.5),
            packet(4.5),  # transition tail, discarded
            packet(2.5), packet(3, "SPTP"),
            packet(4, "SCAR"), packet(5, "CHQF"),
        ])
        markers = self.collect()
        self.assertEqual([x.code for x in markers.markers],
                         ["COLL", "SPTP", "SCAR", "CHQF"])
        self.assertEqual([x.sequence for x in markers.markers],
                         [2, 7, 8, 9])
        self.assertEqual(
            [x.code for x in markers.recent(3, window_seconds=1, limit=3)],
            ["SCAR"])
        self.assertEqual(markers.recent(7, window_seconds=.1), ())

    def test_zero_time_messages_during_race_are_not_fake_markers(self):
        self.write([
            packet(160), packet(0, "SCAR"), packet(0, "PMDI"),
            packet(161), packet(162, "RTMT"),
        ])
        markers = self.collect()
        self.assertEqual([x.code for x in markers.markers], ["RTMT"])
        self.assertEqual(markers.markers[0].game_seconds, 162)

    def test_authorization_revoked_before_event_read(self):
        self.write([packet(1), packet(2, "PENA")])
        clean = build_clean_index_090(
            self.path, profile_id="owned", authorize=self.authorize)
        with ReplayPacketCursor090(
                self.path, profile_id="owned", authorize=self.authorize) as cursor:
            self.owner = False
            with self.assertRaises(ReplayTimelineError090):
                build_clean_event_markers_090(clean, cursor)

    def test_paged_catalogue_respects_filter_order_and_bounds(self):
        self.write([packet(1), packet(2, "COLL"),
                    packet(3, "OVTK"), packet(4, "OVTK"),
                    packet(5, "PENA"), packet(6, "OVTK")])
        catalog = self.collect()
        self.assertEqual(catalog.page(page_size=2)["total"], 5)
        self.assertEqual(catalog.page(page_size=2)["page_count"], 3)
        self.assertEqual(
            [x.code for x in catalog.page(page=1, page_size=2)["items"]],
            ["OVTK", "PENA"])
        self.assertEqual(
            [x.game_seconds for x in catalog.page(code="OVTK", page_size=2)["items"]],
            [3, 4])
        self.assertEqual(catalog.page(code="OVTK", page=1, page_size=2)["items"][0].game_seconds, 6)
        for args in ({"page": -1}, {"page": 99},
                     {"page_size": 0}, {"page_size": 100},
                     {"code": "FLBK"}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                catalog.page(**args)

    def test_empty_filter_returns_single_empty_page(self):
        self.write([packet(1), packet(2, "OVTK")])
        page = self.collect().page(code="PENA")
        self.assertEqual(page["total"], 0)
        self.assertEqual(page["page_count"], 1)
        self.assertEqual(page["items"], ())

    def test_bahrain_density_bounded_with_1668_messages(self):
        from ui.replay_timeline_090 import EventTimeline090
        from replay_events_090 import ReplayEventMarker090
        markers = tuple(
            ReplayEventMarker090(i + 1, i / 2, i / 2,
                                 "OVTK" if i % 2 else "COLL", "сообщение")
            for i in range(1668))
        model = EventTimeline090(
            markers, origin_seconds=0, duration_seconds=2942, bins=96)
        self.assertEqual(len(model.buckets), 96)
        self.assertEqual(sum(b.count for b in model.buckets), 1668)
        self.assertEqual(model.seconds_at_fraction(.5), 1471)
        for bad in (-1, 2, float("nan")):
            with self.assertRaises(ValueError):
                model.seconds_at_fraction(bad)
        with self.assertRaises(ValueError):
            EventTimeline090(markers, origin_seconds=0,
                             duration_seconds=2942, bins=1000)

    def test_density_rejects_marker_outside_clean_epoch(self):
        from ui.replay_timeline_090 import EventTimeline090
        from replay_events_090 import ReplayEventMarker090
        marker = ReplayEventMarker090(1, 0, 42, "PENA", "сообщение")
        model = EventTimeline090(
            (marker,), origin_seconds=40, duration_seconds=5, bins=8)
        self.assertEqual(sum(b.count for b in model.buckets), 1)
        self.assertEqual(model.buckets[3].count, 1)
        with self.assertRaises(ValueError):
            EventTimeline090((marker,), origin_seconds=43,
                             duration_seconds=5, bins=8)

    def test_exact_duplicate_frame_and_payload_collapses_without_time_heuristic(self):
        # Same verified frame/message received twice is one source event.
        # Similar payload on another game-time frame remains independent.
        self.write([packet(1), packet(2, "OVTK"), packet(2, "OVTK"),
                    packet(3, "OVTK"), packet(4, "COLL")])
        markers = self.collect().markers
        self.assertEqual([x.code for x in markers], ["OVTK", "OVTK", "COLL"])
        self.assertEqual([x.sequence for x in markers], [2, 4, 5])
        self.assertEqual(markers[0].vehicle_indices, (1, 2))
        self.assertEqual(markers[0].details,
                         ("overtaker", 1, "overtaken", 2))

    def test_unused_union_bytes_do_not_create_duplicate_messages(self):
        overtake = packet(2, "OVTK")
        repeated = bytearray(overtake)
        repeated[35:45] = b"stale data"
        other_driver = bytearray(repeated)
        other_driver[34] = 3
        later_frame = bytearray(repeated)
        struct.pack_into("<I", later_frame, 23, 21)
        flag = packet(3, "CHQF")
        repeated_flag = flag[:33] + bytes(range(12))
        self.write([packet(1), overtake, bytes(repeated), bytes(other_driver),
                    bytes(later_frame), flag, repeated_flag])
        markers = self.collect().markers
        self.assertEqual([m.sequence for m in markers], [2, 4, 5, 6])
        self.assertEqual([m.vehicle_indices for m in markers],
                         [(1, 2), (1, 3), (1, 2), ()])

    def test_full_speedtrap_payload_distinguishes_diagnostic_messages(self):
        speed_trap = packet(2, "SPTP")
        another = bytearray(speed_trap)
        another[38] = 1  # isOverallFastestInSession is part of SpeedTrap
        self.write([packet(1), speed_trap, bytes(another)])
        catalog = self.collect()
        self.assertEqual([m.sequence for m in catalog.markers], [2, 3])
        self.assertEqual(catalog.journal_markers, ())

    def test_speedtraps_stay_in_evidence_but_not_in_race_journal(self):
        # 618 verified speed traps are meaningful technical telemetry but
        # NEVER shown in the 40-event feed, full journal, or incident tally.
        from replay_events_090 import CleanEventMarkers090, ReplayEventMarker090
        markers = [
            ReplayEventMarker090(i, i/10, i/10, "SPTP",
                                 f"Замер скорости машина {i % 24}")
            for i in range(618)]
        markers.append(ReplayEventMarker090(
            618, 70, 70, "COLL", "Столкновение: авто 1 и авто 2"))
        catalog = CleanEventMarkers090(markers, first_game_seconds=0)
        self.assertEqual(len(catalog.markers), 619)
        self.assertEqual(len(catalog.journal_markers), 1)
        self.assertEqual([m.code for m in catalog.at(70.)["items"]], ["COLL"])
        self.assertEqual(catalog.at(70.)["total"], 1)
        self.assertEqual(catalog.page()["total"], 1)
        self.assertEqual([m.code for m in catalog.recent(70.)], ["COLL"])
        self.assertEqual(catalog.at(70., important=True)["total"], 1)
        with self.assertRaises(ValueError):
            catalog.page(code="SPTP")

    def test_repeated_code_is_multiple_messages_not_unique_incidents(self):
        self.write([packet(1, "OVTK"), packet(1.1, "OVTK"),
                    packet(1.2, "OVTK")])
        markers = self.collect()
        self.assertEqual(len(markers.markers), 3)
        self.assertEqual(markers.markers[0].label,
                         "Сообщение об обгоне: машина (индекс UDP 1) → машина (индекс UDP 2)")


if __name__ == "__main__":
    unittest.main()
