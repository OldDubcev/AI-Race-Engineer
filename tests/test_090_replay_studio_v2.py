"""G3.3B product contract: honest grouped journal and tri-state aero."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from replay_events_090 import ReplayEventMarker090
from ui.replay_aero_presentation_090 import present_aero_090
from ui.replay_journal_090 import event_digest_090, search_event_messages_090


def marker(seq, seconds, code, label):
    return ReplayEventMarker090(seq, seq*.1, seconds, code, label)


class ReplayStudioProductContractTests(unittest.TestCase):
    def test_confirmed_aero_on_straight_with_availability_separate(self):
        value = present_aero_090({"mode": "straight", "available": True})
        self.assertEqual(value.state, "ON")
        self.assertEqual(value.caption, "STRAIGHT MODE")
        self.assertIn("Телеметрия: подтверждена", value.availability)

    def test_confirmed_off_corner_not_missing_packets(self):
        value = present_aero_090({"mode": "corner", "available": False})
        self.assertEqual(value.state, "OFF")
        self.assertEqual(value.caption, "CORNER MODE")
        self.assertIn("активация: недоступна", value.availability)

    def test_missing_aero_never_false_off_and_does_not_infer_availability(self):
        for sample in (None, {}, {"available": False},
                       {"mode": "unknown"}, {"mode": "cornered"}):
            with self.subTest(sample=sample):
                value = present_aero_090(sample)
                self.assertEqual(value.state, "—")
                self.assertEqual(value.caption, "Нет достоверных данных")
                self.assertNotEqual(value.availability, "OFF")
        self.assertIn("не определена", present_aero_090(None).availability)

    def test_aero_true_availability_with_unknown_mode_is_still_unknown_mode(self):
        value = present_aero_090({"available": True, "mode": None})
        self.assertEqual(value.state, "—")
        self.assertIn("подтверждена", value.availability)

    def test_1668_messages_collapse_to_one_category_not_1668_manoeuvres(self):
        rows = [marker(i, float(i)/10, "OVTK", "Сообщение об обгоне")
                for i in range(1668)]
        digest = event_digest_090(rows)
        self.assertEqual(len(digest), 1)
        self.assertEqual((digest[0].code, digest[0].count), ("OVTK", 1668))
        first_page, total = search_event_messages_090(rows, codes=("OVTK",))
        self.assertEqual(total, 1668)
        self.assertEqual(len(first_page), 12)
        last_page, total = search_event_messages_090(
            rows, codes=("OVTK",), offset=1660, limit=12)
        self.assertEqual(len(last_page), 8)
        self.assertEqual(last_page[-1].sequence, 1667)

    def test_event_digest_preserves_first_message_and_race_time_order(self):
        rows = (marker(10, 4, "SPTP", "Замер максимальной скорости (Speed Trap)"),
                marker(11, 2, "COLL", "Сообщение о столкновении"),
                marker(12, 6, "SPTP", "Замер максимальной скорости (Speed Trap)"))
        digest = event_digest_090(rows)
        self.assertEqual([x.code for x in digest], ["COLL"])
        self.assertEqual(digest[0].count, 1)
        self.assertEqual(digest[0].first, rows[1])
        all_messages, total = search_event_messages_090(rows)
        self.assertEqual(total, 1)
        self.assertEqual([m.code for m in all_messages], ["COLL"])
        with self.assertRaises(ValueError):
            search_event_messages_090(rows, codes=("SPTP",))

    def test_bounded_search_and_invalid_filter(self):
        rows = tuple(marker(i, i, "PENA", "Сообщение о штрафе")
                     for i in range(50))
        selected, total = search_event_messages_090(
            rows, text="штраф", offset=36, limit=12)
        self.assertEqual(total, 50)
        self.assertEqual(len(selected), 12)
        with self.assertRaises(ValueError):
            search_event_messages_090(rows, codes=("NOT_REAL",))
        with self.assertRaises(ValueError):
            search_event_messages_090(rows, offset=-1)


if __name__ == "__main__":
    unittest.main()
