# ARE 0.9.0 — modular LIVE consumer screens / P0 #74 stage 2

**Base:** [PR #76](https://github.com/OldDubcev/AI-Race-Engineer/pull/76), user-confirmed `389 tests in 25.293s, OK (skipped=2)` (387 PASS). **Current branch has NOT been Windows-tested yet.**

## What this stage delivers

- `app/live_presenters_090.py`: pure, read-only view-model projection of the `LiveSnapshot090` from the singleton LIVE source. Exposes only validated field values from `LiveAccumulator090`, never fills gaps with invented data or historical snapshots. Speed, gear, RPM, position, lap, fuel, ERS, tyres, wear/temperatures and completed lap times have explicit type/range checks. The Peloton model accepts bounded sorted verified packet IDs, identity, position, gaps, tyres and time.
- `app/ui/live_screens_090.py`: independent `RaceControl090` and `Peloton090` Tk screens. Both are separate feature modules connected via `AppShell090.add_section(Section090(...))`; **no edits to central `app_shell_090.py` or to signed production `race.py`**. One `LiveScreens090` Tk refresh timer reads the same host service's `latest()` snapshot for whichever LIVE screen is mounted. No extra UDP bind, file I/O or background Tk calls. On stale/no connection, vehicle metrics display `—` and the Peloton tree is cleared; no fake LIVE indicator.
- `tests/test_090_live_consumer_screens.py`: **8 tests** with synthetic `LiveSnapshot090` models and actual Tk widget smoke for Race Control, Peloton, stale clearing, invalid metrics, field ordering and purely non-I/O presenter. Test fixtures never bind UDP, create profiles or access user's actual recorded races.
- Default seven approved screens and graphics stay unchanged; the new live sections opt in through registration. Existing Replay is not replaced.

## Deliberate limitations

This stage does **not** make installed ARE 0.9.0 run live. There is no production v0.9 entrypoint composing a real `LiveTelemetryService090` and the screens, or associating the active profile with session recording and writer/Replay exclusion. The current LIVE core does not yet include every legacy session field, the car's damage/engine projection, existing `strategy.analyse` or voice features. There is no physical F1 25/PS5 hardware test on this branch.

This prototype reuses approved existing PNG icons to allow dynamic registration. It does **not** implement a new procedural Tk icon. New dedicated PNG assets can be added later without changing the domain architecture.

## Operator local Windows verification

```powershell
git fetch origin
git switch --detach origin/feature/are-090-live-consumer-screens
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_090_live_consumer_screens.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**Expected:** eight targeted tests; total **397** (previous 389 + 8); actual test logs authoritative. Do not mark accepted until test PASS.

## Remaining release-blocking integration

1. Compose a single v0.9 host with UDP service, screen modules, profiles, recorder, and safe LIVE/REPLAY lifecycle (including cancellation on user switch).
2. Preserve full 0.8.4 vehicle-state, engineer analytical rules and peloton feature parity with verified packet semantics; avoid speculative values.
3. Full PS5 F1 25 same-network Windows LIVE test, disconnect/reconnect, profile switching and active recording exclusion; then v0.9 Windows EXE, Launcher, resources, DPI, hosted CI after quota renewal and explicit user approval.
4. Historical signed `app/race.py`, `app/replay.py`, `app/version.json` remain untouched; installed ARE 0.8.4 and Launcher 1.8.1 stay unchanged.

This is **stage 2 of #74**, not completion of LIVE parity.
