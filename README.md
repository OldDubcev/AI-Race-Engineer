## v0.8.4 — active development branch (NOT RELEASED)

User-approved visual concept: **Option B — Precision Monogram, ARE**. Original source design is brand/are-monogram.svg. A pure-Python Windows ICO/PNG generator is in ci/generate_brand_assets.py and both frozen builders are configured to embed the icon. No claim of verified Windows Explorer appearance yet.

**New in draft branch, not user accepted:**
- FEAT-005 Replay bookmarks: sidecar-based create, seek, delete with no original SQLite edits. Profile ZIP portability and rename UI pending.
- FEAT-006 factual last completed lap: observed lap time and compound only; no invented fuel/wear/ERS. Precomputed Replay prefix index; incremental LIVE.
- FEAT-007 passive UDP freshness/rate from current validated packets; replay override.
- FEAT-008 selected-recording details: file date, frames, current recorded lap. Session type/circuit explicitly unknown until source metadata is confirmed.
- FEAT-009 gentle graphite/icy-blue theme, ARE title on existing Race Control shell.
- BUG-012 hidden GitHub CLI child console fix and initial FEAT-004 allowlisted diagnostic preview continue in this branch.

**Unresolved shipping gates:** FEAT-003 screenshot clipboard+private upload, FEAT-004 event diagnostics, FEAT-005 transfer, FEAT-001 frozen launcher binary upgrade or explicitly approved manual transition, Windows LIVE/Replay acceptance and signed release CI. Latest public-for-user private GitHub tag remains v0.8.3. Branch and draft PR are NOT a release.

