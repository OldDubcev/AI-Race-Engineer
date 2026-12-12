# FEAT-012 / VISUAL-FIX-02 — approved screenshot vs real Windows Tk UI

## Source of truth

User provided the approved Russian ARE 0.9.0 dashboard screenshot (1648×926 reference) and a side-by-side comparison against first Tk preview. The initial result had the right dark theme, but weak fidelity in typography, iconography, header, card geometry and graph display. **This reference is a visual layout target, not a source of genuine race telemetry.**

## Changes in second visual pass

- `app/ui/app_shell_090.py`: full-height 72-px product topbar, crisp geometric ARE logo, wordmark and version, **neutral source-status capsule** at right, left seven-item navigation with active-row styling.
- `app/ui/navigation_icons_090.py`: cohesive Canvas-based stroke icons, no font-dependent Unicode glyph substitutions; existing nav identifiers and screen-factory API unchanged.
- `app/ui/dashboard_090.py`: seven real cards in the same 8/4, 7/5, 4/4/4 grid hierarchy as the approved screenshot, restrained 1px separators, compact header typography, structured Replay comparison and selected-lap empty state, telemetry channel headings and honest blanks.
- Pace chart axes/tick labels computed **only from real completed laps**; adjacent measured laps are connected, gaps remain gaps. No speculative field pace, PIT, brake/gas/speed traces or tyre degradation lines.
- `tests/test_visual_fidelity_090.py`: real Tk icon/nav/status, empty cards, verified Replay model, factory compatibility and measured trace; `tests/test_approved_dashboard_090.py` continues to run.
- All changes are **opt-in**. No legacy `app/race.py`, installed app versions, launcher, profiles, Data/, releases or automatic migrations changed.

## Compatibility and release gates

1. **Test locally on Windows** with Python 3.11 in `.venv`:
   ```powershell
   git fetch origin
   git switch --detach origin/feature/are-090-visual-fidelity-pass2
   .\.venv\Scripts\python.exe -m unittest discover -s tests -p test_visual_fidelity_090.py -v
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   .\.venv\Scripts\python.exe ci\preview_dashboard_090.py
   ```
2. Compare screenshots at 1280×800 and 1366×768; inspect full seven-card grid, selected nav state, titlebar ARE icon, text readability, footer and resizing. Windows DPI 100/125/150% still needs **actual** validation.
3. Re-run local Windows build/EXE smoke after feature branch integration. Tk `iconphoto` affects the running window; **embedded Windows EXE icon and shortcuts are distinct and not accepted yet**.
4. Integration gate combines analytics #52/#53, architecture #54, UI #55, integration #56, shells #57–59, Replay ProfileStore guard #61 and this stacked visual PR. No merges to `main` while GitHub Actions' $12 included usage is exhausted.
5. The visually approved mock includes session/PIT/field pace/sector telemetry and dynamic controls which are **not implemented**. They remain empty or neutral until real verified source providers and UI interaction are shipped. Do not equate exact look with complete feature delivery.

## Acceptance state

**WIP / pending new user screenshot and local Windows test results.** No CI pass, GUI approval or production release claimed.

## Safe visual demo versus production data

Optional `ci/preview_dashboard_090.py --demo` generates **in-memory synthetic 56-lap data** and explicitly labels the entire running UI `ДЕМО · синтетические времена кругов`; the pace and comparison cards are marked `ДЕМО`. The real application never imports or reads this generator, and the default preview without `--demo` remains honest empty states. This mode is for visual resemblance assessment **only**, not functional replay/live validation. Neither saved races nor profiles are read or written. Test `test_demo_preview_is_clearly_isolated_from_real_replay` verifies source isolation and normal empty-state behavior.
