# REPLAY STUDIO — performance baseline (phase 3, 15 December 2026)

**Scope:** the only user-facing recording player is **REPLAY STUDIO**. The benchmark targets the **active G3 pipeline**, not the legacy `app/replay.py` snapshot loader alone.

## Verified AS-IS code path

```mermaid
flowchart LR
  A["Authorized completed SQLite"] --> B["ReplayPacketCursor090 (read-only)"]
  B --> C["FlashbackCleaner090 (RAW reference index)"]
  C --> D["Replay index cache (MISS/HIT/INVALID)"]
  D --> E["Replay Studio timeline + bounded seek"]
  B --> F["Replay traces (<=96 samples/viewport)"]
```

Source modules: `app/replay_stream_090.py`, `app/replay_flashback_090.py`, `app/replay_index_cache_090.py`, `app/replay_traces_090.py`. The legacy `app/replay.py` is a separate historical path; optimize it only after proving current UI actually calls it.

## New isolated measurement tool

Run from the repo root (Python 3.11):

```bash
python benchmarks/benchmark_replay_studio_090.py --packets 2000 --repeats 5
python benchmarks/benchmark_replay_studio_090.py --packets 6000 --repeats 7 --no-flashback
python -m unittest discover -s tests -p test_replay_studio_benchmark_090.py -v
```

**Safety:** the tool never opens arbitrary source paths or `%LOCALAPPDATA%`. It creates a new `TemporaryDirectory`, a synthetic SQLite `packets` table and a `snapshots` table. The simulator constructs valid 2026 F1 packets with an optional, explicit FLBK rewind and verifies that SHA-256 of the SQLite source is unchanged after reading. It uses a fake profile id and an authorization predicate that accepts only that exact temporary path. No UDP port, Tk window, user profile, or real race file is accessed.

The JSON report includes cold clean-index **MISS** duration and Python allocation peak, repeated cached **HIT** median/p95, repeated capture-time `seek` median/p95 and read of <=128 RAW packets median/p95; cache correctness and Flashback counts are asserted. All timings measure functions **on the host machine that executes the script**. These are baseline probes, not CI pass/fail speed thresholds.

## Known limitations and next stages

1. Cold index MISS is one sample. Real cold-cache latency, process RSS, disk behavior and startup still need independent repeated measurements.
2. Capture-time `seek` does not cover the UI's **game-time** seek, plot redraw or event decoding; do **not** claim UI responsiveness on the basis of this benchmark.
3. Synthetic packets have far less variability than actual long Bahrain races, multiple Flashbacks and restart epochs. Do **not** use these data to claim improvements on an actual PS5 capture.
4. The cache can already avoid rescans on **HIT**. Investigate whether genuine slow opens originate from index building on MISS, trace sampling, UI frame work or rendering; do not replace the existing cache without evidence.
5. Long-run performance measurements must compare identical fixture, OS, Python version, storage state and recorded medians/p95; performance regressions should be reviewed before adding any time-based CI threshold.
6. Any future optimization must keep profile authorization, read-only source, strict RAW validation, Flashback chronology, cache invalidation and graceful fail-closed behavior.

## Acceptance of this PR

- [ ] Synthetic G3 benchmark completes and emits truthful metrics.
- [ ] Unit tests cover valid 2026 packets, FLBK timeline, cache HIT, read-only SHA unchanged and bounds.
- [x] Draft CI [#701](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49640320558) succeeded on Linux and Windows (including new regression tests).
- [ ] Non-draft packaged Windows smoke and final latest-head checks PASS before merge.
- [ ] No changes to runtime, packaged EXE, SQLite schema or existing recordings.
- [ ] README updated with the benchmark entrypoint.

See [architecture initiative #34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34), [Replay Studio backlog #87](https://github.com/OldDubcev/AI-Race-Engineer/issues/87), [Flashback/cache #90](https://github.com/OldDubcev/AI-Race-Engineer/issues/90).
