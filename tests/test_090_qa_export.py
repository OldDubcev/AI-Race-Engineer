"""Redacted QA export: no private names, UID, or disk access."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from replay_qa_diagnostics_090 import build_qa_diagnostics_090
from replay_events_090 import CleanEventMarkers090, ReplayEventMarker090


class QAExportTests(unittest.TestCase):
    def test_export_contains_evidence_without_driver_names_or_uid(self):
        context = {
            "session_type":"Гонка", "circuit":"Бахрейн",
            "driver":"PRIVATE PILOT", "team":"McLaren '26",
            "session_uid":"PRIVATESESSIONUID",
            "player_car_index":5,
            "participant_names":{5:"PRIVATE PILOT",3:"SECOND PRIVATE"},
            "participants_status":"Подтверждено",
            "participants_samples":3,
            "sources":{"session":(1,2), "participants":(9,)},
        }
        markers = [ReplayEventMarker090(
            i, i*.5, i*.5, "OVTK", "PRIVATE PILOT обогнал SECOND PRIVATE",
            ("overtaker", 5, "overtaken", 3), (5,3))
            for i in range(50)]
        catalogue = CleanEventMarkers090(markers, first_game_seconds=0)
        data = build_qa_diagnostics_090(context, catalogue)
        text = json.dumps(data, ensure_ascii=False)
        self.assertNotIn("PRIVATE", text)
        self.assertNotIn("McLaren", text)
        self.assertEqual(data["participants_with_verified_names"], 2)
        self.assertEqual(data["participants_sample_packets"], 3)
        self.assertEqual(data["event_counts"]["OVTK"], 50)
        self.assertEqual(len(data["event_examples"]), 30)
        self.assertEqual(data["event_examples"][0]["car_indices"], [5,3])
        self.assertEqual(data["schema"], "ARE-G3.3C-redacted-qa-v1")

    def test_empty_missing_context_safe(self):
        data = build_qa_diagnostics_090(None, None)
        self.assertEqual(data["participants_with_verified_names"], 0)
        self.assertEqual(data["event_counts"], {})
        self.assertEqual(data["event_examples"], [])


if __name__ == "__main__":
    unittest.main()
