"""G3-C9 real Tk event-navigation smoke; no PS5, no real private race.

Runs on actual Windows test desktop before packaging G2 QA. All SQLite
data is synthetic and destroyed at test end. Replay is explicitly owned
and read only. The test does not claim full Bahrain EXE acceptance.
"""
from contextlib import closing
from pathlib import Path
import gc
import sqlite3
import struct
import sys
import tempfile
import time
import tkinter as tk
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from ui.replay_player_090 import ReplayPlayerPanel090
from engineer_radio_archive import RecordedRadio, write_journal


def data_packet(game, gear=3):
    raw = bytearray(1448)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = 6
    raw[7:15] = b"RACEUID1"
    struct.pack_into("<fII", raw, 15, game, 4, 4)
    raw[27] = 4
    raw[29 + 4 * 59 + 15] = gear
    return bytes(raw)


def event_packet(game, code, target=None):
    raw = bytearray(45)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = 3
    raw[7:15] = b"RACEUID1"
    struct.pack_into("<fII", raw, 15, game, 4, 4)
    raw[27] = 4
    raw[29:33] = code.encode("ascii")
    if target is not None:
        struct.pack_into("<If", raw, 33, 2, target)
    elif code == "COLL":
        raw[33:36] = bytes((4, 3, 1))
    elif code == "SPTP":
        struct.pack_into("<Bf", raw, 33, 4, 286.5)
    elif code == "OVTK":
        raw[33:35] = bytes((4, 3))
    return bytes(raw)


