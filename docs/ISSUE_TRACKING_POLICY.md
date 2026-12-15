> **АКТУАЛЬНОЕ РЕШЕНИЕ ВЛАДЕЛЬЦА ПРОДУКТА — 15.12.2026.** Монолитный scope ARE 0.9.0 отменён: 0.9.0 готовится как компактный релиз единого стабильного приложения, остальной ранее утверждённый функционал разрешено переносить в 0.9.x без потери задач. Политика процесса, CI, приёмки, реестр устаревших планов и предварительная разбивка: **[docs/DEVELOPMENT_AND_RELEASE_POLICY.md](DEVELOPMENT_AND_RELEASE_POLICY.md)**. Текст ниже содержит исторические планы и статусы; при противоречии действует новый документ. Production 0.8.4 / Launcher 1.8.1 не изменены.

---

## Следующая техническая инициатива

**[FEAT-011 #34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34)** — комплексный архитектурный аудит и программа доказательной оптимизации приложения и Launcher, **BACKLOG после v0.8.4**. По итогам аудита каждый подтверждённый дефект получает самостоятельную BUG-NNN Issue, каждая согласованная функция/работа — отдельную FEAT-NNN Issue; сама FEAT-011 остаётся родительской инициативой до завершения программы.

Существующие FEAT-001…011 зарезервированы; следующая свободная **FEAT-012** (перед назначением сверить Issues). Следующая свободная BUG-015, также подлежит сверке.

---

# GitHub Issues policy — AI Race Engineer

**Approved 12 Dec 2026.** Every confirmed defect and every agreed feature has its own persistent Issue. The unified release-tracker Issue is only an index, not a replacement for individual records.

## Identifiers and lifecycle
- `BUG-NNN`: permanent code, centrally assigned after checking `docs/BUG_REGISTER.md` and current Issues. Never reuse numbers, even after closure. Next free code is **BUG-015**, subject to concurrency check at assignment.
- `FEAT-NNN`: permanent feature identifier, centrally assigned, never reused. Current FEAT-001…010 recorded; any new feature gets next free **FEAT-011** after rechecking Issues.
- `REPORT-XXXXXXXXXXXX`: user-local receipt for bug-report intake; not a BUG code. Test reports can close without assigning BUG-NNN.
- A GitHub Issue number is not the BUG/FEAT code. One report may be marked duplicate of existing BUG code with cross-link, without minting fake defects.

## Required Issue template
1. **Title:** `BUG-015: clear symptom` or `FEAT-011: user-visible outcome`.
2. **Type and scope:** bug/feature, area (launcher, live, replay, library, support, UI, branding), severity/priority P0/P1/P2.
3. **Actual vs expected** for a bug; **user story + exclusions** for a feature.
4. **Reproduction/test data** or measurable acceptance criteria (not generic "works").
5. **Compatibility and privacy**: profiles, SQLite, Replay, Windows/PS5 UDP, API/secret/network effects.
6. **Status:** backlog / specified / implementing / CI PASS / included in release / user-accepted / deferred; link PR, commit, version, tests and user feedback.
7. **Dependencies and release tracker** links, not version guesses as facts.

## Working rules
- Assign permanent IDs when the issue is centrally created, after checking the registry and existing Issues.
- `BUG-NNN` and `FEAT-NNN` documentation should remain even after closure; no renumbering.
- No routine single-defect releases. Small PRs are fine; bundle multiple useful features and repairs into one signed release. Critical data-loss/security/unlaunchable app is exception with documented rationale.
- CI PASS != installed software != Windows user PASS. Never close an item simply on successful tests if manual acceptance is required.
- User profile data and Replay ownership/UUID are invariants. No silent uploads, no full SQLite/telemetry in support reports.
- Native GitHub Milestone is **not configured** via current connector; use [release tracker #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31) for cross-linking until authorized milestone creation is available. Do not claim a milestone exists.
- Label basic categories with existing GitHub labels `bug` and `enhancement`. Additional area/P0 labels should be created only with appropriate permission, otherwise store area and priority in Issue body.

## Current release intake
- [Release tracker #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31).
- Open foundation: [FEAT-001 #23](https://github.com/OldDubcev/AI-Race-Engineer/issues/23), [BUG-012 #14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14), [FEAT-003 #15](https://github.com/OldDubcev/AI-Race-Engineer/issues/15), [FEAT-004 #19](https://github.com/OldDubcev/AI-Race-Engineer/issues/19).
- New agreed features: FEAT-005..010 in #25..30, individually specified.
- Completed historic FEAT-002 #24 and BUG-013/014 #16/#20 remain closed and preserved.
