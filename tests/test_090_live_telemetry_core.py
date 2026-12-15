"""LIVE pure protocol/domain and singleton receiver tests (no game or data writes)."""
import hashlib
import json
from pathlib import Path
import queue
import socket
import struct
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from live_protocol_090 import EXPECTED, decode_packet, LiveAccumulator090
from live_service_090 import LiveTelemetryService090

ROOT = Path(__file__).resolve().parents[1]


def packet(kind=6, uid=b"12345678", player=0):
    raw = bytearray(EXPECTED[kind])
    raw[:2] = b"\xea\x07"
    raw[5] = 1
    raw[6] = kind
    raw[7:15] = uid
    raw[27] = player
    return raw


class LiveProtocolTests(unittest.TestCase):
    def test_signed_legacy_decoder_remains_byte_identical(self):
        manifest = json.loads((ROOT / "app" / "version.json").read_text(
            encoding="utf-8"))
        self.assertEqual(hashlib.sha256(
            (ROOT / "app" / "race.py").read_bytes()).hexdigest(),
            manifest["sha256"]["race.py"])

    def test_valid_car_telemetry_matches_deployed_layout(self):
        raw = packet(6)
        struct.pack_into("<H", raw, 29, 287)
        struct.pack_into("<b", raw, 44, 7)
        struct.pack_into("<H", raw, 45, 11490)
        struct.pack_into("<f", raw, 31, .75)
        struct.pack_into("<f", raw, 39, .25)
        d = decode_packet(bytes(raw))
        self.assertEqual(d[3]["speed"], 287)
        self.assertEqual(d[3]["gear"], 7)
        self.assertEqual(d[3]["rpm"], 11490)
        self.assertAlmostEqual(d[3]["throttle"], .75)
        self.assertAlmostEqual(d[3]["brake"], .25)

    def test_malformed_headers_version_length_and_player_are_ignored(self):
        for raw in (b"", b"\x00"*29, bytes(packet(6))[:-1],
                    bytes(packet(6, uid=b"\x00"*8)),
                    bytes(packet(6, player=24))):
            with self.subTest(raw_len=len(raw)):
                self.assertIsNone(decode_packet(raw))
        sample = packet(6)
        sample[5] = 2
        self.assertIsNone(decode_packet(bytes(sample)))

    def test_lap_and_peloton_are_separate_verified_domains(self):
        raw = packet(2)
        struct.pack_into("<I", raw, 29, 93871)
        raw[61] = 4
        raw[62] = 6
        own = decode_packet(bytes(raw))[3]
        field = decode_packet(bytes(raw))[4]
        self.assertEqual(own["lap"], 6)
        self.assertEqual(own["lastlap"], 93871)
        self.assertEqual(own["position"], 4)
        self.assertEqual(field["laps"][0]["pos"], 4)

    def test_snapshot_is_immutable_copy_not_shared_live_dict(self):
        live = LiveAccumulator090()
        raw = packet(6)
        raw[59:63] = bytes([80,81,82,83])
        self.assertTrue(live.ingest(bytes(raw), now=10.0))
        one = live.snapshot(now=10.5)
        one.data["surface"][0] = 0
        self.assertEqual(live.snapshot(now=10.6).data["surface"][0], 80)

    def test_loss_of_signal_hides_all_stale_values(self):
        live = LiveAccumulator090()
        self.assertTrue(live.ingest(bytes(packet(6)), now=10.0))
        self.assertEqual(live.snapshot(10.1).status, "LIVE")
        stale = live.snapshot(12.1)
        self.assertNotEqual(stale.status, "LIVE")
        self.assertEqual(stale.data, {})
        self.assertEqual(stale.field, {})

    def test_new_session_and_player_reset_previous_state(self):
        live = LiveAccumulator090()
        self.assertTrue(live.ingest(bytes(packet(6)), 10))
        self.assertIn("speed", live.snapshot(10.2).data)
        self.assertTrue(live.ingest(bytes(packet(2, uid=b"ABCDEFGH")), 11))
        new = live.snapshot(11.1)
        self.assertEqual(new.generation, 2)
        self.assertNotIn("speed", new.data)
        self.assertIn("lap", new.data)
        live.invalidate()
        self.assertIsNone(live.snapshot(11.2).session_uid)
        self.assertEqual(live.snapshot(11.2).data, {})

    def test_field_freshness_removes_unverified_values(self):
        live = LiveAccumulator090()
        self.assertTrue(live.ingest(bytes(packet(2)), 1.0))
        self.assertTrue(live.ingest(bytes(packet(6)), 4.0))
        new = live.snapshot(4.01)
        self.assertNotIn("laps", new.field)
        self.assertIn("speed", new.data)


class FakeSocket:
    def __init__(self):
        self.items = queue.Queue()
        self.bound = None
        self.closed = False
    def bind(self, addr):
        self.bound = addr
    def settimeout(self, seconds):
        self.timeout = seconds
    def recvfrom(self, size):
        if self.closed:
            raise OSError("closed")
        try:
            return self.items.get(timeout=.01), ("127.0.0.1", 20777)
        except queue.Empty:
            raise socket.timeout()
    def close(self):
        self.closed = True


class LiveReceiverTests(unittest.TestCase):
    def test_explicit_start_and_single_owner_prevent_duplicate_udp(self):
        one, two = FakeSocket(), FakeSocket()
        live = LiveTelemetryService090(socket_factory=lambda: one)
        second = LiveTelemetryService090(socket_factory=lambda: two)
        self.assertIsNone(one.bound)  # import/construct never binds
        try:
            live.start()
            self.assertEqual(one.bound, ("0.0.0.0", 20777))
            with self.assertRaises(RuntimeError):
                second.start()
            with self.assertRaises(RuntimeError):
                live.start()
        finally:
            live.close()
            second.close()
        self.assertFalse(two.bound)

    def test_receiver_publishes_last_verified_packet_without_tk(self):
        fake = FakeSocket()
        live = LiveTelemetryService090(socket_factory=lambda: fake)
        try:
            live.start()
            raw = packet(6)
            struct.pack_into("<H", raw, 29, 301)
            fake.items.put(bytes(raw))
            for _ in range(50):
                snap = live.latest()
                if snap.status == "LIVE":
                    break
                time.sleep(.01)
            self.assertEqual(snap.status, "LIVE")
            self.assertEqual(snap.data["speed"], 301)
            self.assertEqual(snap.player_car_index, 0)
            live.invalidate()
            self.assertEqual(live.latest().data, {})
        finally:
            live.close()


if __name__ == "__main__":
    unittest.main()
