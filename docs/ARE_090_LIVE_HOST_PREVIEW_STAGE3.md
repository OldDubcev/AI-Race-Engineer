# ARE 0.9.0 — opt-in LIVE PS5 preview host (stage 3 of P0 #74)

**Base:** [PR #77](https://github.com/OldDubcev/AI-Race-Engineer/pull/77), user Windows **8 tests OK, full 397 tests in 28.317s OK (skipped=2)** (395 pass).  
**Candidate:** `feature/are-090-live-host-preview`; this new branch is **not yet locally tested**. Source-run validation preview, **not installed v0.9.0 and not release approval**.

## Goal

Exercise the actual **one UDP 20777 receiver + independent Race Control and Peloton Tk screens**, using the real PS5/F1 25 telemetry output, without touching saved recordings, profiles, signed 0.8.4 files or the running Launcher.

`ci/preview_live_090.py` is the first actual LIVE v0.9 source entrypoint. On explicit `--listen` it creates `AppShell090` (approved styling/PNG) and `LiveScreens090` (separate feature modules), starts exactly one `LiveTelemetryService090` receiver and presents real, validated `LiveSnapshot090` values to Race Control and Peloton. Status changes between UDP waiting, valid LIVE with packet rate, signal lost and receiver failure. The UI refreshes on Tk main thread, never the network thread. Shutdown stops the timer and receiver; no ProfileStore/Archive/SQLite opened or imported by this preview.

## Windows operator instructions

1. **Close ARE 0.8.4 and any other F1 UDP listener**, including old Replay/live preview. Make sure no game recording or data migration is running.
2. In your project directory switch to `feature/are-090-live-host-preview` and run the 6 new targeted tests then the full suite.
3. Only when ready to test the PS5: configure F1 25 UDP format **2026 / 20777**, and target your Windows PC IP in the same LAN. **Use your normal game telemetry setup and verify the actual packet settings**, since 2026 season-pack layouts may differ from default.
4. Launch the explicit standalone read-only preview:
```powershell
git fetch origin
git switch --detach origin/feature/are-090-live-host-preview
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_090_live_preview_host.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe ci\preview_live_090.py --listen
```
5. Select **Race Control** and **Пелотон**. While driving, inspect speed/gear/RPM, tyres, position, competitor list, packet count. Stop the console session or disable UDP for 2+ seconds; status should become "сигнал потерян", and stale values must disappear.
6. Close the preview before restarting installed 0.8.4. If port 20777 is busy, the preview should reject startup; do not bypass by opening a second recorder.

Optional loopback-only experiment: `--listen --bind 127.0.0.1`; this deliberately cannot hear PS5 LAN packets.

## Tests and scope

`tests/test_090_live_preview_host.py` adds **6 tests** using a FakeService and actual Tk UI (no real socket bind or personal recordings) for opt-in gating, no profile/storage imports, proper lifecycle, status changes, double-start denial and independent Race Control/Peloton navigation. Predicted discovered total **403** (previous 397 + 6), actual Windows output authoritative. No PASS claimed on this new branch.

**Still open for release:** ownership-aware recorder, live profile switching, actual engineer `strategy.analyse` and damage/engine projection, LIVE↔Replay in **one installed application**, true PS5/game acceptance with screenshots and disconnect/reconnect, no file-write race, 0.9 EXE packaging/PNG/ICO, Launcher integration, DPI/CI and explicit release approval. No code change to historic signed `app/race.py`, `app/replay.py` or `app/version.json`; `main` and installed ARE 0.8.4 / Launcher 1.8.1 unchanged.
