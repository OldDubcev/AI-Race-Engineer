"""Deterministic loopback UDP integration tests; no console or PS5 required."""
import socket
import struct
import sys
import threading
import time
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from live_service_090 import LiveTelemetryService090


def packet(*, uid=0x12345678, speed=285):
    """Minimal structurally valid F1 25 2026 car telemetry frame."""
    raw = bytearray(1448)
    raw[0:2] = b"\xea\x07"
    raw[5] = 1
    raw[6] = 6
    struct.pack_into("<Q", raw, 7, uid)
    raw[27] = 0
    struct.pack_into("<H", raw, 29, speed)
    return bytes(raw)


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class LoopbackUdp090Tests(unittest.TestCase):
    def test_real_socket_receives_and_rejects_malformed_frame(self):
        observed = []
        arrived = threading.Event()
        stopped = threading.Event()

        def callback(data, now):
            observed.append(data)
            arrived.set()

        service = LiveTelemetryService090(
            host="127.0.0.1", port=free_port(),
            on_valid_packet=callback, on_receiver_stopped=stopped.set)
        service.start()
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                sender.sendto(b"bad packet", ("127.0.0.1", service.port))
                sender.sendto(packet(), ("127.0.0.1", service.port))
            self.assertTrue(arrived.wait(3), "Valid loopback UDP packet was not received")
            self.assertEqual(observed, [packet()])
            snapshot = service.latest()
            self.assertEqual(snapshot.status, "LIVE")
            self.assertEqual(snapshot.data["speed"], 285)
            self.assertEqual(snapshot.player_car_index, 0)
            self.assertIsNone(service.error)
        finally:
            service.close()
        self.assertTrue(stopped.is_set(), "UDP worker shutdown callback missing")
        self.assertEqual(service.latest().data, {})

    def test_disconnect_stales_data_then_recovers_on_new_udp(self):
        arrived = threading.Event()
        service = LiveTelemetryService090(
            host="127.0.0.1", port=free_port(),
            on_valid_packet=lambda data, now: arrived.set())
        service.start()
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                sender.sendto(packet(speed=180), ("127.0.0.1", service.port))
                self.assertTrue(arrived.wait(3))
                self.assertEqual(service.latest().data["speed"], 180)

                # No packets for >2 seconds: old values must not remain LIVE.
                deadline = time.monotonic() + 4
                while service.latest().status == "LIVE" and time.monotonic() < deadline:
                    time.sleep(0.05)
                stale = service.latest()
                self.assertNotEqual(stale.status, "LIVE")
                self.assertEqual(stale.data, {})
                self.assertEqual(stale.field, {})

                arrived.clear()
                sender.sendto(packet(speed=310), ("127.0.0.1", service.port))
                self.assertTrue(arrived.wait(3))
                recovered = service.latest()
                self.assertEqual(recovered.status, "LIVE")
                self.assertEqual(recovered.data["speed"], 310)
                self.assertIsNone(service.error)
        finally:
            service.close()

    def test_single_receiver_owner_and_clean_restart(self):
        port = free_port()
        first = LiveTelemetryService090(host="127.0.0.1", port=port)
        second = LiveTelemetryService090(host="127.0.0.1", port=free_port())
        first.start()
        try:
            with self.assertRaisesRegex(RuntimeError, "already owned"):
                second.start()
        finally:
            first.close()
        second.start()
        second.close()
        self.assertIsNone(second.error)


if __name__ == "__main__":
    unittest.main()
