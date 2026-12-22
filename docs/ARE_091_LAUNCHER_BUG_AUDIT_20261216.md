> **Historical snapshot — reviewed 22.12.2026.** The dated design/QA evidence below is retained for traceability. It is not the current release status or installation procedure. [Current documentation index](README.md) · [Current release status](PROJECT_STATUS.md).

# Launcher 1.8.2 → maintenance: BUGARE #14 / #37 / #39 / #51

**16.12.2026.** Scope of ARE 0.9.1 maintenance **and, if Launcher binary/source changes are shipped, a separately versioned Launcher release**. This document records actual source audit; it does **not** certify existing 1.8.2 binaries or publish anything.

## Status per existing GitHub issue

| Issue | Verified current source state | Action / acceptance |
| --- | --- | --- |
| [#14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14) intermittent console | `client/update_center.py:run_gh` **already** passes Windows `CREATE_NO_WINDOW` for gh subprocess. `client/manager.py:shortcut` uses PowerShell without flags; this can flash **when user repairs shortcut** but cannot alone prove startup console flash. | This PR makes shortcut subprocess hidden. Keep #14 OPEN until process-level tracing on Windows of 1.8.2 startup, automatic update, manual update, shortcut repair and worker launch. |
| [#37](https://github.com/OldDubcev/AI-Race-Engineer/issues/37) icon and VERSIONINFO | `ci/build_windows_launcher_182.py` explicitly injects `--version-file` (product, file version, original filename) and builds on a `legacy_command()` already containing `--icon` via generated ARE ICO. Real Explorer cache/overlay/taskbar and actual resources on extracted EXE **not user-verified**. | No speculative change to the ICO or signed payload. Check actual built binary VERSIONINFO/icon at Windows QA; retain OPEN until Explorer/Properties acceptance. |
| [#39](https://github.com/OldDubcev/AI-Race-Engineer/issues/39) legacy manager upgrade | `client/launcher_host.py:_repair_legacy_manager` recognizes source manager < 1.8.0, explicitly asks, uses built-in trust root equality, Ed25519 validate, `update_worker.apply` and rechecks new manager; `tests/test_launcher_legacy_migration.py` covers decline, bad trust root, signed path with mock. Actual 1.7 installed → 1.8.2 frozen EXE → 0.9.1 verified upgrade/rollback is NOT fully reproduced. | Preserve signed trust/fail-closed and existing Data; do separate side-by-side Windows install QA. Keep OPEN, no automatic self-update or version-file rewriting. |
| [#51](https://github.com/OldDubcev/AI-Race-Engineer/issues/51) desktop shortcut after manually installing new Launcher | `manager.shortcut()` pointed to running `sys.executable` in frozen mode (correct direction) but did not set `IconLocation`, did not read back target, nor hide PowerShell console. Old extracted-folder links may remain stale until user chooses **«Восстановить ярлык»**. | This PR explicitly points to current frozen EXE, checks target exists, sets working directory and EXE icon, verifies saved target, hides PowerShell console. Test recovery after manual folder move on real Windows; do not mutate existing shortcuts automatically without consent. |

## Implemented in maintenance source (not released)

- `client/manager.py:shortcut()`: uses **currently executing** frozen Launcher EXE as the shortcut target, rather than guessing a path/version; PowerShell passes paths only through environment variables, not pasted shell strings.
- `.lnk` explicitly receives `IconLocation = '<exe>,0'` and `WorkingDirectory` as the EXE parent. Checks target presence before write and reads back saved target; failure surfaces to existing GUI error handler.
- Uses PowerShell `-WindowStyle Hidden` plus Windows `CREATE_NO_WINDOW`; no windowless flag or shell injection on non-Windows. Existing GitHub CLI hidden creationflags remain unchanged.
- New isolated tests `tests/test_091_launcher_shortcut_recovery.py` mock PowerShell and real Desktop, verify target/icon/working dir/hidden flags and gh console suppression. No real shortcut is written on Linux, no user Data changes.

## Remaining release gates

- [ ] Final Linux and Windows tests PASS on PR head; Windows frozen build smoke and Launcher upgrade tests included.
- [ ] Squash merge + post-merge `main` CI PASS.
- [ ] Verify **real** installed launcher 1.8.2 on Windows 11: startup check, `gh`, worker and shortcut to locate any console process, not guess the source.
- [ ] Verify real EXE `FileDescription`, ProductName, FileVersion, icon in Explorer/Properties/Taskbar and inspect `.lnk` TargetPath/WorkingDirectory/IconLocation before/after moving extracted Launcher.
- [ ] Simulate existing legacy manager v1.7→new verified Launcher with signed bundle/transactional backup and rollback, keeping profiles and recordings SHA unchanged.
- [ ] Any changed Launcher frozen EXE receives its own version **after** CI, packaging and acceptance; do not replace `launcher-v1.8.2` in-place. ARE 0.9.1 and Launcher are independently versioned.
- [ ] Owner accepts real Windows release; close only proven fixed issues.

Current 0.9.1 release tracker: [#117](https://github.com/OldDubcev/AI-Race-Engineer/issues/117).