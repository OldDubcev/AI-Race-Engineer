# ARE 0.9.0 — F1 25 synthetic LIVE UDP test harness (stage 4)

**Base:** [PR #78](https://github.com/OldDubcev/AI-Race-Engineer/pull/78), user-confirmed `6 targeted tests OK, 403 full tests in 26.005s, OK (skipped=2)` (401 passed, 2 skipped).  
**Current:** `feature/are-090-simulated-udp`, **not yet locally Windows-tested**. This branch is a development tool, NOT real F1 telemetry, not a released 0.9 app.

## Problem it solves

You do not need to turn on your PS5 for every new UI iteration. This sender produces **synthetic F1 25 2026-format binary UDP packets** and tests the **actual `LiveTelemetryService090` UDP receiver + `LiveAccumulator090` + `LiveScreens090` + existing user-approved UI**, not a fake direct widget model. The same 2026 decoder consumes synthetic and real packets.

Generated IDs: Session packet **1**, Lap/Peloton **2**, Participants **4**, Car Telemetry **6**, Car Status **7**, Damage **10**. Values deliberately vary: speed, gear, RPM, throttle, brake, fuel, ERS, tyre wear, lap, position, participant names, gaps, tyre compound. All names are marked `SIM DRIVER XX`; 20 simulated participants. These numbers **are not measurements or game results**.

## Local Windows: two PowerShell windows

**Precondition:** close installed ARE 0.8.4 and any other tool using UDP port 20777. Close any actual F1 25 / PS5 UDP source to avoid mixing data. The simulator **only sends to `127.0.0.1:20777`**, never external devices; the preview accepts `--simulation` only with a **loopback-only listener**.

First run local unit and full regression:

```powershell
git fetch origin
git switch --detach origin/feature/are-090-simulated-udp
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_090_simulated_udp.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**PowerShell window 1** — start the actual app GUI, explicitly marked as simulation:

```powershell
.\.venv\Scripts\python.exe ci\preview_live_090.py --listen --bind 127.0.0.1 --simulation
```

**PowerShell window 2** — from the same project folder, start the UDP generator:

```powershell
.\.venv\Scripts\python.exe ci\simulate_f1_udp_090.py --simulate --seconds 120
```

You should see status `СИМУЛЯЦИЯ · F1 25 · UDP 20777 ... пак/с`. Both **Race Control** and **Пелотон** show real GUI updates sourced from **synthetic data**, explicitly labeled `СИМУЛЯЦИЯ` in the window, top/status/footer and view labels. The 20 participant names are `SIM DRIVER XX`.

The sender exits on its own after 120 seconds (default: 60 seconds, maximum 600). Press **Ctrl+C** in window 2 for an earlier stop. After stopping the sender, wait 2+ seconds to observe the **signal-lost state and blank stale telemetry**, then close the GUI window. To restart installed ARE 0.8.4, stop the 0.9 preview first.

Optional rate adjustment (cycles per second, each cycle sends 6 packet types): `--hz 10` default (max 30). For quick repeatable smoke: `--seconds 30 --hz 10`. No receiver accepts packets from the network in simulation mode.

## Safety and integration limits

- No `ProfileStore`, `Archive`, SQLite, `Data/` access, local file writes, game control, recorder start, external target IP or real Replay import.
- Generator requires `--simulate` explicitly, emits exclusively loopback packets, and has bounded duration/rate. Preview requires `--listen --simulation --bind 127.0.0.1`; its UI never labels synthetic measurements as actual game measurements.
- The UDP binary framing, timing and data freshness can be tested locally, but **simulator success is NOT proof that PS5 F1 25 real packets, real telemetry fields, game session lifecycle, or profile-bound recording work**. Physical real-game test remains a P0 #74 release gate.
- No edits to signed 0.8.4 `app/race.py`, `app/replay.py`, `app/version.json`; no deployed release, Launcher, `main`, user profile files or approved screen styling changed.
- `tests/test_090_simulated_udp.py` adds **8 tests** for binary packet shapes, decoder -> accumulator -> Peloton projection, bounded/labeled input, simulation-mode gating, loopback-only sends, no storage calls, real Tk synthetic state labels and signal loss. **Expected 411 total** on this new branch (403 + 8); actual test output is authoritative. **Do not mark PASS before Windows run.**

## Next release work

After confirming the simulation UI, move to real 0.9 LIVE host composition: profile-bound write-safe recorder, legitimate LIVE ↔ Replay mode ownership, car damage/engine and verified engineer analytics, physical PS5 test, then 0.9 EXE, Launcher, DPI and hosted CI. Do not mark the P0 LIVE parity blocker #74 complete on simulator-only results.
