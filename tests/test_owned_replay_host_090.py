"""Owned Replay host tests: real temporary ProfileStore + Tk integration.

Never inspect real user data; synthetic recordings are tiny temporary files.
"""
from pathlib import Path
import gc
from contextlib import closing
import sqlite3
import struct
import zlib
from tempfile import TemporaryDirectory
import sys
import time
import tkinter as tk
from tkinter import ttk
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from profiles import ProfileStore
from ui.app_shell_090 import AppShell090
from ui.owned_replay_host_090 import OwnedReplayHost090
from ui.replay_overview_worker import ReplayOverviewWorker
from ui.replay_overview_controller import ReplayOverviewController
from ui.dashboard_090 import RaceDashboard090


def fake_rows():
    return [(0, {"data": {"lap": 1, "lastlap": 0}}),
            (1, {"data": {"lap": 2, "lastlap": 91234}}),
            (2, {"data": {"lap": 3, "lastlap": 90111}})]


class FakeShell:
    def __init__(self):
        self.factories = {}
        self.status = []
        self.selected = None
    def register_screen(self, key, factory):
        self.factories[key] = factory
    def unregister_screen(self, key):
        self.factories.pop(key, None)
    def set_source_status(self, value):
        self.status.append(value)
    def select(self, key):
        self.selected = key


class FakeController:
    def __init__(self):
        self.open_calls = []
        self.invalidations = 0
        self.closes = 0
    def open(self, *args, **kwargs):
        self.open_calls.append((args, kwargs))
    def invalidate(self):
        self.invalidations += 1
    def close(self):
        self.closes += 1


class OwnedReplayHostTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = ProfileStore(self.tmp.name)
        self.pilot = self.store.create("Test Driver", "Race Engineer")
        self.other = self.store.create("Second Driver", "Race Engineer")
        self.path = self.store.recording_dir(self.pilot.profile_id) / "first.sqlite"
        self.path.write_bytes(b"synthetic-fixture")
        self.store.register_recording(
            self.pilot.profile_id, self.path,
            session_uid="a" * 16, packet_format=2025, player_car_index=0)
        self.shell = FakeShell()
        self.ctrl = FakeController()
        self.busy = set()
        self.host = OwnedReplayHost090(
            self.shell, self.store, controller=self.ctrl,
            is_recording_active=lambda path: path in self.busy)

    def test_browser_lists_only_active_profile_ledger(self):
        self.assertEqual(self.host.sources(), (("first.sqlite", self.path),))
        self.host.before_profile_change()
        self.store.choose(self.other.profile_id)
        self.assertEqual(self.host.sources(), ())
        self.assertEqual(self.ctrl.invalidations, 1)

    def test_cannot_browser_unregistered_or_foreign_recording(self):
        extra = self.path.with_name("unregistered.sqlite")
        extra.write_bytes(b"not-owned")
        self.assertEqual(len(self.host.sources()), 1)
        self.assertEqual(self.host.sources()[0][1], self.path)
        self.assertFalse(self.host.guard(self.other.profile_id, self.path))

    def test_active_writer_policy_rejects_regardless_of_visible_browser(self):
        self.busy.add(self.path.resolve())
        self.assertIs(self.host.guard(self.pilot.profile_id, self.path), False)

    def test_requires_writer_policy_and_compat_shell(self):
        with self.assertRaises(TypeError):
            OwnedReplayHost090(self.shell, self.store, is_recording_active=None)
        with self.assertRaises(TypeError):
            OwnedReplayHost090(object(), self.store, is_recording_active=lambda p: False)

    def test_close_clears_screen_and_invalidates_worker(self):
        self.assertIn("replay", self.shell.factories)
        self.host.close()
        self.assertEqual(self.ctrl.closes, 1)
        self.assertNotIn("replay", self.shell.factories)
        with self.assertRaises(RuntimeError):
            self.host.sources()
        self.host.close()
        self.assertEqual(self.ctrl.closes, 1)

    def test_bounded_library_fails_closed_instead_of_truncating(self):
        original = self.store.sessions
        self.store.sessions = lambda profile: [("profiles/p/recordings/a.sqlite",)] * 501
        try:
            self.assertEqual(self.host.sources(), ())
        finally:
            self.store.sessions = original


class OwnedReplayTkTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("No display; visual test requires actual Tk desktop")
        self.addCleanup(self.root.destroy)
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = ProfileStore(self.tmp.name)
        self.profile = self.store.create("Test Driver", "Race Engineer")
        self.path = self.store.recording_dir(self.profile.profile_id) / "one.sqlite"
        self.path.write_bytes(b"fixture")
        self.store.register_recording(
            self.profile.profile_id, self.path,
            session_uid="a"*16, packet_format=2025, player_car_index=0)

    def test_library_has_one_clean_open_action_no_raw_or_legacy_button(self):
        shell = AppShell090(self.root)
        bridge = OwnedReplayHost090(
            shell, self.store, is_recording_active=lambda path: False,
            controller=FakeController())
        self.addCleanup(bridge.close)
        shell.select("replay")
        listing = shell.content.winfo_children()[0]
        self.assertIn(("replay", "REPLAY STUDIO"), shell.sections)
        self.assertTrue(any(isinstance(w, tk.Label)
                            and w.cget("text") == "REPLAY STUDIO"
                            for w in listing.winfo_children()))
        self.assertFalse(any("RAW" in w.cget("text") for w in
                             listing.winfo_children()
                             if isinstance(w, (tk.Button, ttk.Button))))
        buttons = [w for w in listing.winfo_children()
                   if isinstance(w, tk.Button)]
        self.assertEqual(len(buttons), 2)
        self.assertEqual(buttons[0].cget("text"), "Открыть в Replay Studio")
        self.assertEqual(buttons[1].cget("text"),
                         "Подключить существующий SQLite…")
        self.assertEqual(bridge.sources(), (("one.sqlite", self.path),))
        buttons[0].invoke()
        self.assertIsNotNone(bridge._session)
        self.assertTrue(bridge._session.clean)
        self.assertIs(bridge._session.authorize, bridge.guard)
        self.assertEqual(shell.current_section, "replay")
        self.assertFalse(bridge.controller.open_calls)
        bridge._back_to_browser()

    def test_library_selection_survives_widget_lifecycle_and_screen_return(self):
        shell = AppShell090(self.root)
        bridge = OwnedReplayHost090(
            shell, self.store, is_recording_active=lambda path: False,
            controller=FakeController())
        self.addCleanup(bridge.close)
        for _ in range(3):
            shell.select("replay")
            listing = shell.content.winfo_children()[0]
            card = next(w for w in listing.winfo_children()
                        if isinstance(w, tk.Frame) and w.cget("bg") != "#101722")
            chooser = next(w for w in card.winfo_children()
                           if isinstance(w, tk.Frame))
            view = next(w for w in chooser.winfo_children()
                        if isinstance(w, tk.Listbox))
            gc.collect()
            self.assertEqual(view.curselection(), (0,))
            self.assertIn("one.sqlite", view.get(0))

    def test_invalid_archive_in_studio_fails_closed_not_raw_fallback(self):
        shell = AppShell090(self.root)
        bridge = OwnedReplayHost090(
            shell, self.store, is_recording_active=lambda path: False,
            controller=FakeController())
        self.addCleanup(bridge.close)
        shell.select("replay")
        listing = shell.content.winfo_children()[0]
        button = next(w for w in listing.winfo_children()
                      if isinstance(w, tk.Button)
                      and w.cget("text") == "Открыть в Replay Studio")
        button.invoke()
        self.assertTrue(bridge._session.clean)
        from ui.replay_player_090 import ReplayPlayerPanel090
        panel = shell.content.winfo_children()[0]
        self.assertIsInstance(panel, ReplayPlayerPanel090)
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            self.root.update()
            if "Ошибка чтения" in panel.info.cget("text"):
                break
            time.sleep(.01)
        self.assertIn("Ошибка чтения", panel.info.cget("text"))
        bridge._back_to_browser()
        self.assertFalse(panel.winfo_exists())
        self.assertEqual(shell.current_section, "replay")

    def test_clean_session_keeps_identity_and_position_after_navigation(self):
        # Actual host/shell, actual read-only SQLite worker, synthetic packets.
        # This is not a test of original user telemetry.
        self.path.unlink()
        # sqlite3.Connection.__exit__ commits but does NOT close the handle.
        # Explicit close is essential for Windows temp-fixture cleanup.
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE snapshots(t REAL,state TEXT)")
            db.execute("CREATE TABLE packets(t REAL,b BLOB)")
            for i in range(10):
                raw = bytearray(1448)
                struct.pack_into("<H", raw, 0, 2026)
                raw[5], raw[6] = 1, 6
                raw[7:15] = b"RACEUID1"
                struct.pack_into("<fII", raw, 15, float(i + 1), 4, 4)
                raw[27] = 4
                db.execute("INSERT INTO packets VALUES (?,?)",
                           (float(i) / 10, zlib.compress(bytes(raw))))
            db.commit()
        shell = AppShell090(self.root)
        bridge = OwnedReplayHost090(
            shell, self.store, is_recording_active=lambda path: False,
            controller=FakeController())
        captured_session = [None]

        def close_and_drain():
            # UI teardown stays asynchronous. The Windows test must wait
            # for the worker's queued SQLite cursor.close before deleting
            # TemporaryDirectory (Windows keeps open SQLite files locked).
            bridge.close()
            if captured_session[0] is not None:
                captured_session[0].wait_closed(timeout=10)

        self.addCleanup(close_and_drain)
        shell.select("replay")
        browser = shell.content.winfo_children()[0]
        buttons = [w for w in browser.winfo_children()
                   if isinstance(w, tk.Button)]
        buttons[0].invoke()
        panel = shell.content.winfo_children()[0]
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline and not panel._ready:
            self.root.update()
            time.sleep(.01)
        self.assertTrue(panel._ready)
        session = bridge._session
        self.assertIsNotNone(session)
        captured_session[0] = session
        transport = session._transport
        self.assertTrue(panel._request_seek(3.0))
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            self.root.update()
            if abs(float(panel.scale.get()) - 3.0) < .01:
                break
            time.sleep(.01)
        self.assertAlmostEqual(float(panel.scale.get()), 3.0, places=1)
        self.assertIsNotNone(session._position_model)
        panel._toggle()
        self.assertTrue(session.clock.playing)
        shell.select("overview")
        self.assertFalse(panel.winfo_exists())
        self.assertFalse(session.clock.playing)
        self.assertIs(bridge._session, session)
        self.assertIs(session._transport, transport)
        shell.select("replay")
        again = shell.content.winfo_children()[0]
        self.assertIsNot(again, panel)
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            self.root.update()
            if again._ready and abs(float(again.scale.get()) - 3.0) < .01:
                break
            time.sleep(.01)
        self.assertTrue(again._ready)
        self.assertAlmostEqual(float(again.scale.get()), 3.0, places=1)
        self.assertIs(bridge._session, session)
        self.assertIs(again.transport, session)
        self.assertIs(session._transport, transport)
        self.assertFalse(session.clock.playing)

        # G3.2 acceptance regression: clicking the REAL "К списку" button
        # must discard the session, unlike tab navigation which resumes it.
        back_buttons = [
            w for row in again.winfo_children()
            for w in row.winfo_children()
            if isinstance(w, (ttk.Button, tk.Button)) and w.cget("text") == "◀ К списку"
        ]
        self.assertEqual(len(back_buttons), 1)
        back_buttons[0].invoke()
        self.assertTrue(session.closed)
        session.wait_closed(timeout=10)
        self.assertIsNone(bridge._session)
        self.assertIsNone(bridge._player_choice)
        self.assertEqual(shell.current_section, "replay")
        listing = shell.content.winfo_children()[0]
        self.assertIsInstance(listing, tk.Frame)
        self.assertTrue(any(
            isinstance(child, tk.Label)
            and child.cget("text") == "REPLAY STUDIO"
            for child in listing.winfo_children()))
        buttons = [w for w in listing.winfo_children()
                   if isinstance(w, tk.Button)]
        buttons[0].invoke()  # A fresh canonical player, not SESSION RESUME.
        fresh = shell.content.winfo_children()[0]
        new_session = bridge._session
        self.assertIsNotNone(new_session)
        self.assertIsNot(new_session, session)
        self.assertIsNot(new_session._transport, transport)
        captured_session[0] = new_session
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline and not fresh._ready:
            self.root.update()
            time.sleep(.01)
        self.assertTrue(fresh._ready)
        self.assertEqual(new_session.clock.seconds, 0)
        self.assertFalse(new_session.clock.playing)
        self.assertNotIn("SESSION RESUME", fresh.info.cget("text"))
        self.assertEqual(int(float(fresh.scale.get())), 0)

    def test_real_worker_model_reaches_approved_dashboard(self):
        shell = AppShell090(self.root)
        bridge = OwnedReplayHost090(
            shell, self.store, is_recording_active=lambda path: False)
        # The worker is real, loader is deterministic mocked racing packets.
        # This checks all actual async controller, owned ProfileStore and UI
        # rendering boundaries without corrupting the fixture SQLite.
        bridge.controller.worker.close()
        bridge.controller.worker = ReplayOverviewWorker(
            bridge.guard, loader=lambda path, clean: fake_rows())
        # Replay overview is a SECOND, independent route: opening it from
        # LIVE RACE must not replace the first car/HUD screen.
        shell.select("overview")
        bridge.controller.open(self.profile.profile_id, self.path,
                               selected_laps=(1, 2))
        end = time.monotonic() + 4
        while time.monotonic() < end:
            self.root.update()
            cards = [x for x in shell.content.winfo_children()
                     if isinstance(x, RaceDashboard090)]
            if cards and cards[0].prepared["status"] == "ready":
                self.assertEqual(cards[0].prepared["count"], 2)
                self.assertIsNone(cards[0].prepared["comparison"])
                break
            time.sleep(.01)
        else:
            self.fail("Replay model did not reach actual Tk dashboard")
        bridge.before_profile_change()
        self.assertEqual(shell.content.winfo_children()[0].prepared["status"],
                         "unavailable")
        bridge.close()


if __name__ == "__main__":
    unittest.main()
