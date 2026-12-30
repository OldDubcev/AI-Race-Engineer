"""Windows G1 integrated GUI smoke: real ProfileStore, actual Tk shell.

No native UDP bind, user profile path, or real bug-report upload.
The tests deliberately use the v0.8.4 identity/Archive services and
the v0.9.0 shell/Replay browser to catch integration errors unit stubs miss.
"""
from pathlib import Path
import tempfile
import tkinter as tk
import sys
import unittest
import socket
import gc
import time
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from profiles import ProfileStore
from g1_integrated_host_090 import G1IntegratedHost090
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ci"))
from simulate_f1_udp_090 import make_packets


class G1IntegratedWindowsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store=ProfileStore(Path(self.temp.name)/"Data")
        self.a=self.store.create("Test pilot A","Engineer A")
        self.b=self.store.create("Test pilot B","Engineer B")
        self.store.choose(self.a.profile_id)
        try:
            self.root=tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.host=None
        self.addCleanup(self._close_on_ui_thread)
        self.host=G1IntegratedHost090(
            self.root,store=self.store,identity=self.a)

    def _close_on_ui_thread(self):
        # Flush queued ttk events and collect Tk callback/widget cycles here,
        # before a subsequent background UDP/analysis worker can trigger GC.
        try:
            if self.host is not None:
                self.host.close()
            self.root.update_idletasks()
        finally:
            self.root.destroy()
            self.host=self.root=None
            gc.collect()

    def test_real_toolbar_profile_switch_updates_context_and_registry(self):
        self.assertIsNotNone(self.host.shell.profile_button)
        self.assertIsNotNone(self.host.shell.report_button)
        self.assertIsNone(self.host.service._sock)
        self.assertIsNone(self.host.service._thread)
        self.assertFalse(self.host.context.is_recording())
        before=self.host.context.archive
        with patch("ui.legacy_actions_port_090.choose_profile",
                   side_effect=lambda *a,**kw:self.store.choose(
                       self.b.profile_id)):
            self.host.shell.profile_button.invoke()
        self.assertEqual(self.store.active().profile_id,self.b.profile_id)
        self.assertEqual(self.host.context.identity.profile_id,
                         self.b.profile_id)
        self.assertIsNot(self.host.context.archive,before)
        self.assertIn("Test pilot B",
                      self.host.shell.identity_text.cget("text"))
        self.assertEqual(self.host.shell.current_section,"live_race")

    def test_feedback_button_calls_local_only_dialog_with_warning(self):
        # The real 0.9 form intentionally warns that public GitHub uploads
        # are blocked. Mock the modal warning in headless CI to prevent
        # a hidden Tk messagebox from deadlocking the Windows runner.
        with patch("ui.legacy_actions_port_090.messagebox.showwarning") as warn:
            with patch("ui.legacy_actions_port_090.show_report_dialog") as send:
                self.host.shell.report_button.invoke()
                send.assert_called_once_with(self.root,"v0.9.0-dev")
                warn.assert_called_once()

    def test_replay_browser_is_built_from_original_profile_ledger(self):
        self.host.shell.select("replay")
        self.assertEqual(self.host.replay.sources(),())
        self.root.update_idletasks()
        self.assertEqual(self.host.shell.current_section,"replay")
        # No user files or recording are created by read-only browsing.
        self.assertEqual(self.store.sessions(self.a.profile_id),[])

    def test_same_profile_metadata_edit_refreshes_host_and_header(self):
        # The profile remains the same UUID but the original editor updates
        # pilot name and engineer. Host and visible header must not go stale.
        updated=self.store.update_profile_details(
            self.a.profile_id,"Renamed pilot","Renamed engineer",
            self.a.persona,self.store.profile_title(self.a.profile_id))
        with patch("ui.legacy_actions_port_090.choose_profile",
                   return_value=self.store.choose(updated.profile_id)):
            self.host.shell.profile_button.invoke()
        self.assertEqual(self.host.context.identity.pilot_name,
                         "Renamed pilot")
        self.assertIn("Renamed engineer",
                      self.host.shell.identity_text.cget("text"))

    def test_close_cancels_timers_and_replay_worker(self):
        self.root.update_idletasks()
        self.host.close()
        self.host.close()
        self.assertIsNone(self.host.context.archive.db)
        self.assertTrue(self.host.replay._closed)
        self.assertTrue(self.host.screens._closed)
        self.assertIsNone(self.host.service._sock)

    def test_g2_explicit_single_live_receiver_records_and_closes(self):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1",0))
            port=probe.getsockname()[1]
        live=self.host.start_live(host="127.0.0.1",port=port)
        self.assertIs(live,self.host.screens.service)
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sender:
            for packet in make_packets(2.0):
                sender.sendto(packet,("127.0.0.1",port))
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            if self.store.sessions(self.a.profile_id):
                break
            time.sleep(.025)
        self.assertEqual(len(self.store.sessions(self.a.profile_id)),1)
        self.assertIsNone(self.host.live.error)
        with patch("ui.legacy_actions_port_090.choose_profile") as choose:
            with patch("ui.legacy_actions_port_090.messagebox.showwarning"):
                self.host.shell.profile_button.invoke()
                choose.assert_not_called()
        self.assertEqual(self.store.active().profile_id,self.a.profile_id)
        self.host.stop_live()
        self.assertIsNone(self.host.live)
        self.assertIsNone(self.host.context.archive.db)
        with patch("ui.legacy_actions_port_090.choose_profile",
                   side_effect=lambda *a,**kw:self.store.choose(self.b.profile_id)):
            self.host.shell.profile_button.invoke()
        self.assertEqual(self.host.context.identity.profile_id,
                         self.b.profile_id)
        self.assertEqual(self.store.sessions(self.b.profile_id),[])

    def test_unjoined_udp_worker_never_triggers_cross_thread_archive_close(self):
        # If the host's network worker refuses to join, its Archive must
        # stay open rather than being closed by the Tk cleanup loop.
        packet=bytearray(32)
        packet[7:15]=bytes.fromhex("0102030405060708")
        self.host.context.archive.add(bytes(packet),1.0)
        original_archive=self.host.context.archive
        from unittest.mock import Mock
        refusing=Mock()
        refusing.close.side_effect=RuntimeError("worker still alive")
        self.host.live=refusing
        with self.assertRaisesRegex(RuntimeError,"worker still alive"):
            self.host.close()
        self.assertIs(original_archive,self.host.context.archive)
        self.assertIsNotNone(original_archive.db)
        self.assertFalse(self.host.context._closed)
        self.assertFalse(self.host._closed)
        refusing.close.side_effect=None
        self.host.close()
        self.assertIsNone(original_archive.db)

    def test_active_writer_blocks_modal_and_preserves_old_owner(self):
        from unittest.mock import Mock
        # Use real Archive writer in the GUI context, not a fake flag.
        packet=bytearray(32)
        packet[7:15]=bytes.fromhex("0102030405060708")
        self.host.context.archive.add(bytes(packet),1.0)
        with patch("ui.legacy_actions_port_090.choose_profile") as choose:
            with patch("ui.legacy_actions_port_090.messagebox.showwarning"):
                self.host.shell.profile_button.invoke()
                choose.assert_not_called()
        self.assertEqual(self.store.active().profile_id,self.a.profile_id)
        self.assertTrue(self.host.context.is_recording())


if __name__=="__main__":
    unittest.main()
