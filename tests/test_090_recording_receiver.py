"""Single-socket receiver -> optional original ProfileStore recorder contract."""
from pathlib import Path
import socket
import sys
import threading
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
sys.path.insert(0,str(ROOT/"ci"))
from live_service_090 import LiveTelemetryService090
from simulate_f1_udp_090 import make_packets


class FakeSocket:
    def __init__(self, packets):
        self.packets=list(packets)
        self.closed=False
    def bind(self, addr):
        self.bound=addr
    def settimeout(self, value):
        pass
    def recvfrom(self, max_size):
        if self.closed:
            raise OSError("closed")
        if self.packets:
            return self.packets.pop(0),("127.0.0.1",12345)
        time.sleep(0.005)
        raise socket.timeout
    def close(self):
        self.closed=True


class SingleReceiverTests(unittest.TestCase):
    def test_only_valid_packets_reach_single_recording_callback(self):
        received=[]
        received_event=threading.Event()
        packet=make_packets(2.0)[0]
        sock=FakeSocket([b"noise",packet])
        def record(b, now):
            received.append((b,now))
            received_event.set()
        service=LiveTelemetryService090(
            host="127.0.0.1",port=20777,socket_factory=lambda:sock,
            on_valid_packet=record)
        try:
            service.start()
            self.assertTrue(received_event.wait(2))
            self.assertEqual(len(received),1)
            self.assertEqual(received[0][0],packet)
            self.assertEqual(service.latest().status,"LIVE")
        finally:
            service.close()
        self.assertTrue(sock.closed)

    def test_recording_exception_stops_receiver_and_sets_error(self):
        event=threading.Event()
        packet=make_packets(2.0)[0]
        sock=FakeSocket([packet,packet])
        def faulty(_packet,_now):
            event.set()
            raise OSError("cannot write SQLite")
        service=LiveTelemetryService090(
            host="127.0.0.1",port=20777,socket_factory=lambda:sock,
            on_valid_packet=faulty)
        try:
            service.start()
            self.assertTrue(event.wait(2))
            for _ in range(50):
                if service.error:
                    break
                time.sleep(0.01)
            self.assertIn("cannot write SQLite",service.error)
            self.assertTrue(service._stop.is_set())
            self.assertEqual(len(sock.packets),1)
        finally:
            service.close()

    def test_second_udp_owner_cannot_open_another_receiver(self):
        one=LiveTelemetryService090(
            host="127.0.0.1",socket_factory=lambda:FakeSocket([]))
        two=LiveTelemetryService090(
            host="127.0.0.1",socket_factory=lambda:FakeSocket([]))
        try:
            one.start()
            with self.assertRaisesRegex(RuntimeError,"already owned"):
                two.start()
        finally:
            one.close()
        two.start()
        two.close()

    def test_preview_default_has_no_storage_callback(self):
        service=LiveTelemetryService090()
        self.assertIsNone(service.on_valid_packet)
        with self.assertRaises(TypeError):
            LiveTelemetryService090(on_valid_packet="fake")


if __name__=="__main__":
    unittest.main()
