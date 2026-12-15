"""P0 event accuracy contract: official EA 2026 payload semantics.

A race message carries car identities and provenance; a speed-trap
message is never reinterpreted as a pit stop or an important incident.
"""
import struct
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from replay_event_details_090 import decode_event_details_090
from replay_events_090 import IMPORTANT_CODES_090, EVENT_LABELS_090


def event(code, *, details=b"", game=10.):
    raw = bytearray(45)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = 3
    raw[7:15] = b"RACEUID1"
    struct.pack_into("<fII", raw, 15, game, 9, 9)
    raw[27] = 1
    raw[29:33] = code.encode("ascii")
    raw[33:33+len(details)] = details
    return bytes(raw)


class EvidenceBoundEvents(unittest.TestCase):
    def test_overtake_exact_roles_and_missing_names(self):
        names = {1:"Hamilton", 3:"Russell"}
        decoded = decode_event_details_090(
            event("OVTK", details=bytes((1, 3))), names)
        self.assertIn("Hamilton → Russell", decoded[0])
        self.assertEqual(decoded[1], (1, 3))
        self.assertEqual(decoded[2], ("overtaker", 1, "overtaken", 3))
        absent = decode_event_details_090(
            event("OVTK", details=bytes((1, 3))))
        self.assertIn("машина (индекс UDP 1)", absent[0])
        self.assertIn("машина (индекс UDP 3)", absent[0])
        self.assertNotIn("Hamilton", absent[0])
        self.assertIsNone(decode_event_details_090(
            event("OVTK", details=bytes((1, 1)))))
        self.assertIsNone(decode_event_details_090(
            event("OVTK", details=bytes((255, 1)))))

    def test_collision_only_with_valid_pair_and_severity(self):
        msg = decode_event_details_090(
            event("COLL", details=bytes((1, 3, 2))), {1:"Hamilton",3:"Russell"})
        self.assertIn("Hamilton и Russell", msg[0])
        self.assertIn("сильное", msg[0])
        self.assertEqual(msg[2], ("car1", 1, "car2", 3, "severity", 2))
        for bad in ((1,1,1), (255,2,1), (1,2,5)):
            self.assertIsNone(decode_event_details_090(
                event("COLL", details=bytes(bad))))

    def test_penalty_verified_subject_and_other(self):
        msg = decode_event_details_090(
            event("PENA", details=bytes((2, 4, 1, 3, 5, 11, 0))),
            {1:"Hamilton",3:"Russell"})
        self.assertIn("Hamilton", msg[0])
        self.assertIn("Russell", msg[0])
        self.assertIn("круг 11", msg[0])
        self.assertIn("type", msg[2])
        self.assertIsNone(decode_event_details_090(
            event("PENA", details=bytes((2, 4, 255, 3, 5, 11, 0)))))

    def test_penalty_enum_differentiates_warning_and_deleted_lap(self):
        names = {1:"Hamilton"}
        warning = decode_event_details_090(
            event("PENA", details=bytes((5, 17, 1, 255, 0, 3, 0))), names)
        self.assertIn("Предупреждение", warning[0])
        self.assertIn("превышение скорости на пит-лейне", warning[0])
        invalidated = decode_event_details_090(
            event("PENA", details=bytes((10, 25, 1, 255, 0, 3, 0))), names)
        self.assertIn("Аннулирование круга", invalidated[0])
        self.assertIn("аннулирован текущий круг", invalidated[0])
        self.assertIn("Hamilton", invalidated[0])

    def test_speedtrap_never_pit_stop(self):
        msg = decode_event_details_090(
            event("SPTP", details=struct.pack("<Bf", 1, 303.4)),
            {1:"Hamilton"})
        self.assertIn("Замер скорости", msg[0])
        self.assertIn("Hamilton", msg[0])
        self.assertIn("303.4 км/ч", msg[0])
        self.assertNotIn("пит", msg[0].lower())
        self.assertIn("Замер", EVENT_LABELS_090["SPTP"])
        self.assertNotIn("SPTP", IMPORTANT_CODES_090)
        self.assertIsNone(decode_event_details_090(
            event("SPTP", details=struct.pack("<Bf", 1, float("nan")))))

    def test_safety_car_retirement_winner_and_unknown_payload(self):
        self.assertIn("Virtual Safety Car", decode_event_details_090(
            event("SCAR", details=bytes((2, 0))))[0])
        self.assertIn("машина (индекс UDP 1)", decode_event_details_090(
            event("RTMT", details=bytes((1, 8))))[0])
        self.assertIn("Победитель", decode_event_details_090(
            event("RCWN", details=bytes((1,))))[0])
        self.assertIsNone(decode_event_details_090(
            event("SCAR", details=bytes((9, 8)))))
        self.assertIsNone(decode_event_details_090(
            event("OVTK", details=bytes((250, 1)))))
        self.assertIsNone(decode_event_details_090(event("UNKNOWN")))
        self.assertIsNone(decode_event_details_090(b"invalid"))


if __name__ == "__main__":
    unittest.main()
