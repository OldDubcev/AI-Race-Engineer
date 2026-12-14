"""G3.3C: verified per-recording identity and bounded time-linked event feed."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from replay_events_090 import (
    CleanEventMarkers090, ReplayEventMarker090, IMPORTANT_CODES_090)
from replay_flashback_090 import CleanPacketReference090, CleanReferenceCollection090
from replay_session_context_090 import (
    decode_context_090, select_context_refs_090, UNKNOWN)
from replay_stream_090 import ReplayRawFrame090, ReplayTimelineError090


def marker(seq, game, code):
    return ReplayEventMarker090(seq, seq * .1, game, code, code)


def session_packet(game, *, session_type=15, circuit=3, player=4,
                   uid=b"RACEUID1"):
    raw = bytearray(926)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5], raw[6], raw[27] = 1, 1, player
    raw[7:15] = uid
    struct.pack_into("<f", raw, 15, game)
    raw[35] = session_type
    struct.pack_into("<b", raw, 36, circuit)
    return bytes(raw)


def participants_packet(game, *, player=4, driver="TEST PILOT", team=476,
                        uid=b"RACEUID1", active=20):
    raw = bytearray(1470)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5], raw[6], raw[27] = 1, 4, player
    raw[7:15] = uid
    struct.pack_into("<f", raw, 15, game)
    raw[29] = active
    pos = 30 + 60*player
    struct.pack_into("<H", raw, pos+5, team)
    encoded = driver.encode("utf-8")[:31]
    raw[pos+10:pos+10+len(encoded)] = encoded
    return bytes(raw)


def source(seq, game, packet_id, packet):
    # Source reference time is decoded from the packet's float32 field,
    # never a Python float64 approximation.
    game = struct.unpack_from("<f", packet, 15)[0]
    return (CleanPacketReference090(seq, seq*.1, game, packet_id),
            ReplayRawFrame090(seq, seq*.1, packet))


class ReplayG33CProductTests(unittest.TestCase):
    def test_last_40_is_inclusive_and_stable_at_identical_timestamps(self):
        rows = [marker(i, 100+i/10, "OVTK") for i in range(50)]
        rows[10] = marker(10, 101.1, "OVTK")
        # Keep monotonic source game time and prove stable equal-time order.
        rows[11] = marker(11, 101.1, "OVTK")
        catalog = CleanEventMarkers090(rows, first_game_seconds=100)
        self.assertEqual(catalog.at(0)["total"], 1)
        self.assertEqual([x.sequence for x in catalog.at(1.1)["items"]][-2:],
                         [10, 11])
        # Query the *stored* time, not decimal 4.9 which may round just
        # below the binary floating-point representation of 104.9 - 100.
        last_verified_time = rows[-1].game_seconds - 100
        self.assertEqual(catalog.at(last_verified_time)["total"], 50)
        self.assertEqual(len(catalog.at(last_verified_time)["items"]), 40)
        self.assertEqual(catalog.at(last_verified_time)["items"][0].sequence, 10)
        self.assertEqual(catalog.at(last_verified_time)["items"][-1].sequence, 49)
        self.assertEqual(catalog.at(.5)["total"], 6)
        self.assertEqual(len(catalog.at(.5)["items"]), 6)
        self.assertEqual(catalog.at(1.09)["total"], 10)

    def test_importance_filter_applied_before_last_40_limit(self):
        rows = [marker(i, 100+i*.01, "OVTK") for i in range(1100)]
        important = []
        for j in range(42):
            # Sorted by verified game chronology, never by event code.
            important.append(marker(1100+j, 111.0+j*.01, "PENA" if j%2 else "RTMT"))
        catalog = CleanEventMarkers090(rows+important, first_game_seconds=100)
        self.assertTrue({"PENA", "RTMT"}.issubset(IMPORTANT_CODES_090))
        self.assertNotIn("OVTK", IMPORTANT_CODES_090)
        self.assertNotIn("SPTP", IMPORTANT_CODES_090)
        window = catalog.at(12., important=True)
        self.assertEqual(window["total"], 42)
        self.assertEqual([x.sequence for x in window["items"]],
                         list(range(1102, 1142)))
        self.assertEqual(catalog.at(10., important=True)["total"], 0)
        self.assertEqual(len(catalog.at(10., important=True)["items"]), 0)
        self.assertEqual(catalog.at(12.)["total"], 1142)
        self.assertEqual(len(catalog.at(12.)["items"]), 40)

    def test_no_future_or_abandoned_branch_packets(self):
        # The clean marker collection is already restricted to retained
        # Flashback branches: a discarded OVTK must not appear in it.
        retained = [
            marker(2, 101., "COLL"),
            marker(8, 102., "SPTP"),
            marker(9, 103., "RTMT")]
        catalog = CleanEventMarkers090(retained, first_game_seconds=100)
        self.assertEqual([x.code for x in catalog.at(2.)["items"]],
                         ["COLL"])
        self.assertEqual([x.code for x in catalog.markers],
                         ["COLL", "SPTP", "RTMT"])
        self.assertEqual(len(catalog.journal_markers), 2)
        self.assertEqual([x.code for x in catalog.at(1.5)["items"]], ["COLL"])
        self.assertEqual([x.code for x in catalog.at(.5)["items"]], [])
        self.assertEqual([x.code for x in catalog.at(3., important=True)["items"]],
                         ["COLL", "RTMT"])

    def test_validation(self):
        catalog = CleanEventMarkers090((), first_game_seconds=0)
        for kwargs in ({"position": -1},
                       {"position": float("nan")},
                       {"position": 0, "limit": 41},
                       {"position": 0, "limit": 0},
                       {"position": 0, "important": 1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                catalog.at(**kwargs)

    def test_identity_read_from_selected_session_packets_not_filename(self):
        rows, frames = zip(
            source(1, 1., 1, session_packet(1.)),
            source(2, 1.1, 4, participants_packet(1.1)))
        context = decode_context_090(rows, frames)
        self.assertEqual((context["session_type"], context["circuit"]),
                         ("Гонка", "Бахрейн"))
        self.assertEqual(context["driver"], "TEST PILOT")
        self.assertEqual(context["team"], "Mercedes '26")
        self.assertEqual(context["team_id"], 476)
        self.assertEqual(context["participant_names"][4], "TEST PILOT")
        self.assertEqual(context["participants_samples"], 1)
        self.assertEqual(context["participants_status"], "Подтверждено")
        self.assertEqual(context["player_car_index"], 4)
        self.assertEqual(context["sources"]["participants"], (2,))
        self.assertEqual(context["sources"]["session"], (1,))
        self.assertEqual(context["session_uid"], b"RACEUID1".hex())

    def test_player_index_21_against_20_active_slots_is_unknown(self):
        rows, frames = zip(
            source(1, 1., 1, session_packet(1., player=21)),
            source(2, 1.1, 4, participants_packet(
                1.1, player=21, active=20, driver="UNTRUSTED SLOT",
                team=476)))
        context = decode_context_090(rows, frames)
        self.assertEqual(context["player_car_index"], 21)
        self.assertEqual(context["participants_active_counts"], (20,))
        self.assertEqual(context["player_index_within_active_samples"], 0)
        self.assertEqual(context["player_slot_name_present_samples"], 1)
        self.assertEqual(context["driver"], UNKNOWN)
        self.assertEqual(context["team"], UNKNOWN)
        self.assertIn("отсутствует во всех", context["participants_status"])
        self.assertNotIn(21, context["participant_names"])

    def test_player_index_21_is_valid_when_22_active_slots(self):
        rows, frames = zip(
            source(1, 1., 1, session_packet(1., player=21)),
            source(2, 1.1, 4, participants_packet(
                1.1, player=21, active=22, driver="VALID SLOT",
                team=486)))
        context = decode_context_090(rows, frames)
        self.assertEqual(context["player_car_index"], 21)
        self.assertEqual(context["participants_active_counts"], (22,))
        self.assertEqual(context["player_index_within_active_samples"], 1)
        self.assertEqual(context["driver"], "VALID SLOT")
        self.assertEqual(context["team"], "Cadillac '26")
        self.assertEqual(context["participants_status"], "Подтверждено")

    def test_bahrain_22_22_20_retains_verified_identity_from_active_snapshots(self):
        rows, frames = zip(
            source(1, 1., 1, session_packet(1., player=21)),
            source(2, 1.1, 4, participants_packet(
                1.1, player=21, active=22, driver="BAHRAIN PILOT", team=484)),
            source(3, 5., 4, participants_packet(
                5., player=21, active=22, driver="BAHRAIN PILOT", team=484)),
            source(4, 200., 4, participants_packet(
                200., player=21, active=20,
                driver="STALE SLOT VALUE MUST BE IGNORED", team=476)))
        context = decode_context_090(rows, frames)
        self.assertEqual(context["participants_active_counts"], (22, 22, 20))
        self.assertEqual(context["player_index_within_active_samples"], 2)
        self.assertEqual(context["player_slot_name_present_samples"], 3)
        self.assertEqual(context["player_car_index"], 21)
        self.assertEqual(context["driver"], "BAHRAIN PILOT")
        self.assertEqual(context["team"], "McLaren '26")
        self.assertEqual(context["participant_names"][21], "BAHRAIN PILOT")
        self.assertEqual(context["participants_status"], "Подтверждено")

    def test_conflicting_active_snapshots_still_fail_closed(self):
        rows, frames = zip(
            source(1, 1., 1, session_packet(1., player=21)),
            source(2, 1.1, 4, participants_packet(
                1.1, player=21, active=22, driver="DRIVER ONE", team=484)),
            source(3, 4., 4, participants_packet(
                4., player=21, active=22, driver="DRIVER TWO", team=484)),
            source(4, 200., 4, participants_packet(
                200., player=21, active=20, driver="STALE", team=477)))
        context = decode_context_090(rows, frames)
        self.assertEqual(context["driver"], UNKNOWN)
        self.assertNotIn(21, context["participant_names"])
        self.assertIn("противоречиво", context["participants_status"])
        self.assertEqual(context["team"], "McLaren '26")

    def test_context_missing_unknown_and_conflicts_do_not_infer(self):
        missing = decode_context_090((), ())
        self.assertEqual(missing["driver"], UNKNOWN)
        self.assertEqual(missing["participant_names"], {})
        self.assertIn("отсутствуют", missing["participants_status"])
        rows, frames = zip(
            source(1, 1., 1, session_packet(1., session_type=255, circuit=-1)),
            source(2, 2., 4, participants_packet(2., team=65000)))
        data = decode_context_090(rows, frames)
        self.assertEqual(data["session_type"], UNKNOWN)
        self.assertEqual(data["circuit"], UNKNOWN)
        self.assertEqual(data["team"], UNKNOWN)
        self.assertEqual(data["driver"], "TEST PILOT")
        rows, frames = zip(
            source(1, 1., 4, participants_packet(1., team=476)),
            source(2, 2., 4, participants_packet(2., team=477)))
        self.assertEqual(decode_context_090(rows, frames)["team"], UNKNOWN)
        rows, frames = zip(
            source(1, 1., 4, participants_packet(1., player=4)),
            source(2, 2., 4, participants_packet(2., player=5)))
        self.assertEqual(decode_context_090(rows, frames)["driver"], UNKNOWN)
        self.assertEqual(decode_context_090(rows, frames)["team"], UNKNOWN)

    def test_changed_source_and_mixed_uid_fail_closed(self):
        rows, frames = zip(source(1, 1., 1, session_packet(1.)))
        bad = ReplayRawFrame090(22, frames[0].capture_seconds, frames[0].packet)
        with self.assertRaises(ReplayTimelineError090):
            decode_context_090(rows, (bad,))
        rows, frames = zip(
            source(1, 1., 1, session_packet(1.)),
            source(2, 2., 4, participants_packet(2., uid=b"RACEUID2")))
        data = decode_context_090(rows, frames)
        self.assertEqual(data["driver"], UNKNOWN)
        self.assertEqual(data["session_type"], UNKNOWN)
        self.assertIsNone(data["session_uid"])

    def test_source_reference_density_stays_bounded(self):
        sequences = list(range(1, 20002))
        times = [float(i)/10 for i in sequences]
        ids = [6] * len(sequences)
        for pos in (0, 15, 400, 900, 6000, 12000, 19000, 20000):
            ids[pos] = 1 if pos%2 else 4
        refs = CleanReferenceCollection090(sequences, times, times, ids)
        selection = select_context_refs_090(refs)
        self.assertLessEqual(len(selection), 6)
        self.assertTrue(all(x.packet_id in (1, 4) for x in selection))


if __name__ == "__main__":
    unittest.main()