Tracking: [release Issue #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31), [WIP PR #22](https://github.com/OldDubcev/AI-Race-Engineer/pull/22), [CI review PR #32](https://github.com/OldDubcev/AI-Race-Engineer/pull/32). The design mockups do not authorize voice, strategy predictor or re-layout.

---

## Next feature-batched release — WIP branch, NOT RELEASED

- BUG-012: hide Windows child GitHub CLI consoles for automatic update checks and bug-report issue submission. The update status remains visible in Launcher. Regression tests exercise Windows create-no-window flag; real Windows acceptance still pending.
- FEAT-004 (first functional slice): optional, previewable safe diagnostic summary (application version, Windows family/release, packaged/python runtime and timestamp). Strict allowlist; no SQLite, game packets, recordings, UUID, username or paths. Max 100 KiB diagnostic text, normally under 1 KiB. Only saved in REPORT and sent inside a private GitHub issue when the user has left the checkbox enabled and explicitly approves sending. Full event/exception/Replay context is still to be implemented; FEAT-004 not completed.
- FEAT-003 screenshot Ctrl+V and signed frozen Launcher binary updater still open; the next release will be feature-batched, not a BUG-only patch.
- All prior accepted Windows tests remain accepted. This branch is not merged/released; v0.8.3 stays user-distributed.

## v0.8.3 (published, user acceptance pending) — BUG-014 Ctrl+A Select All

- Main Windows PC acceptance: **v0.8.1 initially 11/16 PASS, now 16/16 after the 5 remaining checks**, additional v0.8.1/v0.8.2 **8/8 PASS**, no failed checklist items. Previously untested base items remain untested; BUG-013 Ctrl+V accepted on Windows.
- New **BUG-014** ([Issue #20](https://github.com/OldDubcev/AI-Race-Engineer/issues/20)): Ctrl+A does not select all text in the error report dialog. Fixed in candidate source using physical A key (works with RU/EN layouts) for all 3 fields; right-click “Выделить всё” uses same helper. User acceptance pending.
- BUG-012 (flashing gh.exe consoles) remains open; FEAT-003 screenshots Ctrl+V and FEAT-004 compact diagnostic bundle (max 100 KiB, no SQLite dumps) remain planned.

## v0.8.2 candidate — BUG-013 Windows clipboard text hotfix

- Windows main PC reported Ctrl+V fails to paste **ordinary text** into the Race Control bug-report form; recorded permanently as [BUG-013](https://github.com/OldDubcev/AI-Race-Engineer/issues/16).
- Tk report fields now handle physical Ctrl+V across Russian/English layouts, plus Shift+Insert and a right-click Paste action. Does not auto-capture screenshots, read files, or send clipboard contents.
- Clipboard image paste (Win+Shift+S then Ctrl+V) remains separate [FEAT-003](https://github.com/OldDubcev/AI-Race-Engineer/issues/15) and is **not implemented** by this text-only fix. BUG-012 black console flashes remain open. Real Windows acceptance pending.

## Frozen Launcher v1.7.0 — v0.8.1 released (Windows acceptance pending)

- Windows onedir **AI Race Launcher.exe** is now implemented and CI-built. Frozen host embeds its own Python runtime and trusted Ed25519 public key; the first install uses an authorized GitHub CLI to retrieve, authenticate and stage the signed application + manager source. No installed Python/BAT/CMD needed to run it.
- Existing signed Version Manager modules are dynamically loaded from LOCALAPPDATA, so their UI, update engine and current/archived version launch logic update **with signed source releases**; the host launches historical Python versions through its embedded runtime and maintains the existing isolated-data rules.
- This DOES NOT automatically replace the launcher **runtime EXE binary**. Host runtime upgrades will need a separately signed updater in a later 0.8.x patch, before the next binary change; never claim it has full binary self-update now.
- Auto-check runs after launcher startup, including quiet offline state. First use of private repository requires GitHub CLI authentication, which remains a documented limitation.
- The error reporter has a retryable offline queue plus explicit private GitHub Issues submission, and permanent BUG-NNN numbering on triage. No automatic transfer to ChatGPT conversation.

## v0.8.x Launcher & BUG backlog — v0.8.1 released; binary-runtime upgrade pending

- **FEAT-001:** Version Manager evolves into one Launcher with a launch button, historical versions, signed app + launcher updates and **automatic background update check at startup**. Existing manager already installs signed app *and its own Python modules*. A frozen launcher for the new main PC, self-update of launcher EXE and frozen historical runner still require safe implementation and Windows acceptance **within 0.8.x**; do not confuse the standalone v0.8.0 EXE with an updatable launcher.
- **FEAT-002:** Race Control gets **«Сообщить об ошибке»** with an offline JSON report queue under Data/feedback. Sending to private GitHub Issues is explicit and requires an authorized GitHub CLI account; no embedded token, automatic logs, UUIDs, packets or race recordings. Each report gets REPORT-...; the permanent BUG-NNN is assigned centrally at triage, recorded in BUG_REGISTER, PR and CHANGELOG. ChatGPT has no automatic push notifications from the app.
- Prior defect history BUG-003–006 is preserved. Accepted defects BUG-007–011 are registered; BUG-001/002 reserved until their descriptions can be recovered. See docs/BUG_REGISTER.md and docs/LAUNCHER_AND_FEEDBACK_V08.md.

## v0.8.0 — Race Control & first Windows EXE (released; user acceptance pending)

- Prior Windows user acceptance: **v0.7.3 11/11 PASS**, **v0.7.4 6/6 PASS**, no new defects. The large profile ZIP exported in **30 seconds** and measured **760 MB** (not a controlled speed benchmark).
- v0.8.0 **released:** adds a Race Control header and explicit UDP LIVE / Replay status. Existing calculations, profile ZIPs, recording ownership and telemetry packet decoding are retained.
- GitHub Actions **built and smoke-tested** a Windows 11 **portable onedir EXE** with PyInstaller, without console, BAT/CMD or installed Python. It is packaged as a separate GitHub Release ZIP; the source bundle remains Ed25519-signed for Version Manager.
- **EXE is not Authenticode-signed**, nor an installer or self-updating binary. Windows SmartScreen may show a prompt. A separate SHA-256 checksum verifies asset integrity, not publisher identity.
- Extract the *entire* ZIP and run AI Race Engineer.exe. Profiles and races live in the existing %LOCALAPPDATA%/AI Race Engineer/Data, not beside the EXE. The first launch on the user's main PC and actual two-PC import are still untested.

# AI Race Engineer

Offline-first personal race engineering software for Windows 11 / F1 25 with 2026 UDP telemetry, connected to a PS5 via the same LAN. Russian UI, offline analytics, signed GitHub Releases and per-user profiles planned.

## Verified status (12 December 2026)

- **Latest user-accepted app:** `v0.6.1` (user confirmed 5/5 profile-management checks); **latest signed release:** `v0.7.0` Profile Data & Migration (Windows user acceptance pending) — live telemetry, Replay, initial Strategy Intelligence, fixed participant names.
- **Version Manager:** signed automatic updates from this private GitHub repo, Windows user-tested.
- **v0.6.x accepted:** offline UUID profiles and individual engineers, owned new recordings, opt-in unassigned Legacy archive, dark UI shell, exact-name reversible deletion and engineer personality descriptions. True AI memory still does not exist.
- **v0.7.0 published:** non-destructive ownership of legacy SQLite and per-profile ZIP exports/imports (preserve/copy/merge). Windows user acceptance is **partially complete: 12/23 checks passed**, covering persistence, Legacy assignment and personal Replay. Export was not discoverable in the profile screen, blocking portability checks.
- **v0.7.1 released:** personal-profile ZIP export/import are next to each other in «Ваш гараж / Профили»; Replay retains Legacy-recording controls. Windows acceptance: 19/25 expanded checks passed; 6 not yet tested. User confirmed 700 MB export apparently freezes UI and duplicate copy names are confusing.
- **v0.7.2 released (Windows acceptance pending):** background ZIP transfer with responsive indeterminate progress and real stage messages; new copied pilots receive unique visible names; profile garage displays short UUID, creation/import/change dates and allows renaming labels without altering UUIDs. Format of exported ZIP remains `are-profile-v1`. User acceptance still required.
- **v1.0 goal:** fully offline and free local race engineer with personal memory, Russian voice, complete weekend support, strategy and coaching. Many components are not yet implemented and require real validation.

- **v0.7.3 released (Windows acceptance pending):** distinct editable profile title vs pilot name, ZIP format v2 carrying title (old v1 ZIPs still readable), shared nonblocking progress dialog for Replay load and Replay/Legacy ZIP operations. No historical AI memory or engineer dialogue log is implemented: exporter cannot include information not yet collected. Windows acceptance pending.

## Product documents

- [**Full Roadmap**](ROADMAP.md)
- [**Staged UI + Profiles release and regression plan**](docs/UI_PROFILES_ROLLOUT.md)
- [**v0.6.0 user acceptance checklist**](docs/PROFILE_ACCEPTANCE_V060.md)
- [**v0.6.1 deletion + engineer persona acceptance checklist**](docs/PROFILE_MANAGEMENT_V061.md)
- [**v0.7.0 profile data architecture**](docs/PROFILE_DATA_V070.md)
- [**v0.7.0 / proposed v0.7.1 acceptance checklist**](docs/PROFILE_ACCEPTANCE_V070.md)
- [**Profile & personal engineer design**](docs/PROFILE_ARCHITECTURE.md)
- [**Game context, career car development & future F1 compatibility**](docs/GAME_CONTEXT_AND_COMPATIBILITY.md)
- [**Setup Engineering — free-practice tuning and telemetry-guided A/B tests**](docs/SETUP_ENGINEERING.md)
- [Changelog](CHANGELOG.md)
- [Engineering status and rules](docs/PROJECT_STATUS.md)
- [Signed updater architecture (historical design notes)](docs/UPDATE_ARCHITECTURE.md)

## Data protection

Never commit pilot telemetry, SQLite race recordings, profiles, voice/memory data, credentials, signing keys or diagnostic dumps. Recordings and profile archives stay on the user's computer. A separate local backup is recommended before any data migration.

## Distribution

The private GitHub Releases pipeline signs app/manager bundles and Version Manager can install them through authorized GitHub CLI. Use the already installed Version Manager; do not download raw source into the installed app directory. Stable status depends on actual user acceptance.

The optional OpenAI API / cloud or hybrid mode is **post-v1.0** only, never a dependency of the free offline release.
