

### Windows real F1 25 A/B comparison acceptance — PASS (13 Dec 2026)
User ran target test `test_090_measured_lap_selector.py`: **`Ran 8 tests in 0.256s; OK`**. Full Windows 11 local suite: **`Ran 372 tests in 27.187s; OK (skipped=2)`** (370 passed, 2 skipped, zero failures/errors). User supplied a real screenshot of the separate **0.9.0-dev · ОФЛАЙН REPLAY** dashboard with 28 measured laps, best **1:33.492**, and functional native Combobox selectors for measured **lap A #5 = 1:34.125**, **lap B #27 = 1:34.740**. UI displays **`Круги 5 / 27: 0.615 с · круг A быстрее`**, matching 94.740 − 94.125 = +0.615 seconds. Proven manual Windows acceptance: measured-only A/B selector, correct sign and text, no fabricated sectors. This is **source-run offline replay, not live race or distributable EXE**. All styling remains frozen, no changes to signed 0.8.4 / Launcher 1.8.1. Next blockers: production lifecycle / secure active-writer policy, 0.9 EXE packaging and launcher compatibility, DPI and hosted CI. Release authorization still separate.

# ARE 0.9.0 — verified two-lap selector, FEAT-014 UI

**Date:** 13 December 2026  
**Base:** [PR #72](https://github.com/OldDubcev/AI-Race-Engineer/pull/72), **364 tests / OK (skipped=2)** on user's Windows 11 with real completed F1 25 Replay: **28 measured laps, best 1:33.492**.  
**Branch:** `feature/are-090-measured-lap-selector`  
**Status:** implementation ready for Windows testing, **not approved or released**.

## Scope and implementation

User accepted the existing visual layout for ARE 0.9. This change only fills in the previously non-interactive **«Сравнение кругов»** card without changing typography, assets, sidebar, logo, panel positions, Replay loading or production `app/race.py`.

- `app/ui/lap_pair_selection_090.py`: a **pure no-I/O** measured-lap selection/compare helper. Allowed options are exactly the `read_overview()`-verified in-memory chart points from `build_overview()`, in increasing lap order; no invented times or arbitrary lap inputs. For distinct valid `A/B`, the reported delta is **B minus A**; negative means B faster, positive A faster, zero a tie; precision in milliseconds.
- `app/ui/dashboard_090.py`: when an actual Replay model has 2+ measured laps and no already supplied comparison, render two `ttk.Combobox(state='readonly')` controls **«Круг A»** and **«Круг B»**, with measured lap number and time. On user selection, recalculate and display verified in-memory comparison immediately. Do **not** call Replay loader, SQLite, ProfileStore, Tk worker or update any persistent state on every click.
- The previous precomputed comparison (e.g. demo and legacy test integration) remains displayed in its prior format. Missing/one-lap models still show neutral unavailable state.
- Clearing previous profiles/recordings remains the pre-existing owner/controller responsibility. Recreated `RaceDashboard090` widgets have their own distinct local dropdown state and do not inherit another pilot's selection.
- Only completed **whole-lap** time comparison. Sector/distance-aligned gas, brake, speed, tyre and F1 game context are **not** invented or advertised as supported.

## Tests

`tests/test_090_measured_lap_selector.py` has 8 tests: measured-only choices, actual time differences/sign, invalid/same/foreign lap blocking, invalid model fail-closed, model immutability, real Tk `ttk.Combobox` event updates, same-lap neutral feedback, unavailable-state honesty. Tests use synthetic in-memory fixtures, not user's saved F1 25 data.

Run after closing the old ARE/F1 25 if opening offline data:

```powershell
git fetch origin
git switch --detach origin/feature/are-090-measured-lap-selector
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_090_measured_lap_selector.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe ci\preview_owned_replay_090.py --offline --data-root "$env:LOCALAPPDATA\AI Race Engineer\Data"
```

**Expected discovery 372** (prior 364 + 8); actual test output is authoritative. Manually choose two real measured laps from the dropdown and verify the time difference / sign on Windows. Do not select preview while installed ARE or game is recording. GitHub Actions CI remains blocked by free-minute quota. Dedicated Windows 0.9 EXE, live host integration and Windows DPI acceptance remain release gates. No changes to v0.8.4 / Launcher 1.8.1 or signed `app/replay.py` / `app/version.json`.
