"""LIVE preview host lifecycle and offline safety, no actual UDP binds."""
import importlib.util
from pathlib import Path
import sys
import tkinter as tk
import unittest
from unittest.mock import patch, MagicMock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
spec=importlib.util.spec_from_file_location(
    "preview_live_090",ROOT/"ci"/"preview_live_090.py")
live=importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)

from live_protocol_090 import LiveSnapshot090
from ui.app_shell_090 import AppShell090


class FakeService:
    def __init__(self):
        self.starts=0
        self.closes=0
        self.error=None
        self.state="ОЖИДАНИЕ UDP"
        self.rate=0.0
    def start(self):
        self.starts+=1
    def close(self):
        self.closes+=1
    def latest(self):
        return LiveSnapshot090(self.state,None,0,{}, {}, self.rate,None,0)


class LiveHostUnitTests(unittest.TestCase):
    def test_explicit_opt_in_is_required(self):
        self.assertFalse(live.parse_args([]).listen)
        self.assertFalse(live.parse_args(["--bind", "127.0.0.1"]).listen)
        self.assertTrue(live.parse_args(["--listen"]).listen)
        self.assertEqual(live.parse_args(["--listen"]).bind,"0.0.0.0")
        self.assertEqual(live.parse_args(
            ["--listen","--bind","127.0.0.1"]).bind,"127.0.0.1")
        with self.assertRaises(SystemExit):
            live.parse_args(["--simulation", "--bind", "127.0.0.1"])

    def test_main_wm_close_destroys_tk_exactly_once(self):
        # Regression: closing the native window must not call winfo after destroy.
        root = MagicMock()
        callbacks = {}

        def register(name, callback):
            callbacks[name] = callback

        def mainloop():
            callbacks["WM_DELETE_WINDOW"]()
            callbacks["WM_DELETE_WINDOW"]()

        root.protocol.side_effect = register
        root.mainloop.side_effect = mainloop
        with patch.object(live.tk, "Tk", return_value=root):
            with patch.object(live, "LiveTelemetryService090"):
                with patch.object(live, "LivePreviewHost090") as host_class:
                    live.main([])
                    host_class.return_value.close.assert_called_once()
        root.destroy.assert_called_once()
        root.winfo_exists.assert_not_called()

    def test_main_event_loop_return_closes_tk_without_winfo(self):
        root = MagicMock()
        with patch.object(live.tk, "Tk", return_value=root):
            with patch.object(live, "LiveTelemetryService090"):
                with patch.object(live, "LivePreviewHost090") as host_class:
                    live.main([])
                    host_class.return_value.close.assert_called_once()
        root.destroy.assert_called_once()
        root.winfo_exists.assert_not_called()

    def test_preview_source_does_not_import_profile_or_recorder(self):
        source=(ROOT/"ci"/"preview_live_090.py").read_text(
            encoding="utf-8")
        for token in ("import storage", "from profiles", "ProfileStore(",
                      "Archive(", "sqlite3.connect", "register_recording("):
            self.assertNotIn(token, source)


class LiveHostTkTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root=tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(self.root.destroy)

    def test_double_click_starts_dashboard_without_binding_udp(self):
        svc = FakeService()
        host = live.LivePreviewHost090(self.root, service=svc)
        host.start(listen=False)
        self.assertEqual(svc.starts, 0)
        self.assertIn("UDP отключён", host.shell.footer.cget("text"))
        self.assertIn("live_race", host.shell._nav_buttons)
        host.shell.select("peloton")
        self.assertEqual(host.shell.current_section, "peloton")
        host.close()
        self.assertEqual(svc.closes, 1)

    def test_start_stops_one_source_and_sets_waiting_status(self):
        svc=FakeService()
        host=live.LivePreviewHost090(self.root,service=svc)
        host.start()
        self.assertEqual(svc.starts,1)
        self.assertIn("ожидание UDP",host.shell.footer.cget("text"))
        host.close()
        self.assertEqual(svc.closes,1)
        host.close()
        self.assertEqual(svc.closes,1)

    def test_live_and_disconnect_status_from_same_source(self):
        svc=FakeService()
        host=live.LivePreviewHost090(self.root,service=svc)
        host.start()
        svc.state="LIVE"
        svc.rate=38.2
        host._update_status()
        self.assertIn("38 пак/с",host.shell.footer.cget("text"))
        svc.state="СИГНАЛ ПОТЕРЯН"
        host._update_status()
        self.assertIn("сигнал потерян",host.shell.footer.cget("text"))
        host.close()

    def test_duplicate_start_rejected_before_second_udp_bind(self):
        svc=FakeService()
        host=live.LivePreviewHost090(self.root,service=svc)
        host.start()
        with self.assertRaises(RuntimeError):
            host.start()
        self.assertEqual(svc.starts,1)
        host.close()

    def test_race_control_and_peloton_are_present_as_independent_modules(self):
        svc=FakeService()
        host=live.LivePreviewHost090(self.root,service=svc)
        self.assertIn("live_race",host.shell._nav_buttons)
        self.assertIn("overview",host.shell._nav_buttons)
        self.assertEqual(list(host.shell._nav_buttons)[:2],
                         ["live_race","overview"])
        self.assertIn("peloton",host.shell._nav_buttons)
        self.assertEqual(host.shell.current_section,"live_race")
        host.shell.select("peloton")
        self.assertEqual(host.shell.current_section,"peloton")
        host.close()


if __name__=="__main__":
    unittest.main()
