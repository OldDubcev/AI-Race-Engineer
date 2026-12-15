"""Synthetic-only benchmark of the CURRENT REPLAY STUDIO (G3) data path.

No user paths, files, UDP sockets, Tk windows or installed profiles are opened.
Each benchmark creates an independent disposable SQLite archive and cache.
This is *not* a performance threshold or a proof of Windows/PS5 speed.
Usage: python benchmarks/benchmark_replay_studio_090.py --packets 2000 --repeats 5
"""
import argparse
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import statistics
import struct
import sys
import tempfile
import time
import tracemalloc
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from replay_index_cache_090 import load_clean_index_cached_090
from replay_stream_090 import ReplayPacketCursor090

PROFILE = "synthetic-benchmark-owner"
UID = b"BENCHUID"


def make_packet(game_seconds, *, flashback_target=None):
    """Construct valid 2026 F1 RAW packet sizes, like isolated G3 unit fixtures."""
    event = flashback_target is not None
    raw = bytearray(45 if event else 1448)
    struct.pack_into("<H", raw, 0, 2026)
    raw[5] = 1
    raw[6] = 3 if event else 6
    raw[7:15] = UID
    struct.pack_into("<fII", raw, 15, float(game_seconds), 4, 4)
    raw[27] = 4
    if event:
        raw[29:33] = b"FLBK"
        struct.pack_into("<If", raw, 33, 0, float(flashback_target))
    return bytes(raw)


def make_archive(path, packets, *, flashback):
    """Write only a caller-provided new path under TemporaryDirectory."""
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE snapshots(t REAL, state TEXT)")
        db.execute("CREATE TABLE packets(t REAL, b BLOB)")
        rewound = 0.0
        pivot = packets // 2
        rows = []
        for i in range(packets):
            game = i * 0.05 - rewound
            target = None
            if flashback and i == pivot:
                target = max(0.0, game - 1.0)
            raw = make_packet(game, flashback_target=target)
            rows.append((i * 0.05, zlib.compress(raw, 1)))
            if target is not None:
                # Begin confirmed post-FLBK branch at the target.
                rewound += 1.0
            if len(rows) == 500:
                db.executemany("INSERT INTO packets(t,b) VALUES (?,?)", rows)
                rows.clear()
        if rows:
            db.executemany("INSERT INTO packets(t,b) VALUES (?,?)", rows)
        db.commit()


def timed(operation):
    start = time.perf_counter()
    result = operation()
    return result, (time.perf_counter() - start) * 1000


def summary(samples):
    if not samples:
        raise ValueError("At least one sample is required")
    values = sorted(float(s) for s in samples)
    return {
        "samples": len(values),
        "median_ms": round(statistics.median(values), 3),
        "p95_ms": round(values[math.ceil(0.95 * len(values)) - 1], 3),
    }


def run_baseline(packets=2000, repeats=5, *, flashback=True):
    if type(packets) is not int or not 200 <= packets <= 30000:
        raise ValueError("packets must be an integer in [200, 30000]")
    if type(repeats) is not int or not 1 <= repeats <= 15:
        raise ValueError("repeats must be an integer in [1, 15]")
    if type(flashback) is not bool:
        raise ValueError("flashback must be boolean")

    with tempfile.TemporaryDirectory(prefix="are-studio-benchmark-") as root_str:
        root = Path(root_str)
        path = root / "synthetic.sqlite"
        cache = root / "cache"
        make_archive(path, packets, flashback=flashback)
        before = hashlib.sha256(path.read_bytes()).digest()
        authorize = lambda p, file: p == PROFILE and file == path
        def open_index():
            with ReplayPacketCursor090(
                    path, profile_id=PROFILE, authorize=authorize) as cursor:
                return load_clean_index_cached_090(
                    path, profile_id=PROFILE, authorize=authorize,
                    cursor=cursor, cache_root=cache)

        tracemalloc.start()
        try:
            (first, first_status), miss_ms = timed(open_index)
            _, miss_peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        if first_status != "MISS":
            raise AssertionError("Fresh synthetic cache must MISS")
        if flashback and first.flashback_count != 1:
            raise AssertionError("Synthetic Flashback was not identified")
        hit_samples = []
        for _ in range(repeats):
            (hit, status), elapsed = timed(open_index)
            if status != "HIT" or len(hit.references) != len(first.references):
                raise AssertionError("Cache HIT changed verified references")
            hit_samples.append(elapsed)

        seeks = []
        batches = []
        with ReplayPacketCursor090(
                path, profile_id=PROFILE, authorize=authorize) as cursor:
            duration = cursor.duration_seconds
            for _ in range(repeats):
                for proportion in (0.1, 0.5, 0.9):
                    _, elapsed = timed(lambda: cursor.seek(duration * proportion))
                    seeks.append(elapsed)
                    result, elapsed = timed(lambda: cursor.next_batch(128))
                    if not result:
                        raise AssertionError("Synthetic seek yielded no packets")
                    batches.append(elapsed)
        after = hashlib.sha256(path.read_bytes()).digest()
        if before != after:
            raise AssertionError("Replay source mutated during benchmark")

        return {
            "schema": "are-replay-studio-baseline-v1",
            "source": "temporary-synthetic-only",
            "packets": packets,
            "repeats": repeats,
            "synthetic_flashback": flashback,
            "flashback_count": first.flashback_count,
            "clean_references": len(first.references),
            "sqlite_bytes": path.stat().st_size,
            "source_sha256_unchanged": True,
            "measurements": {
                "clean_index_cold_miss_ms": round(miss_ms, 3),
                "cold_miss_python_peak_kib": round(miss_peak / 1024, 1),
                "clean_index_cache_hit": summary(hit_samples),
                "capture_seek": summary(seeks),
                "read_128_raw_packets": summary(batches),
            },
            "limitations": [
                "Synthetic F1 packets; not a physical PS5 or real driver archive",
                "Cold MISS is one observation, not median/p95",
                "Python tracemalloc excludes native/process RSS and Tk rendering",
                "Capture-time seek is not G3 game-time seek or UI latency",
                "Machine, disk cache and OS influence absolute timings",
                "No speedup claimed without before/after equivalent measurements",
            ],
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packets", type=int, default=2000)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--no-flashback", action="store_true")
    args = parser.parse_args(argv)
    print(json.dumps(
        run_baseline(args.packets, args.repeats, flashback=not args.no_flashback),
        ensure_ascii=False, indent=2, sort_keys=True,
    ))


if __name__ == "__main__":
    main()