class CleanReplayTkSmoke(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("Real Tk desktop required")
        self.root.withdraw()
        self.root.geometry("1280x900")
        self.addCleanup(self.root.destroy)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "owned.sqlite"
        records = (
            data_packet(1, 3),
            data_packet(2, 7),  # the old branch is discarded
            event_packet(2.2, "OVTK"),  # abandoned event
            event_packet(2.2, "FLBK", target=1.5),
            data_packet(1.5, 2),  # actual surviving branch
            event_packet(2, "COLL"),
            data_packet(2.5, 4),
            event_packet(3, "SPTP"),
            data_packet(4, 5),
        )
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
            db.execute("CREATE TABLE packets(t REAL,b BLOB)")
            for i, packet in enumerate(records):
                db.execute("INSERT INTO packets VALUES (?,?)",
                           (float(i) * .1, zlib.compress(packet)))
            write_journal(db, (
                RecordedRadio(1, .1, 2, "ATTACK", "Готовься к атаке.", 2, (), ()),
                RecordedRadio(2, .5, 1, "DEFEND", "Готовься защищаться.", 2, (), ()),
            ))
            db.commit()
        self.panel = ReplayPlayerPanel090(
            self.root, path=self.path, profile_id="owned",
            authorize=lambda profile, path: (
                profile == "owned" and path == self.path),
            on_back=lambda: None, clean=True)
        self.panel.pack(fill="both", expand=True)
        self.addCleanup(self.panel.close)

    def spin_until(self, predicate, seconds=5):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.root.update()
            if predicate():
                return
            time.sleep(.015)
        self.fail("Real Tk clean Replay did not satisfy condition")

    def test_saved_radio_window_is_read_only_and_pauses_playback(self):
        self.spin_until(lambda: self.panel._ready)
        panel = self.panel
        self.assertEqual(panel._radio_journal["status"], "available")
        panel.transport.clock.playing = True
        panel.radio_button.invoke()
        self.assertFalse(panel.transport.clock.playing)
        self.assertIsNotNone(panel._radio_window)
        def children(widget):
            for child in widget.winfo_children():
                yield child
                yield from children(child)
        journal = next(w for w in children(panel._radio_window) if isinstance(w, tk.Text))
        self.assertEqual(str(journal.cget("state")), "disabled")
        contents = journal.get("1.0", "end")
        self.assertLess(contents.index("круг 2"), contents.index("круг 1"))
        self.assertIn("Готовься защищаться.", contents)
        window = panel._radio_window
        panel.close()
        self.assertFalse(window.winfo_exists())

    def test_event_filter_jump_timeline_and_teardown(self):
        self.spin_until(lambda: self.panel._ready)
        panel = self.panel
        self.assertIsNotNone(panel.chart)
        self.assertTrue(panel.qa_copy_button.winfo_exists())
        panel.qa_copy_button.invoke()
        self.assertIn("ARE-G3.3C-redacted-qa-v1", panel.clipboard_get())
        self.assertTrue(panel.journal_card.winfo_exists())
        self.assertTrue(panel.chronology_card.winfo_exists())
        self.assertIsNot(panel.back_button.master, panel.play_button.master)
        self.assertEqual(panel.back_button.cget("text"), "← К списку записей")
        self.assertEqual(panel._event_mode, "last40")
        self.assertEqual(panel.session_heading.cget("text"),
                         "Не определено · Не определено")
        self.assertFalse(panel.scale.winfo_ismapped())  # one public timeline only
        self.assertIs(panel.aero_status.master.master, panel.aero_caption.master)
        self.assertIsNotNone(panel.chart._model)
        self.assertTrue(panel.chart._model["points"])
        # G3.3: both responsive layouts retain the SAME verified time cursor.
        panel._workspace_resize(type("Resize", (), {"width": 720})())
        self.assertTrue(panel._narrow_layout)
        panel._workspace_resize(type("Resize", (), {"width": 1200})())
        self.assertFalse(panel._narrow_layout)
        panel.chart._width = 850
        panel.chart._draw()
        self.assertTrue(panel.chart.canvas.find_all())
        self.assertEqual(len(panel._event_catalog.markers), 2)
        self.assertEqual([x.code for x in panel._event_catalog.journal_markers],
                         ["COLL"])
        self.assertNotIn("SPTP", str(panel.event_filter.cget("values")))
        menu = panel.event_category.cget("menu")
        labels = [panel.tk.call(menu, "entrycget", i, "-label")
                  for i in range(int(panel.tk.call(menu, "index", "end"))+1)]
        self.assertNotIn("Замеры скорости", labels)
        self.assertNotIn("стр.", panel.event_page_info.cget("text"))
        self.assertIn("До этого момента", panel.event_list.get(0))
        panel._select_event_mode("important")
        self.assertEqual(panel._event_mode, "important")
        self.assertEqual(panel._visible_event_rows, ())
        panel._select_event_mode("last40")
        panel._render_aero(None, ())
        self.assertEqual(panel.aero_status.cget("text"), "—")
        self.assertIn("не определена", panel.aero_availability.cget("text"))
        panel._render_aero({"mode": "straight", "available": True}, ())
        self.assertEqual(panel.aero_status.cget("text"), "ON")
        panel._render_aero({"mode": "corner", "available": False}, ())
        self.assertEqual(panel.aero_status.cget("text"), "OFF")
        self.assertEqual(panel._visible_event_rows, ())
        self.assertEqual(len(panel._timeline_model.buckets), 96)
        self.assertEqual(
            sum(x.count for x in panel._timeline_model.buckets), 1)
        self.assertAlmostEqual(panel.transport.duration_seconds, 3.0)
        # Seek to end of clean history before selecting a visible event.
        self.assertTrue(panel._request_seek(3.0))
        self.spin_until(lambda: abs(panel.scale.get() - 3.0) < .02)
        self.assertEqual(
            [x.code for x in panel._visible_event_rows], ["COLL"])
        panel.event_list.selection_set(0)
        panel._jump_event()
        self.spin_until(
            lambda: not panel.transport.future or panel.transport.future.done())
        self.spin_until(lambda: abs(panel.scale.get() - 1.0) < .02)
        self.assertFalse(panel.transport.clock.playing)
        self.assertEqual(panel.readouts["gear"][0].cget("text"), "2")
        # A filtered event list must not include the abandoned OVTK.
        panel.event_filter.current(3)  # explicitly select OVTK by code
        panel._filter_events(None)
        self.assertEqual(panel._visible_event_rows, ())
        self.assertEqual(panel.event_list.size(), 1)
        self.assertIn("не найдено", panel.event_list.get(0))
        panel.event_filter.current(0)
        panel._filter_events(None)
        self.assertEqual(panel.event_list.size(), 1)
        panel._select_event_mode("important")
        self.assertEqual(len(panel._visible_event_rows), 1)
        panel._manual_journal_scroll(None)
        self.assertFalse(panel._event_follow)
        panel._follow_latest_events()
        self.assertTrue(panel._event_follow)
        self.assertEqual(panel.event_list.size(), 1)
        # Graphical strip can use same nonblocking exact-time navigation.
        panel._timeline_width = 500
        click = type("Click", (), {"x": 6 + (500 - 12) * .5})()
        panel._timeline_click(click)
        self.spin_until(lambda: abs(panel.scale.get() - 1.5) < .02)
        panel.close()
        self.assertTrue(panel._closed)


if __name__ == "__main__":
    unittest.main()
