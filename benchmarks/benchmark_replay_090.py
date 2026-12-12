"""Reproducible, synthetic-only Replay baseline for FEAT-011.

Never open, glob, copy or alter user Data. All SQLite files are created inside
TemporaryDirectory. This script reports measurements, not optimization claims.
Usage: python benchmarks/benchmark_replay_090.py --frames 2000 --recordings 3
"""
import argparse
import contextlib
import json
import pathlib
import sqlite3
import sys
import tempfile
import time
import tracemalloc

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
from replay import library, load, recording_info


def make_fixture(path, frames):
    """Build a throwaway recording with the existing snapshots table shape."""
    with contextlib.closing(sqlite3.connect(path)) as db, db:
        db.execute("create table snapshots(t real, state text)")
        db.execute("create table packets(t real, b blob)")
        # Batch to avoid benchmark fixture generation dominating the operation.
        batch = []
        for i in range(frames):
            data = {"data": {"lap": i // 100 + 1,
                             "lastlap": 90000 if i % 100 == 0 else 0},
                    "idx": 0, "field": {"names": {"0": "Synthetic Pilot"}}}
            batch.append((i / 10.0, json.dumps(data, separators=(",", ":"))))
            if len(batch) == 1000:
                db.executemany("insert into snapshots(t,state) values (?,?)", batch)
                batch.clear()
        if batch:
            db.executemany("insert into snapshots(t,state) values (?,?)", batch)


def measure(operation):
    """Report one duration and a Python peak allocation (not process RSS)."""
    tracemalloc.start()
    start = time.perf_counter()
    try:
        result = operation()
        elapsed = (time.perf_counter() - start) * 1000.0
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return result, {"elapsed_ms": round(elapsed, 3),
                    "python_peak_kib": round(peak / 1024, 1)}


def run_baseline(frames=2000, recordings=3):
    """Benchmark only disposable fixture data. Return JSON-serializable facts."""
    if type(frames) is not int or not 1 <= frames <= 100_000:
        raise ValueError("frames must be an integer in [1, 100000]")
    if type(recordings) is not int or not 1 <= recordings <= 10:
        raise ValueError("recordings must be an integer in [1, 10]")
    with tempfile.TemporaryDirectory(prefix="are-replay-bench-") as tmp:
        root = pathlib.Path(tmp)
        paths = []
        for n in range(recordings):
            path = root / ("synthetic-%02d.sqlite" % n)
            make_fixture(path, frames)
            paths.append(path)
        # A first-pass baseline; no repeated samples or claims about
        # statistical confidence. Repeat manually on target Windows hardware.
        cards, library_metrics = measure(lambda: library(root))
        detail, info_metrics = measure(lambda: recording_info(paths[0]))
        rows, load_metrics = measure(lambda: load(paths[0], clean=False))
        return {
            "schema": "are-replay-baseline-v1",
            "source": "synthetic-only",
            "frames_per_recording": frames,
            "recordings": recordings,
            "sqlite_bytes_total": sum(p.stat().st_size for p in paths),
            "listed_recordings": len(cards),
            "recording_info_frames": detail["frames"],
            "loaded_snapshots": len(rows),
            "measurements": {"library": library_metrics,
                             "recording_info": info_metrics,
                             "load_raw_snapshots": load_metrics},
            "limitations": [
                "One cold/warm-uncontrolled sample: not a performance regression gate",
                "python_peak_kib is tracemalloc peak, not total process RSS",
                "Synthetic snapshots, not PS5 UDP, 760 MB ZIP or Flashback playback",
                "No speedup claimed without before/after on identical Windows fixture",
            ],
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=2000)
    parser.add_argument("--recordings", type=int, default=3)
    args = parser.parse_args(argv)
    print(json.dumps(run_baseline(args.frames, args.recordings),
                     ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
