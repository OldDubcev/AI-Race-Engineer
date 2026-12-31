"""Opt-in host-owned UDP receiver for ARE 0.9.

No UI, storage or game access on import. Exactly one receiver within this
Python process; binding the port is explicit start(), never a section effect.
A bounded single-snapshot read replaces unbounded packet queues. Recorder,
profiles, live strategy and source switching are NOT yet connected.
"""
import socket
import threading
import time

from live_protocol_090 import LiveAccumulator090, is_recordable_raw_packet


class LiveTelemetryService090:
    _ownership_lock = threading.Lock()
    _owner = None

    def __init__(self, *, host="0.0.0.0", port=20777, socket_factory=None,
                 on_valid_packet=None, on_receiver_stopped=None):
        if not isinstance(host, str) or not host:
            raise ValueError("Invalid bind host")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Invalid UDP port")
        if on_valid_packet is not None and not callable(on_valid_packet):
            raise TypeError("on_valid_packet must be a callable")
        if on_receiver_stopped is not None and not callable(on_receiver_stopped):
            raise TypeError("on_receiver_stopped must be callable")
        self.on_valid_packet = on_valid_packet
        self.last_packet_accepted = False
        self.last_confirmed_setup_change = False
        self.on_receiver_stopped = on_receiver_stopped
        self.host, self.port = host, port
        self._factory = socket_factory or (
            lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        self._state_lock = threading.Lock()
        self._accumulator = LiveAccumulator090()
        self._stop = threading.Event()
        self._thread = None
        self._sock = None
        self._error = None

    def start(self):
        if self._thread is not None:
            raise RuntimeError("LIVE receiver already started")
        cls = type(self)
        with cls._ownership_lock:
            if cls._owner is not None:
                raise RuntimeError("LIVE UDP port already owned by this process")
            cls._owner = self
        try:
            sock = self._factory()
            sock.bind((self.host, self.port))
            sock.settimeout(0.2)
            self._sock = sock
            self._stop.clear()
            self._thread = threading.Thread(
                target=self._loop, name="ARE-090-LIVE-UDP", daemon=True)
            self._thread.start()
        except BaseException:
            if self._sock:
                self._sock.close()
            self._sock = None
            with cls._ownership_lock:
                if cls._owner is self:
                    cls._owner = None
            raise

    def _loop(self):
        try:
            while not self._stop.is_set():
                try:
                    packet, _sender = self._sock.recvfrom(65535)
                except socket.timeout:
                    continue
                except OSError as exc:
                    if not self._stop.is_set():
                        self._error = str(exc)
                    break
                # A validated packet enters both the memory accumulator and
                # the optional original Archive, on this SAME writer thread.
                try:
                    with self._state_lock:
                        accepted = self._accumulator.ingest(
                            packet, time.monotonic())
                    # Dashboard only consumes known telemetry packet types,
                    # but original Replay needs valid FLBK/SCAR event packets
                    # in RAW capture even when no display values change.
                    self.last_packet_accepted=accepted
                    self.last_confirmed_setup_change=self._accumulator.last_confirmed_setup_change
                    if (accepted or is_recordable_raw_packet(packet)):
                        if self.on_valid_packet is not None:
                            self.on_valid_packet(packet, time.monotonic())
                except Exception as exc:
                    self._error = f"Recording/telemetry failure: {exc}"
                    with self._state_lock:
                        self._accumulator.invalidate()
                    self._stop.set()
                    break
        finally:
            # sqlite3 connections are thread-bound by default. Flush/close
            # the original replay.Archive from the SAME thread that wrote it,
            # before close() on Tk thread joins and releases receiver owner.
            if self.on_receiver_stopped is not None:
                try:
                    self.on_receiver_stopped()
                except Exception as exc:
                    self._error = f"Recording shutdown failure: {exc}"
                    self._stop.set()

    def latest(self):
        """Deep-copy current bounded snapshot; safe on Tk thread."""
        with self._state_lock:
            return self._accumulator.snapshot(time.monotonic())

    def invalidate(self):
        """For future profile/source lifecycle; never perform on Tk worker."""
        with self._state_lock:
            self._accumulator.invalidate()

    @property
    def error(self):
        return self._error

    def close(self):
        self._stop.set()
        if self._sock:
            self._sock.close()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=1.5)
            if self._thread.is_alive():
                raise RuntimeError("LIVE receiver did not stop safely")
        self._thread = None
        self._sock = None
        with self._state_lock:
            self._accumulator.invalidate()
        cls = type(self)
        with cls._ownership_lock:
            if cls._owner is self:
                cls._owner = None
