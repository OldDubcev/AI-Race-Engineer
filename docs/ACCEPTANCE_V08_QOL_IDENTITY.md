# Combined Windows acceptance — next feature-batched v0.8.x

**Status:** real-user acceptance in progress for ARE 0.8.4 / Launcher 1.8.1. A01 confirmed PASS on 12 December 2026; all other user checks remain untested unless separately recorded. Mark not applicable/unavailable separately; never count untested as FAIL.

## Prerequisites and preservation
- Back up `%LOCALAPPDATA%/AI Race Engineer/Data`, keep laptop installation, export a full representative profile ZIP and record original UUID.
- Keep existing v0.8.3 installed as rollback baseline and use a **test profile/recording** for destructive trials.
- Source: PS5 / F1 25 on same LAN; at least one full real session recording containing completed laps and, if available, Flashback.
- Acceptance record must say installed Race Control / Launcher binary / manager versions, Windows version, date, CI run, profile test identity (do not upload personal UUID) and test result per case.

## A. LIVE / UDP health — FEAT-007
- [x] A01 — With PS5 off/no UDP, status says waiting, not connected. **PASS (12.12.2026, Windows 11 / ARE 0.8.4 / Launcher EXE 1.8.1):** user confirmed PS5 was off or F1 25 was not launched; ARE screenshot displayed «НЕТ СИГНАЛА» and «ОЖИДАНИЕ UDP». No connection falsely indicated.
- [ ] A02 — With packets incoming, source LIVE, last-valid-packet age and rolling Hz are plausible and stable.
- [ ] A03 — Disconnect network or stop game, wait beyond timeout: status becomes stale/lost; reconnect restores without restart.
- [ ] A04 — Open Replay while network input exists: source is REPLAY and not falsely LIVE.
- [ ] A05 — Malformed/unknown UDP, high rate or clock jump do not freeze UI or spam console/log.

## B. Last completed lap — FEAT-006
- [ ] B01 — Before any complete lap, explicit «Нет данных».
- [ ] B02 — After finishing lap, time and verified available quantities correspond to source data.
- [ ] B03 — Replay seek before/after completed lap boundary changes summary correctly; rewinding restores previous completed lap.
- [ ] B04 — Flashback, incomplete/invalid laps and missing packets yield correct/unknown values, never fabricated estimates.
- [ ] B05 — No strategy panel or recording arithmetic regressions.

## C. Replay bookmarks — FEAT-005
- [ ] C01 — Create two distinct markers in an existing recording, label and accurately seek to each.
- [ ] C02 — Rename/delete, restart app and reopen: list remains accurate.
- [ ] C03 — Import/export/copy profile: markers follow the correct recording and do not appear in another profile.
- [ ] C04 — Flashback-cleansed timeline and rewinds do not shift marker to cancelled history.
- [ ] C05 — Missing/damaged marker metadata is nonfatal and original SQLite is unchanged.

## D. Library cards — FEAT-008
- [ ] D01 — Shows correct verified session type, circuit, date, completed laps and recording status.
- [ ] D02 — Missing metadata explicitly «Неизвестно»; never assumes filename means Race or Practice.
- [ ] D03 — Large library and imported/legacy recordings scroll/open without blocking.
- [ ] D04 — Original Replay launch/export/delete and profile isolation unaffected.

## E. Feedback — BUG-012 / FEAT-003 / FEAT-004
- [ ] E01 — No gh.exe or console windows flash during automatic update check, manual check or Issue submission.
- [ ] E02 — Win+Shift+S then Ctrl+V inserts a **bitmap** without first saving to disk; preview/delete/replace works.
- [ ] E03 — Clipboard **text** Ctrl+V RU/EN and Ctrl+A RU/EN still work, including selection replacement.
- [ ] E04 — Screenshot persists with REPORT queue after restart offline and can be removed before submit.
- [ ] E05 — Preview shows exact report/diagnostic/images to be sent; explicit permission required, no background upload.
- [ ] E06 — Private screenshot destination and access verified from an authorized account; failed transfer is not called successful.
- [ ] E07 — Compact diagnosis has relevant exception/event/UDP/Replay context, <=100 KiB text, no full SQLite, raw telemetry, passwords, real UUID or personal paths.
- [ ] E08 — Offline queue survives; retry does not create duplicate Issue; local receipt and permanent BUG triage remain correct.

## F. Interface and identity — FEAT-009 / FEAT-010
- [ ] F01 — Familiar main tabs, panel placements and all controls unchanged functionally; subtle premium/friendly appearance approved.
- [ ] F02 — At tested 100%, 125%, 150% Windows scaling, no clipped text/buttons, readable contrast and keyboard focus.
- [ ] F03 — Original logo and wordmark coherent in Race Control, Launcher, desktop shortcut and running window.
- [ ] F04 — Multi-size ICO renders clearly in 16/32/48/256 px contexts without halo.

## G. Launcher / packaging — FEAT-001 if included
- [ ] G01 — App/manager/binary version distinction and source signature verified; install only by explicit confirmation.
- [ ] G02 — EXE updates without installed Python/BAT/CMD; staging and binary provenance independently verified.
- [ ] G03 — Simulated killed update, antivirus lock or interrupted download recovers to previous working binary; no profile damage.
- [ ] G04 — Archived version launch, rollback, private data isolation and no-internet startup still work.
- [ ] G05 — Existing desktop shortcut points to the correct new Launcher EXE and intended icon after update.
- [ ] G06 — If self-update intentionally deferred, note as *not included*, not PASS, and confirm safe manual upgrade instructions.

## H. Broad regression — existing accepted functionality
- [ ] H01 — Imported laptop profile preserves UUID/pilot/engineer, recording library and Replay.
- [ ] H02 — LIVE telemetry values (tyres/fuel/ERS/peloton) unchanged versus source.
- [ ] H03 — Replay seek speeds, controls, Flashback, import/export and large ZIP remain functional and responsive.
- [ ] H04 — Offline launcher, historical version and test-profile rollback preserve real Data.
- [ ] H05 — GitHub Issue/report identifiers and permanent BUG registry consistent; no auto-upload.
- [ ] H06 — CI source tests on Ubuntu/Windows and Windows packaged smoke all PASS, signed release + checksums verified.

## Result reporting
For each ID record **PASS / FAIL / UNTESTED / NOT APPLICABLE**, observed result, build version, reproducibility steps and BUG code where needed. Confirmed defects receive a permanent central BUG-NNN; an unverified edge case is not silently marked fixed. New requirements get FEAT-NNN and own Issue.

**Historical baselines are never erased:** v0.7.3 11/11, v0.7.4 6/6, v0.8.1 16/16, follow-up v0.8.1/v0.8.2 8/8, v0.8.3 BUG-014 4/4 PASS. This new checklist has no accepted tests yet.
