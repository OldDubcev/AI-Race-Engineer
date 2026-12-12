# User acceptance — AI Race Engineer (ARE) 0.8.4 / AI Race Launcher EXE 1.8.1

**Status: user report received 12 December 2026. Project delivery 2026.12.12.1 / ARE 0.8.4 / AI Race Launcher EXE 1.8.1. Final submitted outcomes: PASS 23, FAIL 5, N/A 15, UNTESTED 0.** These are user selections, not independently reproduced QA. N/A means test was not performed, unavailable or out of scope, not PASS.

## Prerequisites and preservation
- Back up `%LOCALAPPDATA%/AI Race Engineer/Data`, keep laptop installation, export a full representative profile ZIP and record original UUID.
- Keep existing v0.8.3 installed as rollback baseline and use a **test profile/recording** for destructive trials.
- Source: PS5 / F1 25 on same LAN; at least one full real session recording containing completed laps and, if available, Flashback.
- Acceptance record must say installed Race Control / Launcher binary / manager versions, Windows version, date, CI run, profile test identity (do not upload personal UUID) and test result per case.

## A. LIVE / UDP health — FEAT-007
- [ ] A01 — With PS5 off/no UDP, status says waiting, not connected. **USER: NA**.
- [ ] A02 — With packets incoming, source LIVE, last-valid-packet age and rolling Hz are plausible and stable. **USER: NA**.
- [ ] A03 — Disconnect network or stop game, wait beyond timeout: status becomes stale/lost; reconnect restores without restart. **USER: NA**.
- [ ] A04 — Open Replay while network input exists: source is REPLAY and not falsely LIVE. **USER: NA**.
- [ ] A05 — Malformed/unknown UDP, high rate or clock jump do not freeze UI or spam console/log. **USER: NA**.

## B. Last completed lap — FEAT-006
- [x] B01 — Before any complete lap, explicit «Нет данных». **USER: PASS**.
- [x] B02 — After finishing lap, time and verified available quantities correspond to source data. **USER: PASS**.
- [x] B03 — Replay seek before/after completed lap boundary changes summary correctly; rewinding restores previous completed lap. **USER: PASS**.
- [x] B04 — Flashback, incomplete/invalid laps and missing packets yield correct/unknown values, never fabricated estimates. **USER: PASS**.
- [x] B05 — No strategy panel or recording arithmetic regressions. **USER: PASS**.

## C. Replay bookmarks — FEAT-005
- [ ] C01 — Create two distinct markers in an existing recording, label and accurately seek to each. **USER: NA**.
- [ ] C02 — Rename/delete, restart app and reopen: list remains accurate. **USER: NA**.
- [ ] C03 — Import/export/copy profile: markers follow the correct recording and do not appear in another profile. **USER: NA**.
- [ ] C04 — Flashback-cleansed timeline and rewinds do not shift marker to cancelled history. **USER: NA**.
- [ ] C05 — Missing/damaged marker metadata is nonfatal and original SQLite is unchanged. **USER: NA**.

## D. Library cards — FEAT-008
- [ ] D01 — Shows correct verified session type, circuit, date, completed laps and recording status. **USER: NA**.
- [ ] D02 — Missing metadata explicitly «Неизвестно»; never assumes filename means Race or Practice. **USER: NA**.
- [ ] D03 — Large library and imported/legacy recordings scroll/open without blocking. **USER: NA**.
- [x] D04 — Original Replay launch/export/delete and profile isolation unaffected. **USER: PASS**.

## E. Feedback — BUG-012 / FEAT-003 / FEAT-004
- [ ] E01 — No gh.exe or console windows flash during automatic update check, manual check or Issue submission. **USER: FAIL**.
- [x] E02 — Win+Shift+S then Ctrl+V inserts a **bitmap** without first saving to disk; preview/delete/replace works. **USER: PASS**.
- [x] E03 — Clipboard **text** Ctrl+V RU/EN and Ctrl+A RU/EN still work, including selection replacement. **USER: PASS**.
- [x] E04 — Screenshot persists with REPORT queue after restart offline and can be removed before submit. **USER: PASS**.
- [x] E05 — Preview shows exact report/diagnostic/images to be sent; explicit permission required, no background upload. **USER: PASS**.
- [x] E06 — Private screenshot destination and access verified from an authorized account; failed transfer is not called successful. **USER: PASS**.
- [x] E07 — Compact diagnosis has relevant exception/event/UDP/Replay context, <=100 KiB text, no full SQLite, raw telemetry, passwords, real UUID or personal paths. **USER: PASS**.
- [x] E08 — Offline queue survives; retry does not create duplicate Issue; local receipt and permanent BUG triage remain correct. **USER: PASS**.

