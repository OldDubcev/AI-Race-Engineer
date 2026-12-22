# UI & Profiles — Staged Release and Regression Plan

**Product decision — 12 December 2026.** User-approved goal: premium, coherent pit-wall design like the previously agreed UI concepts for all major screens, without putting all risky changes in one release. This is a **delivery plan**, not implemented functionality.

**Current accepted baseline:** app v0.5.1 / Version Manager 1.5.1, Windows 11 user-accepted, private signed GitHub Releases. Two local regression archives (Antonelli: 388 clean frames; Bahrain: 2889 clean frames), NOT stored on GitHub.

## A. Critical prerequisite: current signed bundle is fixed-layout

Current client code (`client/update_crypto.py`) accepts exactly:
- app files: `version.json`, `race.py`, `storage.py`, `replay.py`, `strategy.py`, `README.txt`, `QA_REPORT.txt`;
- client files: `app.areupdate`, `manager.py`, `update_center.py`, `update_crypto.py`, `update_worker.py`, `release_history.json`.
The CI packager (`ci/build_release.py`) uses the same fixed allowlist, and the trusted manifest currently expects data schema 1 / min_manager 1.5. App v0.5.1 is still principally a large Tkinter `race.py`.

**Consequence:** cannot simply add `ui/*.py`, profile store modules, icons and schema v2 in the next signed release. A verified compatibility upgrade must come first; changing only the producer would make accepted Windows clients reject the update.

### First package: v0.5.2 / Update Compatibility Bridge

- Signed bundle protocol v2 with versioned manifest/file allowlist and path validation, while still accepting installed v1 packages. Keep Ed25519 trust anchor and immutable release assets.
- Manifest declares app dependencies, data schema compatibility, migration requirements and required manager version; safe old-manager bootstrap to new verifier without violating current v1 checks.
- Support *reviewed nested paths* and static assets (no arbitrary `../` / symlinks, archive bombs, unexpected executable files). Verify each hash, code signature, and packaged files before activating.
- Guard legacy data access on future app releases: post-profile versions can be activated only by manager that knows profile store, and older code launches with isolated storage, never unguarded shared profile data.
- Compatibility matrix, dry-run, backup and rollback, rescue plan for interrupted app/manager update.
- **No profile UI, no migrations and no telemetry changes** in this bridge.
- Gate: clean Windows update from accepted v0.5.1 → v0.5.2, app/replay same, downgrade path, poisoned bundle rejected, interrupted install restored, records checksums unchanged. User action: one normal updater check. No PS5 required.

## B. Release candidates after bridge

### v0.6.0 — Profile Identity & Design Foundation

**Core:** unique profile UUID, unique engineer UUID, display name/locale/personality settings (only implemented behaviors reflected in UI), first-run onboarding, selection + switch before session, dynamic engineer name instead of hardcoded «Владимир», active profile in header. `game_context_id/career_save_id/car_spec_id` as extensible metadata; unknown fields remain unknown. New sessions stored in profile-owned location, with immutable owner assigned on start. Legacy SQLite stays unassigned/read-only unless user opts to attach it in later release.

**Design:** centralized palette/type scale/spacing/icons/cards/inputs/semantic colors; polished dark app shell: header, global status, navigation, persistent Replay bar, profile/engineer switcher, responsive scroll structure. Existing LIVE, Peloton, Analysis and Replay content remains functionally unchanged but is hosted within new shell. No fake memory, voice, or R&D stats.

**Acceptance:** create profiles A/B and engineers Vladimir/Alex; no cross-profile new recordings, texts/name updates, block switch during live capture; no unexpected autoassignment of historical Bahrain/Antonelli. UI smoke 1366x768 and 1920x1080 (100/125/150% DPI where practical), keyboard tab/focus and Russian typography. Ensure accepted app v0.5.1 still can be launched isolated without touching new profiles. Existing Replay regression counts remain stable.

### v0.7.0 — Profile Data, Legacy Ownership & Portability

**Core:** registry with SQLite transactions, explicit assignment of existing race files to a profile without moving or modifying original bytes, ownership-aware library/replay/strategy cache, per-profile export/import including full recordings and configuration, dedup by immutable IDs/checksums. Backup/safe restore and data schema migration, with version manager compatibility guard and clear rollback path. Context metadata persist per recording even if unknown. Profiles cannot be joined by same in-game pilot name or team.

**UX:** profile library and race attribution flow visually polished; ownership of Bahrain/Antonelli is user-selected, not inferred. No destructive legacy cleanup in this release.

**Acceptance:** 2 profiles, two engineers, old 2 archives assigned A / B empty, switching hides A from B; import/export A on a second Windows instance in clean temporary data directory, corrupt ZIP and duplicate ID do not overwrite; interrupt/crash injection leaves originals unchanged; old version rollback reads isolated code/data or is blocked with an explanation. No PS5 session required.

### v0.8.0 — Race Control UI / LIVE & Peloton

**Core UX:** full premium LIVE cockpit with tyres/inner + surface temperature, fuel, ERS, lap time and speed, positions and track weather; clearly distinguish missing/stale/estimated/confirmed telemetry. Fully redesigned Peloton with highlighted player, gaps, tyres, age and reliable name persistence; scrolling and column widths at laptop resolutions. Profile and engineer remain visible; global LIVE/REPLAY indicator not conflated with selected tab.

