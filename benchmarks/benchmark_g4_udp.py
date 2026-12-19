"""Bounded synthetic F1 UDP receiver/sink timing; never touches user Data.

Run: python benchmarks/benchmark_g4_udp.py --frames 500 --sink-delay-ms 2
It measures the RECEIVER callback path, not actual LAN packet loss, true
SQLite write latency, full process RSS, or Windows GUI responsiveness.
"""
import argparse
import json
import math
from pathlib import Path
import queue
import socket
import struct
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from live_service_090 import LiveTelemetryService090


def synthetic_packet(speed=250):
    raw = bytearray(1448)
    raw[:2] = b"\xea\x07"
    raw[5] = 1
    raw[6] = 6
    struct.pack_into("<Q", raw, 7, 0x12345678)
    raw[27] = 0
    struct.pack_into("<H", raw, 29, speed)
    return bytes(raw)


class BoundedSocket:
    def __init__(self, capacity):
        self.q = queue.Queue(maxsize=capacity)
        self.closed = False

    def bind(self, address):
        self.bound = address

    def settimeout(self, seconds):
        self.timeout = seconds

    def recvfrom(self, size):
        if self.closed:
            raise OSError("closed")
        try:
            return self.q.get(timeout=.01), ("127.0.0.1", 20777)
        except queue.Empty:
            raise socket.timeout()

    def close(self):
        self.closed = True


def percentile(values, percentage):
    if not values:
        return None
    sorted_values = sorted(values)
    index = max(0, math.ceil(percentage * len(sorted_values)) - 1)
    return round(sorted_values[index] * 1000, 3)


def run_benchmark(*, frames=500, sink_delay_ms=0, capacity=2048,
                  timeout_seconds=15):
    if not isinstance(frames, int) or isinstance(frames, bool) or not 1 <= frames <= 3000:
        raise ValueError("frames must be 1..3000")
    if (not isinstance(sink_delay_ms, (int, float)) or isinstance(sink_delay_ms, bool)
            or not math.isfinite(sink_delay_ms) or not 0 <= sink_delay_ms <= 20):
        raise ValueError("sink delay must be between 0 and 20 ms")
    if not isinstance(capacity, int) or isinstance(capacity, bool) or not 1 <= capacity <= 4096:
        raise ValueError("bounded queue capacity must be 1..4096")
    if not 1 <= timeout_seconds <= 60:
        raise ValueError("invalid timeout")
    fake = BoundedSocket(capacity)
    durations = []
    callback_threads = set()
    finished = threading.Event()
    processed = 0

    def writer(packet, received_at):
        nonlocal processed
        start = time.perf_counter()
        if sink_delay_ms:
            time.sleep(sink_delay_ms / 1000)
        durations.append(time.perf_counter() - start)
        callback_threads.add(threading.current_thread().name)
        processed += 1

    service = LiveTelemetryService090(
        host="127.0.0.1", socket_factory=lambda: fake,
        on_valid_packet=writer, on_receiver_stopped=finished.set)
    enqueued = 0
    start = time.perf_counter()
    service.start()
    try:
        frame = synthetic_packet()
        for _ in range(frames):
            try:
                fake.q.put_nowait(frame)
                enqueued += 1
            except queue.Full:
                pass
        deadline = time.monotonic() + timeout_seconds
        while processed < enqueued and time.monotonic() < deadline:
            if service.error is not None:
                break
            time.sleep(.005)
        elapsed = time.perf_counter() - start
        failed = service.error
    finally:
        service.close()
    if failed:
        raise RuntimeError(f"UDP receiver failed: {failed}")
    if processed != enqueued:
        raise RuntimeError(f"Benchmark timeout: processed {processed}/{enqueued}")
    return {
        "schema": "ARE-G4-synthetic-udp-v1",
        "frames_offered": frames,
        "frames_enqueued": enqueued,
        "frames_dropped_by_synthetic_bounded_queue": frames - enqueued,
        "callbacks_completed": processed,
        "elapsed_seconds": round(elapsed, 4),
        "callbacks_per_second": round(processed / elapsed, 2) if elapsed else None,
        "callback_ms_p50": percentile(durations, .50),
        "callback_ms_p95": percentile(durations, .95),
        "callback_ms_p99": percentile(durations, .99),
        "sink_delay_ms": sink_delay_ms,
        "synthetic_capacity": capacity,
        "single_receiver_thread": len(callback_threads) == 1,
        "shutdown_callback_called": finished.is_set(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=500)
    parser.add_argument("--sink-delay-ms", type=float, default=0)
    parser.add_argument("--capacity", type=int, default=2048)
    options = parser.parse_args()
    print(json.dumps(run_benchmark(frames=options.frames,
                                   sink_delay_ms=options.sink_delay_ms,
                                   capacity=options.capacity), sort_keys=True))


if __name__ == "__main__":
    main()
