# Architecture Foundation Freeze — переход к разработке ARE v1.0

**Решение:** 15.12.2026 · **Статус:** разрешена разработка новых функций; **НЕ объявлено** завершение полного аудита #34 и **НЕ разрешён** выпуск v1.0 без отдельных критериев приёмки.

Это **freeze технических границ и процесса**, а не заморозка изменений кода, не новая сборка и не повод бесконечно откладывать фичи. Действующие продуктовые требования: [архитектура v1.0](ARE_V1_AI_ENGINEER_PRODUCT_ARCHITECTURE.md), [roadmap G](ARE_V1_DEVELOPMENT_ROADMAP_G.md), [policy](DEVELOPMENT_AND_RELEASE_POLICY.md), [#88](https://github.com/OldDubcev/AI-Race-Engineer/issues/88), [#86](https://github.com/OldDubcev/AI-Race-Engineer/issues/86). При противоречии с историческими планами ориентироваться на более позднее согласованное решение и явно фиксировать изменения.

## 1. Решение о готовности

| Gate | Итог | Подтверждение / ограничение |
| --- | --- | --- |
| **START новых фич** | **GO** | Выпущена компактная ARE 0.9.0, Launcher 1.8.2; CI основы #109/#110 merged, синтетический baseline Studio #111 merged; разрешено отдельными PR развивать G4/G5 |
| Наличие автоматизированных checks | PASS для последних указанных CI | [main #703](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49641648938) Windows+Linux unit SUCCESS; CI не заменяет физическую Windows/PS5 QA |
| Архитектура G4/G5 | CONTRACT APPROVED, NOT IMPLEMENTED | Обязанности экранов и AI-данные согласованы в #88/#86 |
| Replay Studio качество | PARTIAL | Базовый 0.9.0 принят; расширенный G3 UX #87 и достоверность событий #93 остаются открытыми |
| Производительность на реальной гонке | PARTIAL | Bahrain #90: подтверждён CACHE HIT 0,9 с; холодный MISS ~27,4 с, RSS/CPU и полные замеры остаются |
| Полный аудит #34 | **OPEN** | Полная независимая AS-IS карта, Windows CPU/RAM, fault-injection профилей/rollback и подтверждённые before/after ещё не выполнены |
| Выпуск **v1.0** | **NO-GO пока** | Нужны продуктовые G4/G5 gates, исправление достоверности P0, QA, защита данных и обязательное требование #88 по stable production names |

**Не закрывать #34, #88, #90, #91, #92 или #93 документальной фиксацией**; не подменять readiness реальной работоспособностью.

## 2. Границы ответственности (TO-BE contract)

```mermaid
flowchart LR
  PS5["PS5 · F1 25 UDP"] --> RX["One host-owned verified receiver"]
  RX --> Live["Bounded Telemetry / Session facts"]
  RX --> REC["One authorized recording writer"]
  Live --> LR["LIVE RACE · car HUD"]
  Live --> CORE["Shared Analytics + Evidence Engine"]
  CORE --> LA["LIVE ANALYTICS · coaching"]
  REC --> DB["Completed owned SQLite"]
  DB --> RS["REPLAY STUDIO · one clean player / timeline"]
  RS --> CORE
  CORE --> RA["RACE ANALYTICS · briefing + Russian Q&A"]
  RA -->|verified evidence_refs + authorized seek| RS
```

**User-facing sections:** LIVE RACE (instrument/bolid/status), LIVE ANALYTICS (live-engineer priorities), REPLAY STUDIO (the **only** recording player, events and graph seek), RACE ANALYTICS (post-race briefing and context-grounded Russian dialogue). Existing «Обзор» and other screens must be mapped/migrated before removal; do not silently rename or replace LIVE RACE. Target architecture != currently implemented modules.

**Owners and invariants**
- **One UDP socket owner** per active session; no page starts its own LAN receiver. Verified measurements expose freshness and unknown; dropped packets aren't silently reconstructed.
- **One profile/session identity** and one authorized recorder; save only verified completed sessions. Other profiles, incomplete recordings, SQLite and ZIP are never silently changed.
- **REPLAY STUDIO** owns clean Flashback timeline, play/pause/seek and source-aware trace/event rendering. RAW stays source/QA, not another user player. Cache is disposable: read-only source, strict version/owner/sidecar validation, invalidation on changes.
- **Analytics Core** computes shared, typed, provenance-bearing facts; distinct views cannot independently fabricate speed/tyres/pit events. **#93 P0** forbids rendering speculative pit stops or asserting participants without verified Packet Details, indices and names.
- **One AI Engineer** presents actionable conclusions from the shared facts. Fact, hypothesis, confidence and missing evidence remain distinct. RACE ANALYTICS links to a *verified* `evidence_refs` on the same allowed source/Flashback-clean playhead; refuse invalid cross-profile navigation.
- **UI main thread** owns Tk widgets; bounded workers handle UDP, SQLite and analytics; explicit cancellation, close and fail-safe cleanup. Tk crash #92 unresolved, so frozen + lifecycle smoke required when touching it.
- **Launcher** independently verifies signed update, rollback, offline availability and frozen imports; no unauthenticated update or unapproved publication. Feedback data must not be uploaded to a **public** repository (#102).

## 3. Architecture decisions (ADR register)

| ADR | Decision now | Alternatives deferred / re-evaluation |
| --- | --- | --- |
| ADR-001 Runtime | Retain Windows Python 3.11 / Tk + SQLite while measurements do not establish need to replace it | Qt, Electron, multiprocessing, schema rewrite only after measured problem and data migration review |
| ADR-002 Ownership | Single receiver, single recorder and controlled SQLite reader; UI is a view | Separate sockets per screen or second replay engine prohibited |
| ADR-003 Async | Tk-main-owned rendering; workers with bounded queues and explicit teardown | Threads/processes evaluated by measured latency; never block UDP on cloud request |
| ADR-004 Replay | Current G3 `replay_stream_090.py`, `replay_flashback_090.py`, `replay_index_cache_090.py`; synthetic benchmark + real QA before hot-path edits | Legacy `app/replay.py` is **not** presumed the active Studio player; no speculative full rewrite |
| ADR-005 AI/privacy | Deterministic verified telemetry layer + optional swappable reasoning adapter; local or cloud by opt-in, budget cap and privacy constraints | No default paid API, raw recording transmission, or mandatory always-on cloud; voice is later optional scope |
| ADR-006 Version names | Production modules use stable domain names by **v1.0 release candidate**, as explicitly required by #88 | Do not mass-rename during feature preparation; dedicated reviewed PR must resolve `*_090.py` and collision with `app/replay.py` |

## 4. Risks and technical debt register

| ID | Priority | Verified evidence / unresolved risk | Owner gate |
| --- | --- | --- | --- |
| #93 | **P0 correctness** | EA SPTP = speed trap, not pit; visible journal hides it in 0.9.0, but reliable pit transitions/event participant/teams still not proven on Bahrain | Prevent misleading new analytics; verify per-event provenance before output |
| #92 | P1 engineering reliability | Tk `Tcl_AsyncDelete` suspected lifecycle issue; Windows isolated interpreter mitigates CI, root cause not demonstrated fixed | Test isolated Tk ownership/cleanup when modifying lifecycle |
| #90 | P1 performance | Bahrain ~875 MiB, 1,329,119 RAW rows, 15 FLBK; user warm cache 0,9 s, cold MISS ~27,4 s; CPU/RSS unmeasured | Repeat on same hardware, verify source SHA and fail-closed cache |
| #91 | P1 delivery security | Verified branch cleanup, but GitHub connection cannot establish required branch-protection controls | Verify stable check names/admin rules separately, do not assert protection |
| #87 | P1 experience | Extended REPLAY STUDIO journal, graphs, UX and user acceptance not finished by base release | Focused G3.3/G3.4 PR and real Windows QA |
| #88 | **v1.0 gate** | Version-suffixed production modules and ownership migration not complete | Small inventory/rename PR with frozen Windows smoke **before v1.0 RC** |
| #102 | P2 deferred/privacy | Public GitHub cannot be treated as a private feedback receiver | Keep network submit off until consent + private recipient verified |
| #34 | P1 ongoing | Full hardware baseline, source map, ZIP/power-loss recovery and process RSS unavailable | Continue evidence audit without blocking unrelated feature development |

Only #93 correctness and data/security/ownership regressions are **hard blockers to exposing affected features**. The others remain explicit release criteria where applicable, but not universal blockers to *starting development*.

## 5. Implementation policy after freeze

1. Start next feature with scoped Issue, ownership diagram, user-visible result, failure behavior and unit/integration test. No new producer of UDP, recording or Flashback player.
2. Protect working 0.9.0 baseline: never mutate existing user's SQLite/profiles, release tags or Launcher 1.8.2. Store QA fixtures outside personal Data. Read-only owned-source replays, no raw identifiers in public logs.
3. PRs are focused and squash-merged; require completed Linux+Windows unit checks plus specialized Windows EXE/UDP/QA when relevant, not just Preview; never announce CI success with unfinished jobs.
4. Fix measured P0 data/correctness/security defects before exposing related AI conclusions. Minor performance refactoring is separate, benchmarked against same fixtures before/after and not allowed to stall G4/G5 by default.
5. README + ROADMAP + CHANGELOG (when functional/release change), docs and Issues updated in the same PR. Do not relabel historical documents as current.
6. Release only after bundled Launcher/Windows installation, signed verify/update/rollback, profile/recording isolation and real PS5 acceptance required by feature. `v1.0` is not certified by this freeze.
7. Next product increment: implement a **shared verified analytics contract** yielding typed facts and evidence refs consumable by LIVE ANALYTICS and RACE ANALYTICS, first with deterministic synthetic unit tests. Keep API/cloud adapter opt-in; do not add a duplicate user replay screen.

## 6. Freeze completion criteria

- [x] Owner-approved product direction reflected as one versioned foundation document and links to already-approved #88/#86.
- [x] Bounded AS-IS risks, TO-BE ownership and ADR strategy explicitly written; unresolved checks have issue owners.
- [x] GitHub PR #109/#110/#111 merged and Windows/Linux regression evidence recorded (see above).
- [ ] This document + README/ROADMAP/CHANGELOG commentary merged with successful CI; confirm documentation-only PR skips general frozen EXE.
- [ ] Branch-protection admin verification #91 and remaining hardware evidence #34 stay open and are **not** prerequisites for starting G4/G5.
