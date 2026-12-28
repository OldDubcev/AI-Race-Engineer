"""Private practice replay harness, using only generated wire-format fixtures."""
from contextlib import closing
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
from replay_practice_095 import replay
from test_setup_live_advisor_095 import stream


class PracticeReplayTests(unittest.TestCase):
    def test_closed_sqlite_emits_first_report_without_model_or_audio(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "practice.sqlite"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE packets(t REAL, b BLOB)")
                for packet, t in stream(laps=2, neutral=True):
                    b = bytearray(packet)
                    if b[6] == 6:
                        struct.pack_into("<Hfff", b, 29, 180, .7, .02, 0.)
                    if b[6] == 7:
                        struct.pack_into("<f", b, 66, 2400000.)
                    db.execute("INSERT INTO packets VALUES (?, ?)", (t, zlib.compress(b)))
            original = path.read_bytes()
            for mode in ("off", "timeout", "ready"):
                result = replay(path, ai_mode=mode)
                self.assertEqual(result["generated_radio_counts"]["SETUP_CHECK"], 1)
                self.assertEqual(result["analytical_voice_submissions"], 1)
                self.assertEqual(result["simulated_playback_confirmed"],1)
                self.assertFalse(result["physical_audio_tested"])
                self.assertTrue(any("Лучший" in m["text"] for m in result["messages"]))
                self.assertEqual(path.read_bytes(), original)
