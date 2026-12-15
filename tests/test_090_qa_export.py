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
            "participants_active_counts":(20,20,20),
            "player_index_within_active_samples":0,
            "player_slot_name_present_samples":1,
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
        self.assertEqual(data["participants_active_counts"], [20,20,20])
        self.assertEqual(data["player_index_within_active_samples"], 0)
        self.assertEqual(data["player_slot_name_present_samples"], 1)
        self.assertEqual(data["event_counts"]["OVTK"], 50)
        self.assertEqual(len(data["event_examples"]), 30)
        self.assertEqual(data["event_examples"][0]["car_indices"], [5,3])
        self.assertEqual(data["schema"], "ARE-G3.3C-redacted-qa-v1")

    def test_focus_window_310_to_315_reports_source_counts_without_names(self):
        rows = [
            ReplayEventMarker090(1, 0, 309.9, "SPTP", "PRIVATE NAME", (), (17,)),
            ReplayEventMarker090(2, 0, 310.1, "SPTP", "PRIVATE NAME", (), (17,)),
            ReplayEventMarker090(3, 0, 310.5, "SPTP", "PRIVATE NAME", (), (4,)),
            ReplayEventMarker090(4, 0, 315.0, "OVTK", "PRIVATE NAME", (), (2,1)),
            ReplayEventMarker090(5, 0, 315.1, "SPTP", "PRIVATE NAME", (), (10,))]
        data = build_qa_diagnostics_090(
            {}, CleanEventMarkers090(rows, first_game_seconds=0))
        self.assertEqual(data["focus_window_s"], [310., 315.])
        self.assertEqual(data["focus_counts"], {"OVTK":1,"SPTP":2})
        self.assertEqual(data["focus_car_indices"]["SPTP"], [4,17])
        self.assertEqual(len(data["focus_examples"]), 3)
        self.assertNotIn("PRIVATE", json.dumps(data))

    def test_sptp_kept_in_redacted_qa_even_when_journal_hides_it(self):
        rows = [ReplayEventMarker090(
            i, i*.1, 310.0+i*.1, "SPTP", "speed trap", (), (i%24,))
            for i in range(8)]
        catalog = CleanEventMarkers090(rows, first_game_seconds=0)
        data = build_qa_diagnostics_090({}, catalog)
        self.assertEqual(data["event_counts"]["SPTP"], 8)
        self.assertEqual(data["focus_counts"]["SPTP"], 8)
        self.assertEqual(len(data["focus_car_indices"]["SPTP"]), 8)
        self.assertEqual(catalog.at(315.)["total"], 0)
        self.assertEqual(catalog.page()["total"], 0)

    def test_empty_missing_context_safe(self):
        data = build_qa_diagnostics_090(None, None)
        self.assertEqual(data["participants_with_verified_names"], 0)
        self.assertEqual(data["event_counts"], {})
        self.assertEqual(data["event_examples"], [])


if __name__ == "__main__":
    unittest.main()
