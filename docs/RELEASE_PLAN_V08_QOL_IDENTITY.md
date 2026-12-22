> **Historical snapshot — reviewed 22.12.2026.** The dated design/QA evidence below is retained for traceability. It is not the current release status or installation procedure. [Current documentation index](README.md) · [Current release status](PROJECT_STATUS.md).

# Release plan — AI Race Engineer v0.8.x Quality of Life & Identity

**Status:** approved scope / not released. **Working tag:** v0.8.4 (not a release promise). **Owner:** project development; Windows acceptance by the user. **Authoritative tracker:** [RELEASE #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31). Date: 12 December 2026.

## 1. Product outcome
Deliver a visibly more mature **but familiar** Race Control for F1 25/PS5 on Windows 11: Replay bookmarks, factual last-lap facts, honest UDP freshness, more informative recording library, restrained UX polish and an original recognizable product identity. Combine these with accumulated feedback/launcher reliability improvements. Preserve existing real profile/recording data.

**Non-goals:** v0.9 Intelligence Dashboard, predictive race strategy, complete GP weekend hierarchy, Setup Laboratory, Local AI, voice, cloud accounts, paid APIs, full UI rewrite or protocol speculation.

## 2. Scope and traceability

| Priority | Issue | Feature / defect | Workstream | Release gate |
|---|---|---|---|---|
| P0 | [BUG-012 #14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14) | gh.exe child window suppression | Reliability | Mandatory |
| P0 | [FEAT-003 #15](https://github.com/OldDubcev/AI-Race-Engineer/issues/15) | Windows Snipping Tool screenshot: Ctrl+V, preview, offline queue and private consented delivery | Feedback | Mandatory |
| P0 | [FEAT-004 #19](https://github.com/OldDubcev/AI-Race-Engineer/issues/19) | compact, event-focused diagnostic report <=100 KiB text, no full SQLite/raw telemetry | Feedback | Mandatory |
| P1 | [FEAT-007 #27](https://github.com/OldDubcev/AI-Race-Engineer/issues/27) | bounded UDP quality/freshness monitor | LIVE | Mandatory |
| P1 | [FEAT-006 #26](https://github.com/OldDubcev/AI-Race-Engineer/issues/26) | last completed lap factual summary, LIVE and Replay | LIVE/Replay | Mandatory |
| P1 | [FEAT-005 #25](https://github.com/OldDubcev/AI-Race-Engineer/issues/25) | user-authored Replay bookmarks | Replay | Mandatory |
| P2 | [FEAT-008 #28](https://github.com/OldDubcev/AI-Race-Engineer/issues/28) | improved library metadata/cards, unknown rather than guess | Library | Mandatory |
| P2 | [FEAT-009 #29](https://github.com/OldDubcev/AI-Race-Engineer/issues/29) | strict-but-friendly UI polish, no navigation redesign | UI | Mandatory |
| P2 | [FEAT-010 #30](https://github.com/OldDubcev/AI-Race-Engineer/issues/30) | original brand, logo, multi-size Windows .ico and usage guide | Branding | Mandatory |
| P1 | [FEAT-001 #23](https://github.com/OldDubcev/AI-Race-Engineer/issues/23) | secure frozen Launcher EXE self-update and recovery | Launcher | Conditional technical gate: include only if safe and fully verified; if deferred, tracker and release notes must say so |
| Done | [FEAT-002 #24](https://github.com/OldDubcev/AI-Race-Engineer/issues/24) | local bug reports, receipts, GitHub Issues and deduplication | Historical | Preserve, regression |
| Done | [BUG-013 #16](https://github.com/OldDubcev/AI-Race-Engineer/issues/16), [BUG-014 #20](https://github.com/OldDubcev/AI-Race-Engineer/issues/20) | Ctrl+V text and Ctrl+A select all | Historical | Preserve, regression |

**Current stable:** v0.8.3. **Accepted:** v0.8.1 cumulative 16/16, follow-up 8/8, v0.8.3 BUG-014 4/4. The v0.8.4 name is a working label, not a released version or accepted test.

## 3. Implementation streams and dependency order

### Stream A — support and release safety
1. [Draft PR #22](https://github.com/OldDubcev/AI-Race-Engineer/pull/22) already has a candidate BUG-012 change and **only the initial** FEAT-004 allowlisted, opt-out context preview. It is not a full FEAT-004 and has not been merged or published.
2. Finish FEAT-004 with short, relevant event/exception and Replay/UDP **summary**, bounded by age and byte budget. No whole logs, dumps, SQLite, raw streams, real UUID, path or secret.
3. FEAT-003 Windows image clipboard support must correctly distinguish text vs bitmap and preserve Ctrl+V text/Ctrl+A behavior. Screenshot is optional, local-first, viewable before any transmission. Design a genuinely private attachment destination; do **not** assert images reached GitHub if only an Issue body was created. Cap image count, dimensions and compressed bytes.
4. FEAT-001 frozen binary update, if included, requires independently authenticated binary provenance, staged switch/rollback and recovery tests on Windows; EXE icon deployment (FEAT-010) must not silently force a risky runtime updater. If not safe, document intentional carryover and validated manual installation path.

### Stream B — telemetry and replay facts
1. FEAT-007: introduce small readonly network-health state derived from existing validated UDP receive pipeline; no new socket or active scanning.
2. FEAT-006: last **completed** lap, verify packet fields/timestamps against real PS5 capture and Replay, with honest unknowns. No strategy forecast.
3. FEAT-005: user-defined bookmarks as sidecar metadata attached to recording and profile, using retained (post-Flashback) timeline coordinates. No SQLite rewriting.
4. FEAT-008: lazy catalog metadata lookup; only verified fields. No session/weekend hierarchy migration.

### Stream C — look and feel
1. FEAT-010: explore 2–3 original identity directions, choose one approved master, generate SVG and ICO variants, document licensing/provenance and small-size behavior.
2. FEAT-009: apply restrained design tokens and icons in **existing** UI shell, keeping all established locations/tabs/shortcuts. Ensure high-DPI and smaller window legibility.
3. Brand/EXE changes require frozen packaging QA, coordinated with FEAT-001 and CI.

## 4. Data and security invariants

- Telemetry source PS5 UDP F1 25 is **read-only**; no unsupported format guessing, no automated car setup writes.
- User profile UUID and Replay SQLite are not rewritten to support UI enhancements. New optional metadata uses crash-safe, profile-scoped sidecars or a separately justified, reversible schema migration.
- Recorded race data, original hash-validated ZIP import/export, signed updates, historical launch, rollback and offline startup must continue working.
- No automatic upload of reports, diagnostics, screenshots, telemetry, UUID, credentials, personal file paths or logs. Previews and explicit consent required.
- Report diagnostic **text budget 100 KiB maximum**, usually much smaller. Screenshots have separate image budgets and must remain optional.
- No recurring cost, mandatory account beyond existing private GitHub access for updates/report submission, or cloud LLM in this release.

## 5. Engineering governance

- Every confirmed bug: persistent central BUG-NNN + dedicated GitHub Issue. Every accepted feature: FEAT-NNN + dedicated Issue. Tracking release in #31 does **not** substitute for individual Issues.
- Issue states: backlog → specified → implementing → CI passed → included in release → user-accepted, or blocked/deferred/duplicate. CI green is never presented as Windows acceptance.
- Use small, reviewable PRs and regressions even though **one meaningful bundled release** ships. No ordinary BUG-only tags. Emergency hotfix only for critical loss of data/security/unlaunchable app.
- A release manifest must list exact included issues and unshipped carryovers. Do not silently drop approved scope. Product changes not covered by this spec require their own Issue and an explicit scope decision.
- For service unavailable to create native GitHub Milestones, #31 is the canonical release tracker; do not claim a native milestone exists.

## 6. Release gates

1. **Specification gate:** each included Issue has design assumptions, dependencies, explicit acceptance and data-handling constraints.
2. **Technical gate:** unit + Windows CI, frozen app/launcher smoke, signed manifest verify, restore tests, no critical or high severity open regression.
3. **Product gate:** acceptance [ACCEPTANCE_V08_QOL_IDENTITY.md](ACCEPTANCE_V08_QOL_IDENTITY.md), user-driven Windows tests PS5 LIVE, Replay, library, ZIP transfer, offline startup, feedback and branding; statuses PASS/FAIL/UNTESTED logged individually.
4. **Shipping gate:** final version chosen based on real scope, changelog, release notes, signed assets and rollback notes; Issues closed **only** after verification. No pre-release microtags for routine fixes.

## 7. Risks and explicit decisions

| Risk | Mitigation |
|---|---|
| A decorative UI change obscures telemetry | Old screen placement is contract; screenshot comparison and accessibility QA |
| Bad assumptions about completed lap metrics | Verify source & timestamp, unknown rather than guessed value |
| Bookmarks desynchronize after Flashback/profile ZIP import | Stable recording ID and explicit timeline mapping, data portability tests |
| Clipboard screenshot cannot be privately delivered | Ship only after private destination and consent model is verified; do not claim partial transfer success |
| Frozen launcher executable cannot update itself safely | Staged verified helper and rollback; otherwise document deferral, no fake capability |
| Scope expands into v0.9 intelligence | Enforce non-goals and release tracker; scope changes need approval |

**Definition of done:** useful new features plus consolidated fixes in one release, no data regressions, fully traceable Issues and real Windows acceptance.
