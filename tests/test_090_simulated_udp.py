"""Synthetic-only QA UDP stream: binary fidelity, loopback and UI provenance."""
import importlib.util
import io
from contextlib import redirect_stdout
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
import sys
import tkinter as tk
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
sys.path.insert(0,str(ROOT/"ci"))

from live_protocol_090 import EXPECTED, decode_packet, LiveAccumulator090
from live_presenters_090 import project_live
from ui.app_shell_090 import AppShell090
from ui.live_screens_090 import LiveScreens090,RaceControl090,Peloton090

import simulate_f1_udp_090 as sim
import preview_live_090 as host_module


class SimulationPacketTests(unittest.TestCase):
    def test_six_packets_are_valid_2026_frames(self):
        packets=sim.make_packets(7.5)
        self.assertEqual(len(packets),6)
        for raw, packet_id in zip(packets,(1,2,4,6,7,10)):
            with self.subTest(packet_id=packet_id):
                self.assertEqual(len(raw),EXPECTED[packet_id])
                decoded=decode_packet(raw)
                self.assertIsNotNone(decoded)
                self.assertEqual(decoded[2],packet_id)
                self.assertEqual(decoded[1],sim.PLAYER)

    def test_bounded_snapshot_contains_synthetic_car_and_peloton(self):
        acc=LiveAccumulator090()
        for p in sim.make_packets(8.0):
            self.assertTrue(acc.ingest(p,now=100.0))
        data=project_live(acc.snapshot(now=100.05))
        self.assertEqual(data["source"],"live-f1-25")
        self.assertGreater(data["car"]["speed"],50)
        self.assertEqual(len(data["peloton"]),20)
        self.assertTrue(data["peloton"][sim.PLAYER]["player"])
        self.assertTrue(all(x["name"].startswith("SIM DRIVER ")
                            for x in data["peloton"]))
        self.assertEqual(data["car"]["compound"],"Soft")
        self.assertAlmostEqual(data["car"]["wear"][0],12.52,places=3)
        self.assertAlmostEqual(data["car"]["fuel"],44.8,places=3)

    def test_generator_values_progress_but_never_create_invalid_f1_fields(self):
        a,b=sim.make_packets(0.0),sim.make_packets(25.0)
        first=decode_packet(a[3])[3]
        second=decode_packet(b[3])[3]
        self.assertNotEqual(first["speed"],second["speed"])
        self.assertNotEqual(decode_packet(a[1])[3]["lap"],
                            decode_packet(b[1])[3]["lap"])
        for t in (0.0,12.0,60.0,599.0):
            for packet in sim.make_packets(t):
                self.assertIsNotNone(decode_packet(packet))

    def test_requires_explicit_simulation_and_loopback_preview(self):
        with self.assertRaises(SystemExit):
            sim.parse_args([])
        with self.assertRaises(SystemExit):
            sim.parse_args(["--simulate","--seconds","0"])
        with self.assertRaises(SystemExit):
            sim.parse_args(["--simulate","--hz","31"])
        self.assertEqual(sim.parse_args(["--simulate"]).seconds,60)
        with self.assertRaises(SystemExit):
            host_module.parse_args(["--listen","--simulation"])
        args=host_module.parse_args(
            ["--listen","--simulation","--bind","127.0.0.1"])
        self.assertTrue(args.simulation)

    def test_sender_is_local_only_bounded_and_closes_socket(self):
        class FakeSocket:
            def __init__(self):
                self.destinations=[]
                self.sent=[]
                self.closed=False
            def sendto(self,packet,destination):
                self.destinations.append(destination)
                self.sent.append(packet)
            def close(self):
                self.closed=True
        fake=FakeSocket()
        current=[0.0]
        args=SimpleNamespace(seconds=1,hz=2)
        count=sim.send_loop(args,socket_factory=lambda:fake,
             clock=lambda:current[0],
             sleep=lambda duration:current.__setitem__(0,current[0]+duration))
        self.assertEqual(count,12)
        self.assertEqual(len(fake.sent),12)
        self.assertEqual(set(fake.destinations),{("127.0.0.1",20777)})
        self.assertTrue(fake.closed)

    def test_main_prints_on_legacy_windows_console_encoding(self):
        # Windows GitHub runners may expose cp1252 rather than UTF-8.
        output = io.BytesIO()
        text = io.TextIOWrapper(output, encoding="cp1252",
                                errors="strict", write_through=True)
        with patch.object(sim, "send_loop", return_value=6):
            with redirect_stdout(text):
                sim.main(["--simulate", "--seconds", "1", "--hz", "1"])
        text.flush()
        self.assertIn(b"SIMULATION", output.getvalue())
        self.assertIn(b"synthetic UDP packets", output.getvalue())

    def test_simulator_never_reads_or_writes_profile_storage(self):
        s=(ROOT/"ci"/"simulate_f1_udp_090.py").read_text(
            encoding="utf-8")
        for forbidden in ("ProfileStore(", "Archive(", "sqlite3",
                          "register_recording(", "open("):
            self.assertNotIn(forbidden,s)


class SimulationTkTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root=tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            self.skipTest("Desktop display unavailable")
        self.addCleanup(self.root.destroy)

    def test_simulation_provenance_visible_in_window_and_both_modules(self):
        class FakeService:
            error=None
            def start(self): pass
            def close(self): pass
            def latest(self):
                a=LiveAccumulator090()
                for packet in sim.make_packets(8.0):
                    a.ingest(packet,now=10.0)
                # The UI host obtains a fresh snapshot; source is known only
                # from explicit --simulation and cannot silently be real.
                return a.snapshot(10.1)
        service=FakeService()
        shell=AppShell090(self.root,version="0.9.0-dev · СИМУЛЯЦИЯ")
        host=host_module.LivePreviewHost090(
            self.root,service=service,shell=shell,simulation=True)
        host.start()
        self.assertIn("СИМУЛЯЦИЯ",shell.footer.cget("text"))
        host.screens._tick()
        race=next(w for w in shell.content.winfo_children()
                  if isinstance(w,RaceControl090))
        self.assertIn("СИМУЛЯЦИЯ",race.state.cget("text"))
        shell.select("peloton")
        host.screens._tick()
        table=next(w for w in shell.content.winfo_children()
                   if isinstance(w,Peloton090))
        self.assertIn("СИМУЛЯЦИЯ",table.state.cget("text"))
        self.assertEqual(len(table.tree.get_children()),20)
        host.close()

    def test_simulation_label_persists_on_signal_loss(self):
        class Empty:
            error=None
            def start(self): pass
            def close(self): pass
            def latest(self):
                return LiveAccumulator090().snapshot(now=20)
        shell=AppShell090(self.root)
        host=host_module.LivePreviewHost090(
            self.root,service=Empty(),shell=shell,simulation=True)
        host.start()
        self.assertIn("СИМУЛЯЦИЯ",shell.footer.cget("text"))
        host.screens._tick()
        race=next(w for w in shell.content.winfo_children()
                  if isinstance(w,RaceControl090))
        self.assertIn("СИМУЛЯЦИЯ",race.state.cget("text"))
        host.close()


if __name__=="__main__":
    unittest.main()
