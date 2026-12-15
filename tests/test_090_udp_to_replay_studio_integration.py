"""End-to-end localhost UDP -> staged race -> Replay Studio; PS5-free."""
import socket
from contextlib import closing
import sqlite3
import struct
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from profiles import ProfileStore
from production_context_090 import ProductionContext090
from production_live_090 import ProductionLive090
from ui.replay_access_guard_090 import ReplayAccessGuard
from ui.replay_clean_transport_090 import CleanReplayTransport090


UID = 0x123456789ABC


def frame(packet_id, size, game_time, event=None):
    raw = bytearray(size)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = packet_id
    struct.pack_into("<Q", raw, 7, UID)
    struct.pack_into("<f", raw, 15, game_time)
    raw[27] = 0
    if packet_id == 1:
        raw[35] = 15
        raw[36] = 3
    if packet_id == 2:
        raw[62] = 1
        raw[63] = 2
    if packet_id == 6:
        struct.pack_into("<H", raw, 29, 285)
    if event:
        raw[29:33] = event
    return bytes(raw)


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def await_condition(predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.025)
    return bool(predicate())


class RealUdpToReplayStudio090Tests(unittest.TestCase):
    def test_completed_race_opens_in_real_clean_replay_transport(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ProfileStore(Path(tmp) / "Data")
            identity = store.create("UDP Pilot", "Engineer")
            identity = store.choose(identity.profile_id)
            context = ProductionContext090(
                store=store, identity=identity,
                before_replay_change=lambda: None,
                reset_live=lambda: None, reset_analysis=lambda: None)
            port = free_port()
            live = ProductionLive090(
                context=context, host="127.0.0.1", port=port,
                completed_only=True)
            transport = None
            try:
                live.start()
                destination = ("127.0.0.1", port)
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                    for raw in (
                        frame(1, 926, 0.0),
                        frame(2, 1399, 0.1),
                        frame(6, 1448, 1.0),
                        frame(6, 1448, 2.0),
                    ):
                        sender.sendto(raw, destination)
                        time.sleep(0.045)
                    self.assertTrue(await_condition(
                        lambda: live.sink._snapshot_count > 0 or live.error),
                        "UDP receiver did not persist a real LIVE snapshot")
                    self.assertIsNone(live.error)
                    root = store.recording_dir(identity.profile_id, create=False)
                    self.assertEqual(len(list((root / ".pending").glob("*.sqlite"))), 1)
                    self.assertEqual(list(root.glob("*.sqlite")), [])
                    for raw in (
                        frame(3, 45, 3.0, b"CHQF"),
                        frame(3, 45, 3.1, b"SEND"),
                        frame(8, 1134, 3.2),
                    ):
                        sender.sendto(raw, destination)
                        time.sleep(0.045)
                self.assertTrue(await_condition(
                    lambda: live.sink.completed_count == 1 or live.error),
                    "Race did not transition from .pending to Replay")
                self.assertIsNone(live.error)
                self.assertEqual(live.sink.completed_count, 1)
                live.stop()
                saved = list(root.glob("*.sqlite"))
                self.assertEqual(len(saved), 1)
                self.assertEqual(list((root / ".pending").glob("*.sqlite")), [])
                self.assertEqual(len(store.sessions(identity.profile_id)), 1)
                guard = ReplayAccessGuard(
                    store, is_recording_active=lambda path: False)
                self.assertTrue(guard(identity.profile_id, saved[0]))
                transport = CleanReplayTransport090(
                    saved[0], profile_id=identity.profile_id,
                    authorize=guard)
                self.assertTrue(transport.start())
                result = None
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline:
                    result = transport.poll()
                    if result is not None:
                        break
                    time.sleep(0.025)
                self.assertIsNotNone(result, "Replay Studio worker did not load")
                self.assertEqual(result["mode"], "clean")
                self.assertGreater(result["count"], 0)
                self.assertGreater(result["duration"], 0)
                self.assertEqual(result["flashbacks"], 0)
                self.assertTrue(transport.seek(1.0))
                position = None
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    position = transport.poll()
                    if position is not None:
                        break
                    time.sleep(0.025)
                self.assertIsNotNone(position, "Replay seek did not complete")
                self.assertEqual(position["mode"], "clean")
                self.assertAlmostEqual(position["position"], 1.0)
                # Close the first worker, reopen the SAME persisted recording
                # with a new Replay worker, and verify independent seeking.
                transport.close()
                transport.wait_closed(timeout=5)
                transport = CleanReplayTransport090(
                    saved[0], profile_id=identity.profile_id,
                    authorize=guard)
                self.assertTrue(transport.start())
                reopened = None
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline:
                    reopened = transport.poll()
                    if reopened is not None:
                        break
                    time.sleep(0.025)
                self.assertIsNotNone(reopened, "Saved Replay failed to reopen")
                self.assertEqual(reopened["count"], result["count"])
                self.assertEqual(reopened["duration"], result["duration"])
                self.assertTrue(transport.seek(1.0))
                self.assertTrue(await_condition(
                    lambda: transport.future is not None
                    and transport.future.done()))
                reopened_position = transport.poll()
                self.assertAlmostEqual(reopened_position["position"], 1.0)
                with closing(sqlite3.connect(saved[0])) as db:
                    self.assertGreater(db.execute(
                        "select count(*) from snapshots").fetchone()[0], 0)
            finally:
                if transport is not None:
                    transport.close()
                    transport.wait_closed(timeout=5)
                live.stop()
                context.close()


if __name__ == "__main__":
    unittest.main()
