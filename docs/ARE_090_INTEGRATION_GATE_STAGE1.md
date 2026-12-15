# ARE 0.9.0 — release integration candidate, stage 1

**Date:** 13 December 2026  
**Branch:** `integration/are-090-release-candidate`  
**Status:** WIP, *not* merged into `main`, *not* v0.9.0 production.

## Which changes are combined?

GitHub compare checks before creating this branch:

- `feature/are-090-image-assets` is **114 commits ahead of main** and already includes the original analytics #52/#53, phase-one audit #54, modular UI #55, integration #56, AppShell #57, overview #58, worker #59, ProfileStore guard #61, seven-card dashboard #63/#64 and separate image assets #66. These are a cumulative **stack of ancestors**, not independent features needing repeated merging.
- CI cost guard **#62 is independent** of the UI stack. It changes `.github/workflows/tests.yml` and documentation. The integration candidate copies the entire workflow file **from #62**, leaving the image-stack README/ROADMAP/release-plan text intact and adding these release-specific integration notes instead of reverting approved design.
- After copying #62, added `tests/test_090_release_integration.py` with real `ProfileStore` + bounded `ReplayOverviewWorker` tests using *only* `TemporaryDirectory` and fake Replay snapshots. Does not read the user's REAL `Data/` nor write any installed data.

**Non-conflicting code paths do not guarantee runtime compatibility.** The new seven integration tests explicitly test ProfileStore registration and cross-profile denial, active writer exclusion, real worker -> measured model -> presentation, access revocation and workflow gate configuration.

## Known technical blocking issues

1. **User-accepted visual design (frozen) vs actual features**: the screenshot is a DEMO. Do not populate missing pit, opponent, tire, sector or distance-aligned telemetry with guesses. Real-data wiring into `app/race.py` remains unimplemented; `ReplayAccessGuard` must be connected to the active recording state with reliable thread-safe callback. The queued race worker currently rechecks profile ownership before load but cannot eliminate file path TOCTOU by itself.
2. **Version/EXE packaging mismatch**: `app/version.json` still declares current production 0.8.x and `ci/build_windows_exe.py` / `ci/build_windows_launcher.py` deliberately gate 0.8.x builds. Full Windows smoke from workflow proves **old production packaging**, NOT a distributable ARE 0.9.0. Need separate versioned 0.9 packager and shared assets bundle/Explorer/taskbar icon verification before release.
3. **CI budget blocked**: user-provided account billing shows `$12.00 used / $12.00 included`; no paid overage. Until reset / user-approved budget, Linux/Windows GitHub Actions cannot provide a valid PASS. Local Windows unittest results are valid only for the specific tested commit.
4. **Stack PR #52–59/#61/#63/#64/#66**: do not merge sequentially without combined candidate test, security review, ABI/API comparison and compatibility with future 0.9 packager. Stage 1 candidate intentionally doesn't touch production.
5. **Architecture audit phase one (#54)** is not completion of the full architecture audit (#34). Performance baselines are synthetic and not proof of actual PS5 telemetry performance.
6. **CI cost-saving change (#62)** defers the expensive EXE job to manual `workflow_dispatch` or a non-draft PR, and cancels superseded runs. Before any release, explicitly run both unit jobs and the packaged-EXE job on the combined head. Its current EXE builds still target the 0.8.x compatibility gate, so 0.9 package-specific acceptance is separate.

## User-accepted checks and current next run

- User's prior Windows 11 `feature/are-090-image-assets` head (before this stage): `Ran 333 tests in 20.747s; OK (skipped=2)` — **331 passed, 2 skipped**. This is not a CI PASS for the combined branch.
- **New local integration gate on this branch**:

```powershell
git fetch origin
git switch --detach origin/integration/are-090-release-candidate
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_090_release_integration.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- Expected suite count is **340 tests** if the 7 new tests are discovered in full. Treat the *actual* Windows output as authoritative; don't claim success in advance.
- Additional future checks: real Windows source-run Replay with test-owned record; 0.9 frozen EXE build with dedicated version manifest and asset inclusion; visually verify branding at 100/125/150% DPI; GitHub Actions Linux/Windows and Windows packaged smoke once quota renews; security/TOCTOU and smoke at integration head; explicit user deployment acceptance.

**No release tag, no installation action, no update to `main`, no Launcher 1.8.1 replacement.**