## F. Interface and identity — FEAT-009 / FEAT-010
- [x] F01 — Familiar main tabs, panel placements and all controls unchanged functionally; subtle premium/friendly appearance approved. **USER: PASS**.
- [x] F02 — At tested 100%, 125%, 150% Windows scaling, no clipped text/buttons, readable contrast and keyboard focus. **USER: PASS**.
- [ ] F03 — Original logo and wordmark coherent in Race Control, Launcher, desktop shortcut and running window. **USER: FAIL**.
- [ ] F04 — Multi-size ICO renders clearly in 16/32/48/256 px contexts without halo. **USER: FAIL**.

## G. Launcher / packaging — FEAT-001 if included
- [x] G01 — App/manager/binary version distinction and source signature verified; install only by explicit confirmation. **USER: PASS**.
- [ ] G02 — EXE updates without installed Python/BAT/CMD; staging and binary provenance independently verified. **USER: FAIL**.
- [ ] G03 — Simulated killed update, antivirus lock or interrupted download recovers to previous working binary; no profile damage. **USER: NA**.
- [ ] G04 — Archived version launch, rollback, private data isolation and no-internet startup still work. **USER: NA**.
- [ ] G05 — Existing desktop shortcut points to the correct new Launcher EXE and intended icon after update. **USER: FAIL**.
- [x] G06 — If self-update intentionally deferred, note as *not included*, not PASS, and confirm safe manual upgrade instructions. **USER: PASS**.

## H. Broad regression — existing accepted functionality
- [x] H01 — Imported laptop profile preserves UUID/pilot/engineer, recording library and Replay. **USER: PASS**.
- [x] H02 — LIVE telemetry values (tyres/fuel/ERS/peloton) unchanged versus source. **USER: PASS**.
- [x] H03 — Replay seek speeds, controls, Flashback, import/export and large ZIP remain functional and responsive. **USER: PASS**.
- [x] H04 — Offline launcher, historical version and test-profile rollback preserve real Data. **USER: PASS**.
- [x] H05 — GitHub Issue/report identifiers and permanent BUG registry consistent; no auto-upload. **USER: PASS**.
- [x] H06 — CI source tests on Ubuntu/Windows and Windows packaged smoke all PASS, signed release + checksums verified. **USER: PASS**.

## User's submitted acceptance report — 12 December 2026

| Section | PASS | FAIL | N/A | Summary |
|---|---:|---:|---:|---|
| A LIVE/UDP | 0 | 0 | 5 | No LIVE checks performed in this batch |
| B Completed lap | 5 | 0 | 0 | All user-reported PASS |
| C Replay bookmarks | 0 | 0 | 5 | Screenshot confirmed panel exists in 0.8.4; user explicitly declined feature as unnecessary, future removal tracked by FEAT-013 #44 |
| D Library | 1 | 0 | 3 | Operations passed, metadata untested |
| E Feedback | 7 | 1 | 0 | E01 FAIL: console window still appears (#14) |
| F Interface | 2 | 2 | 0 | F03/F04 FAIL: logo and icon QA (#30/#37) |
| G Launcher | 2 | 2 | 2 | G02 FAIL is known excluded binary self-update (#23); G05 FAIL new shortcut (#37) |
| H Regressions | 6 | 0 | 0 | All user-reported PASS |

**Previous independent observation:** A01 had been marked PASS based on a user screenshot and an explicit prior message confirming PS5 was switched off or F1 25 had not started. The consolidated report later selects A01 N/A. Keep historical A01 evidence in this note, but preserve N/A as the user's final submitted result pending reconciliation; do not silently override.

**Comments from user (verbatim):** «Раздел C - нет функции закладок, чё за галлюцинация? Такого и в требованиях не было»; «E1 - командная строка так же открывается». The repository actually includes FEAT-005 #25 (bookmarks), app/bookmarks.py, and a visible-widget definition inside app/race.py; user cannot find feature. Do not equate implementation in source with successful display in their running UI.

**Known scope:** G02 binary EXE self-update remains intentionally deferred (#23), so FAIL in user form is retained, but is not a regression against the shipped scope. G03/G04 were N/A and therefore not demonstrated by this report.

**Follow-up clarification (12.12.2026):** screenshot confirmed the Replay bookmark panel in ARE 0.8.4. User explicitly stated that bookmarks are unnecessary and requested their removal from a later app version. C01–C05 remain N/A by user choice; no further bookmark acceptance required. Future non-destructive removal: [FEAT-013 #44](https://github.com/OldDubcev/AI-Race-Engineer/issues/44). Original submitted comment above retained as a historical verbatim quote.

## Result reporting
For each ID record **PASS / FAIL / UNTESTED / NOT APPLICABLE**, observed result, build version, reproducibility steps and BUG code where needed. Confirmed defects receive a permanent central BUG-NNN; an unverified edge case is not silently marked fixed. New requirements get FEAT-NNN and own Issue.

**Historical baselines are never erased:** v0.7.3 11/11, v0.7.4 6/6, v0.8.1 16/16, follow-up v0.8.1/v0.8.2 8/8, v0.8.3 BUG-014 4/4 PASS. This checklist has the user-reported statuses recorded above; do not conflate CI PASS with untested real-world cases.
