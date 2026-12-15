# ARE 0.9.0 — LIVE telemetry domain core, stage 1 / P0 #74

**Date:** 13 December 2026  
**Base:** [PR #75](https://github.com/OldDubcev/AI-Race-Engineer/pull/75), user-confirmed Windows test `379 tests in 25.247 s / OK (skipped=2)` (377 pass).  
**Current branch:** `feature/are-090-live-telemetry-core`, pending local Windows regression.  
**Status:** architecture/in-memory UDP foundation, **not an integrated new Race Control yet**.

## Why this stage is necessary

Production ARE 0.8.4 still contains operational UDP 20777 listener, F1 telemetry decoding, car state/tyres, peloton, `strategy.analyse`, session recording, Flashback and profile ownership in signed `app/race.py`. The user discovered that ARE 0.9.0's approved modular AppShell and offline Replay do not yet render **any LIVE content**. This is a P0 release blocker [#74](https://github.com/OldDubcev/AI-Race-Engineer/issues/74). We must NOT package a Replay-only successor.

## Source-independent modules

- `app/live_protocol_090.py`: pure F1 25 2026 packet validator and decoder, reproducing the deployed verified offsets for packets 1 (session), 2 (lap/peloton), 4 (participant names), 6 (car telemetry), 7 (car status/tyres), 10 (car damage). Invalid/malformed packets are ignored; new session UID or player car index **clears previous fields**. `LiveAccumulator090` retains only bounded latest fields, tracks freshness via existing `qol.PacketHealth`, exposes copied `LiveSnapshot090` data with explicit source health and generation; after UDP loss or per-field TTL, stale car data and peloton must not remain as current. Does not read/write profiles or recordings, import Tk, or open a socket.
- `app/live_service_090.py`: explicitly opt-in `LiveTelemetryService090.start()` binds **one** UDP 20777 listener per Python process. A background receiver thread parses packets under a lock, and the GUI host may pull `latest()` copy on its own thread; no Tk calls from network receiver. Bound memory: last verified state rather than growing event queues. `invalidate()` clears data; `close()` stops receiver and releases ownership. Crucial: constructing or importing service does **not** bind port or start recording.
- `tests/test_090_live_telemetry_core.py`: 10 unit/integration tests using entirely synthetic F1-shaped packet bytes and fake socket (no actual port bind, personal data or SQLite). Checks signed old `race.py` hash unchanged, valid vehicle fields, packet rejection, peloton/lap separation, defensive copy, loss-of-signal clearing, session reset, per-field freshness, explicit single-owner UDP and successful fake-socket receiver -> snapshot.

## Architecture / safety contract

Every future Race Control, Peloton, Tyres and Engineer feature will subscribe to the **same host-owned** `LiveTelemetryService090` snapshot. Features MUST NOT bind their own sockets, register active recordings, mutate profile identity, or run Tk updates from the receiver thread. New screens attach through the now Windows-tested `SectionRegistry090` and independent factories. The actual live recorder and writer predicates are still to be integrated; there is intentionally **no persistent write at all** in this stage. No claim that strategy, engine damage or live UDP was physically verified on the user's PS5.

**Safety caveats before real game:** this stage does not yet validate the incoming UDP sender IP, restrict UDP to a configured PS5, implement epoch cross-process locking, or bind profile ownership to recording; do not activate alongside ARE 0.8.4 because it already owns UDP port 20777. The 2026 UDP offsets are the same as legacy 0.8.4; complete game-side F1 25 packet verification must be performed on the user's actual Windows/PS5 link before release.

## Local Windows verification

```powershell
git fetch origin
git switch --detach origin/feature/are-090-live-telemetry-core
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_090_live_telemetry_core.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Expected **10 focused, 389 total** (previous 379 + 10) if fully discovered. These counts are NOT PASS before user test; actual output authoritative. No real network traffic in these commands.

## Remaining required gates

1. Host composition: one UDP source / central profile/recording and source lifecycle; no second listener or writing to unowned files.
2. Independent LIVE Race Control, Peloton, Tyres, State/Engineer screens with verified consumer models. No placeholder-only release.
3. Full end-to-end physical Windows 11 + F1 25 UDP on the same local network; join/exit session, disconnect/reconnect, profile change, recording ownership, Replay switch, strategy correctness.
4. Dedicated 0.9 EXE, frozen resources/Explorer and shortcut icon, 100/125/150% DPI, compatibility with existing Launcher, full Linux/Windows/packaged CI after quota renewal, user release permission.

Current `app/race.py`, `app/replay.py`, `app/version.json` remain byte-identical to their signed 0.8.4 baseline; current Launcher 1.8.1 and installed app untouched. User-approved visual design remains frozen.