**Acceptance:** compare live data snapshots against v0.5.1 golden fixtures, no protocol parse changes; Bahrain lap 17 vs lap 27 VERSTAPPEN stays named; screen responsiveness on 1366x768 and 1920x1080, multiple DPI. One short PS5 free practice smoke test near end of this stage, only if fixtures cannot validate LIVE behavior.

### v0.9.0 — Intelligence Dashboard / Analytics

**Core UX:** separate car-damage, tire health, energy/fuel and strategy cards, provenance of recommendation and confidence, readable engineer message, lap-by-lap graphs when sufficient data. Empty/no-signal and safety/Flashback states are designed first-class; no fake "ready" for unsupported setup/R&D or pit-window.

**Acceptance:** existing strategy values/race state unchanged unless separately justified, 388/2889 clean replay fixtures, simulated no-data/low-data/finished/safety-car cases; source-backed confidence; performance: timeline scrubbing remains responsive, no UI blocking for SQLite loading.

### v0.10.0 — Replay & Archive UX + Version Manager UI

**Replay UX:** visual selectable race cards grouped by profile; one action to open and play; timeline with position, lap, synchronized controls on every tab, seek ±10 s, rates and pause indicator, **event markers only when reliable event data exists** (otherwise hidden or "unknown"). Preserve clean Flashback timeline and multi-seek state. Archive file locations and export remain safe and discoverable.

**Manager:** design refresh in same visual language, but updater security/installer remains independently testable. Show one current version, update availability, safe rollback, history and notes, errors in plain Russian. Avoid touching signed protocol in same release unless an isolated security patch is required.

**Acceptance:** repeated forward/back seeks, full playback ×1/×2/×5/×10, 388/2889 frame identity, complete archive retention, signed online update and rollback, old code isolation, user sees accurate version/changelog; no extra duplicate installation folders. Check window close during downloads/active sessions.

**Version labels past v0.6 are tentative**: adjust minor releases by actual code scope, and use PATCH only for corrections, no Build 1/2/3 naming.

## C. Visual design contract (applies to every release)

- **Style:** premium dark, real pit-wall/race-control information design, minimal accent blue, limited semantic greens/amber/red; no flashing neon, no fake telemetry.
- **Shared components:** AppShell, SectionHeader, DataCard, PrimaryButton, StatusTag, DriverBadge, LiveReplayBar, DataTable, Timeline, EmptyState, ErrorState, ProfileSwitcher, EngineerPanel; create actual code modules after v1→v2 updater bridge.
- **Tokens:** colors, readable Segoe UI typography, typography sizes/weights, spacing scale, accessible focus and selection, minimum contrast, disabled/loading/status states.
- **User resolution:** test 1366x768 laptop, 1920x1080 desktop, scale 100/125/150% where feasible; avoid clipped Russian labels, horizontal scrolling of every panel, tiny click targets and unscrollable dialogs.
- **No silent placeholders:** Setup Laboratory, voice, memory and R&D remain absent or explicitly labeled unavailable until they work; no decoration that could imply real data.
- **Technology:** keep working Tkinter/ttk telemetry UI while extracting a reusable UI layer (new modules after update bridge). A framework switch to Qt/PySide is NOT part of these releases unless a measured blocking limitation justifies a separate migration/test plan.
- **Performance:** no blocking SQLite work on UI thread, bounded redraw frequency, deterministic replay state on scrubbing.

## D. Repeatable quality gates, keeping user tests short

**Before release:** static compile/lint + isolated unit tests; Windows/Linux CI; signed bundle tests; ownership migration fuzz/corruption tests where applicable; golden output comparison on both local private archives; screenshot checks for major screen layouts; no change in raw SQLite hashes; sandbox install/update/rollback; protect the active user directory.

**Windows checklist per release:** no more than 5–8 high-signal acceptance actions, generally 5–10 minutes without a new full GP. Reuse existing Bahrain and Antonelli records. Real PS5 tests only for changes to UDP capture, active race timing or confirmed LIVE capabilities.

**Stop-ship:** missing old recordings; profile leakage; corrupted SQLite; broken updater/rollback; stale manager displays a wrong primary version; unexplained changed strategy numbers; UI inaccessible on test laptop; insecure update manifest; partial migration with no recovery.

**Regression invariants:** Antonelli 388 clean Replay frames; Bahrain 2889 clean Replay frames; name persistence (Verstappen at laps 17 and 27); no discarded Flashback resurrection; no session ownership changes after start; source immutable; v0.5.1 golden behavior where no feature explicitly changes it.

## E. Post-redesign product roadmap (historical planning snapshot)

**Update 22 Dec 2026:** [current G1–G5 roadmap](ARE_V1_DEVELOPMENT_ROADMAP_G.md) supersedes this old ordering for v1.0 readiness. Russian one-way voice radio shipped in ARE 0.9.3 (Ruslan 1.0.0); bidirectional voice and further product ideas need a separate decision. Cloud reasoning requires owner opt-in and explicit budget limits, not a blanket post-v1.0 rule.

After the above UX + profile foundation: Game Context/Career/R&D compatibility, Session/Weekend Foundation, Setup Laboratory reading actual packet 5 from F1 25 2026, controlled A/B FP experiments, Advanced Strategy & Race Awareness, personal memory, free offline local AI, Russian voice, full weekend intelligence, user-tested v1.0.0. Cloud/OpenAI Hybrid and optional accounts **only after v1.0.0**.

**Implementation status:** this document is a plan. The only installed and user-accepted software remains v0.5.1. No binaries, schemas or telemetry data changed by this documentation update.
