## G2: user-approved UX and automatic completion-only persistence (13.12.2026)

**User findings from G2 QA screenshots:** original `ui.onboarding`/engineer wizard was rendered with unstyled native ttk buttons/combo, while stable 0.8.4 had themed variants; QA toolbar exposed manual recording controls contrary to desired automatic gameplay session capture; navigation placed `Race Control` under a non-LIVE label and exposed simplistic A/B lap comparison, which belongs in future Analytics instead.

**Changes (dev only):**
1. **Theme boundary:** the stable signed `app/ui/theme.py` was restored **byte-for-byte** after CI exposed a release SHA mismatch when it was briefly changed. `app/ui/qa_theme_090.py::configure_qa_theme` wraps its original `configure_theme` and applies scoped dark `TCombobox` palette in the 0.9 runtime. `entrypoint_090.run` invokes this before any onboarding dialog. Native-looking white buttons and combobox are corrected without changing 0.8.4 signed content. Signatures, `version.json` and updater remain untouched.
2. **Navigation:** stable route key `overview` is now user-facing **LIVE** and first in the navigation; separate `compare` section and `two-lap-compare` view removed from published manifest. Rendering only on verified live packets, no recorded values mislabeled as LIVE. More powerful lap comparison explicitly deferred to complete analytical workspace G3/G4.
3. **Automatic recording:** isolated `ProductionLive090` G2 QA opts into `RecordingSink090(...,completed_only=True)`. The original `Archive` SQLite writer captures packets/snapshots in `recordings/.pending` but does NOT pre-register the file in `ProfileStore`; the original `ProductionContext090` uses an authoritative writer-activity probe to prevent profile switch while staged capture is active. Only upon **CHQF + SEND** with recognized game session type **Practice/Qualifying/Race (1–17)** and at least one valid Replay snapshot, and for **Race additionally FinalClassification ID 8**, the writer closes its SQLite, atomically moves the file into that pilot's original recording directory, and registers it in the original `ProfileStore`. Non-completion, disconnection, closing the window and UID rollover do not publish; incomplete SQLite staging files are discarded on controlled stop. Time Trial is excluded pending a separately defined completion policy. No user buttons for starting/stopping recording. The older v0.8.4 code actually registered on receipt of the first frame; user-desired completion-only policy is a **new strict G2 QA behavior**, and is not retroactively claimed for stable 0.8.4.
4. **QA proof:** `tests/test_090_completed_only.py` covers proper race finish and no false saves on incomplete/missing classification/time trial. `ci/simulate_g2_finish_090.py` injects explicitly synthetic checkered flag/final classification/session-end over loopback after the existing simulator, so **frozen EXE** smoke now validates real `.pending` → completed original owner/session SQLite. [Successful Windows G2 QA bundle #49143821617](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49143821617) yielded **147 raw packets + 4 Replay snapshots, SQLite integrity OK**, no production Data writes. Hardware PS5 still pending, don't mark G2 PASS from simulation alone.

**Artifact:** [Corrected unsigned portable G2 QA EXE #16688781292](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49143821617/artifacts/16688781292). Supersedes earlier manual-button QA artifact #16686488029; do NOT test the old one. Test instructions are in `docs/ARE_090_G2_QA_TEST_PLAN.md`.

---

## G2 — validated single receiver + owned RAW and Replay snapshots (13.12.2026)

**G2 integration/automated test checkpoint: PASS; Windows/PS5 hardware acceptance PENDING.** After product-owner G1 technical acceptance, the same integrated host got explicit `start_live()` and `stop_live()`. One `ProductionLive090` binds a single socket through `LiveTelemetryService090`, updates the existing `LiveScreens090` and writes original `replay.Archive` on its own UDP writer thread. `RecordingSink090` registers original ProfileStore session owner and checks `active_profile` before **every** accepted RAW packet; it stops/fails closed on ownership/SQLite failure. Live Replay snapshots with verified speed/lap/idx/name context are added about once a second in the same writer. `app/entrypoint_090.py --g1-acceptance --data-root <QA>/AI Race Engineer/Data --g2-live --bind 127.0.0.1` is manual QA only, not a released app.

**No silent packet loss:** separate `decode_packet` (six verified display packet IDs) from `is_recordable_raw_packet` (all **17** F1 25/2026 types 0–16 with exact official sizes). RAW event FLBK/SCAR and motion/active aero bytes are retained even though HUD doesn't parse them. Official spec: https://forums.ea.com/blog/f1-games-game-info-hub-en/ea-sports%E2%84%A2-f1%C2%AE25-2026-season-pack-udp-specification/12187347 ; packet size cross-check https://github.com/rdgonzaga/f1-game-telemetry/blob/main/docs/udp-spec.md . This preserves the v0.8.4 RAW information boundary rather than treating Preview decoder as archival schema.

**Detected and fixed CI failures:** [#49136226403](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49136226403) test race (stopped loopback before second burst), [#49136649536](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49136649536) invalid escaped bytes literal in FLBK recognition. Both tests corrected and raw validation extended.

**Latest VERIFIED CI:** [Windows/Linux unit #49137122995](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49137122995) **SUCCESS — Windows 495 tests OK, Linux 495 tests OK (53 skipped)**; [Windows frozen isolated Preview #49137123000](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49137123000) **SUCCESS**, but Preview is not full product. G2 current work/remaining hardware acceptance: [Issue #84](https://github.com/OldDubcev/AI-Race-Engineer/issues/84). No PS5 hardware was used in CI, no installed user Data accessed, no user EXE delivered.

**G2 gate remains PARTIAL until hardware:** need real Windows 11 + PS5 UDP session validation, packet-loss/port-collision/recovery checks, recording provenance, and eventual G3 Replay/Flashback verification. G4/G5 remain fully blocked under issue #82; no release.

---

## G1 — technical acceptance result (13.12.2026)

**G1 HOST BOUNDARY: TECHNICAL PASS, NOT PRODUCT RELEASE PASS.** Проверен единый **реальный Tk entrypoint** `app/entrypoint_090.py` (в отличие от отдельного Preview `ci/preview_live_090.py`). Он при явном `--g1-acceptance --data-root <QA>/AI Race Engineer/Data` открывает **оригинальный** `ProfileStore` и onboarding, создаёт **один** `G1IntegratedHost090`, включает оригинальные callbacks смены профиля и баг-репортов, `Archive`, ownership-guarded Replay browser, новую оболочку, затем корректно завершает его. Для G1 реальный UDP, сохранение racing snapshots и полный Replay **специально не включены** — это G2/G3, а не повод объявлять их сохранёнными.

**Проверка безопасности:** CLI не импортирует `storage` до выбора однозначно заданной QA Data-папки; отказывает без обоих флагов, при попытке открыть установленную пользовательскую Data, при неверной структуре пути или symlink. После валидации перенаправляет `LOCALAPPDATA` до импорта старых модулей (включая `bug_reports`). Установленная v0.8.4, пользовательские записи и `main` не меняются.

**CI evidence:** [unit Windows/Linux #49135172740](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49135172740): **SUCCESS — 488 тестов OK на Windows, 488 на Linux (52 skipped)**, включая Windows subprocess с реальным `tk.Tk`, входом в один `G1IntegratedHost090` и закрытием, а также отказ открытия пользовательских папок без opt-in. [Preview Windows #49135172758](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49135172758): **SUCCESS**, но не засчитывается как full production compatibility.

**Важная граница PASS:** выполнена только внутренняя архитектурная/функциональная приёмка **G1** (host + originals profile/feedback + lifecycle + QA-root); полноценная installed v0.9.0 и все сценарии v0.8.4 всё ещё **BLOCKED** issue #82 до G2–G5, включая real PS5 UDP, session registration, Replay player/bookmarks/export/import, strategy, signed launcher update/rollback и Windows user acceptance. Дальнейшие пользовательские функции не считать реализованными, если есть только UI Preview.

---

# AI Race Engineer — архитектурная ревизия и гарантия функциональной преемственности v0.8.4 → v0.9.0

**Дата:** 13.12.2026 · **Статус:** AS-IS подтверждён по исходникам `v0.8.4`, TO-BE является проектным решением, **не реализован полностью**.
**Owner:** архитектура v0.9.0 · **Release blocker:** [#82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82) · **UI:** [#80](https://github.com/OldDubcev/AI-Race-Engineer/issues/80) · **Архитектурный аудит:** [#34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34).
**Обязательное правило:** v0.9.0 — развитие существующего продукта, а НЕ независимая программа, даже если отдельно собранный 0.9 Preview успешно принимает UDP.

## 0. Промежуточный код G1: реальные legacy-порты без ложного Preview

В рамках данной ревизии в рабочую ветку добавлен `app/ui/legacy_actions_port_090.py`: **не новый ProfileStore**, а тонкий адаптер `LegacyActionsPort090` поверх существующих `ui.onboarding.choose_profile`, `ui.bug_report.show_report_dialog` и переданного production-host ProfileStore. Он проверяет запрет переключения при активной записи и вызывает обязательный host callback `on_profile_changed(previous, chosen)`, который должен очистить старую сессию; при его исключении восстанавливает прежнее значение active_profile. Новая `AppShell090.install_production_actions()` показывает действия **только при переданных реальных callbacks**. Изолированный Preview эти вызовы НЕ монтирует.

Тесты `tests/test_090_legacy_actions_port.py` используют настоящий ProfileStore во временном Data, проверяют блокировку в записи, отмену, переключение с обратным callback, rollback preference при сбое и использование прежней формы баг-репорта. `tests/test_090_production_actions.py` проверяют появление/отсутствие кнопок и их callbacks.

**Статус G1: PARTIAL, НЕ PASS.** Новый `app/race.py` production host ещё не создан, полный `on_profile_changed` lifecycle (Archive.close, Replay reset, worker cancel, UDP ownership) ещё не подключён и не протестирован. Этот адаптер является безопасным первичным портом, а НЕ доказательством возвращения всей функциональности. Пока full production host отсутствует, кнопки не должны появляться в Preview.

---

### Второй G1-срез: контекст производственных сервисов (без подмены старой ARE)

Добавлен `app/production_context_090.py::ProductionContext090`: использует **настоящие** `profiles.ProfileStore` и `replay.Archive` от v0.8.4. Идентичность сверяется с активным профилем реестра, запись определяется через `Archive.db`. Для смены владельца host обязан передать три реальные callbacks: отмена/инвалидация Replay, сброс LIVE, сброс аналитики. После успешного выполнения закрывается старый idle Archive и создаётся новый под новым владельцем. Отсутствие хотя бы одной зависимости блокирует сборку контекста.

В `LegacyActionsPort090` исправлен **вновь найденный race condition**: `choose_profile` запускает вложенный Tk event loop и может изменить реестр до завершения диалога. Теперь после диалога повторно проверяются recording predicate и реальный active profile; если запись стартовала при выборе, переключение отменяется с откатом сохранённого выбора, а при неоднозначном состоянии — fail-closed. Тесты `tests/test_090_production_context.py` и `tests/test_090_legacy_actions_port.py` охватывают реальный временный SQLite, `Archive.add`, запрещённую смену во время записи, rollback и цепочку кнопок нового shell к старому feedback API.

**G1 всё ещё PARTIAL:** это production-композиция для встраивания в полный app host, НЕ новый самостоятельный EXE; socket, Session registration, полноценный Replay/player, Launcher и UI G4 пока не подключены. Fail-closed coordinator при ошибке сброса требует безопасного перезапуска, а не пытается работать с частично изменённым live/Replay состоянием.

---

### G1 integrated-shell QA checkpoint (13.12.2026)

- **Code:** `app/g1_integrated_host_090.py::G1IntegratedHost090` теперь владеет **одним реальным Tk runtime**, объединяя новый `AppShell090` + старый `profiles.ProfileStore` + `replay.Archive` (через `ProductionContext090`) + `OwnedReplayHost090` + `ui.onboarding.choose_profile` + `ui.bug_report.show_report_dialog`. В этом безопасном G1 режиме `LiveTelemetryService090` **создан, но намеренно НЕ запущен**: UDP-сокет отсутствует, синтетической телеметрии нет, личные данные не открываются.
- **Proof of Windows UI behavior:** `tests/test_090_g1_integrated_host.py` проверяет настоящую Tk-оболочку и постоянный реестр в `TemporaryDirectory`: обе реальные команды, переключение двух пилотов, смену имени/инженера без изменения UUID, блокировку переключения при открытом оригинальном `Archive.db`, инстанцирование Replay browser и последовательное закрытие контроллера и таймеров.
- **Pre-dialog protection:** `LegacyActionsPort090` инвалидирует Replay worker **до** открытия nested Tk выбора профилей, т.е. до возможной записи нового active_profile из старого `ui.onboarding.choose_profile`. После диалога дополнительно сверяет recorder и реестр. Тот же UUID с изменёнными данными теперь корректно обновляет `ProductionContext090.identity` без переоткрытия Archive.
- **Manual developer sandbox:** `python ci/g1_integration_090.py --sandbox` создаёт два временных профиля в OS temp, использует реальные старые callbacks, всё уничтожает при выходе и не публикуется как production EXE.
- **Verified CI:** [Windows/Linux unit #49134229036](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49134229036) **SUCCESS — 482 tests** для каждой платформы (51 skipped на Linux); [Windows Preview #49134229049](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49134229049) **SUCCESS**. GUI интеграция проверена Windows unit, но приёмка полноценной установленной программы пока отсутствует.
- **Decision:** **G1 PARTIAL — NO RELEASE**: пока runtime является тестируемым integrator, а не новым подписанным production entrypoint с полным набором функций v0.8.4. Для PASS остаётся объединить настоящий LIVE recorder (G2), полный Replay/strategy/feedback/launcher (G3/G5), проверить реальные старые Data и UX вручную. Нельзя считать песочницу равной v0.9.0 и обходить #82.

---

## 1. Два разных runtime — причина регрессии

| | Производственное приложение `v0.8.4` | Изолированный `0.9-dev Preview` |
|---|---|---|
| Entry point | `app/race.py` | `ci/preview_live_090.py` |
| События UDP F1 25 | `decode()/field_packet()`, `tick()`, LIVE | `live_protocol_090.py` + `live_service_090.py` |
| Identity | `profiles.ProfileStore`, `ui.onboarding.choose_profile` | намеренно не открывает ProfileStore |
| Запись и владение сессией | `replay.Archive` + `ProfileStore.register_recording` | запись отсутствует |
| Replay | `replay.load(clean=True)`, full library/player/bookmarks | отдельные opt-in read-only эксперименты, НЕ единый production host |
| Стратегия | `strategy.analyse/assess` | не подключена в live preview |
| Сообщение об ошибке | `ui.bug_report.show_report_dialog` + `bug_reports` | не подключено |
| Shell | старый Tk notebook + рабочие callbacks | `ui.app_shell_090.AppShell090` + экранные фабрики |
| Дистрибуция | `client/manager.py`, `launcher_host.py`, `update_center.py`, подписанные bundles | **unsigned** `ci/build_windows_preview_090.py`, не production update |

По исходнику `app/race.py` **замена** entry point на `ci/preview_live_090.py` означает потерю прикладных callbacks, поскольку второй entry point физически не импортирует storage и ProfileStore. Это не удаление исходных модулей v0.8.4, но это **недопустимый регресс**, если публиковать Preview как 0.9.0.

## 2. Проверенная инвентаризация реального v0.8.4

Состояния: **AS-IS** = функция подтверждена исходником тега `v0.8.4` (не заявляется новый пользовательский e2e PASS); **0.9 Preview** = реально доступна в демке; **BLOCKED** = production-интеграция для v0.9.0 не подтверждена.

| ID | Возможность v0.8.4 и исходник | Проверенное поведение/инвариант | Состояние в 0.9 Preview | Ответственный адаптер/тест на будущее |
|---|---|---|---|---|
| P01 | Профили: `profiles.ProfileStore`, `ui/onboarding.py`, `race.py:select_identity` | Создать, выбрать, редактировать, удалить/восстановить; отдельный инженер, память и владелец архива. **Во время активной записи профиль не менять.** | **BLOCKED** | `ProfileSessionPort`; 2 профиля, запись и переключение |
| P02 | Перенос/Legacy: `profile_portability.py`, `ui/profile_transfer.py` | ZIP export/import, preserve/copy/merge, транзакции, SHA-256, закрепление/открепление Legacy без перезаписи чужого файла | **BLOCKED** | неизменные сервисы; реальные временные SQLite и ZIP |
| P03 | Приём PS5 UDP: `race.py:decode,field_packet,tick` | Разбор F1 packets, источник/валидность/потеря сигнала, сессия/пилот | **Частично** новый UDP-поток, не production host | Source adapter, замер и side-by-side signed fixture |
| P04 | Запись: `replay.Archive`, `register_recording`, `tick` | RAW packets + snapshots, строгая привязка ownership; ошибка привязки **останавливает запись/UDP**, а не смешивает данные | **BLOCKED** | Recording coordinator + fail-closed tests |
| P05 | Replay: `replay.py`, `race.py:open_replay/seek/play/live` | Очистка Flashback, таймлайн, скорость ×1/2/5/10, прыжки, LIVE ↔ Replay | **Частично** read-only preview в иных ветках, не интегрирован | ReplayPort, стабильный owner context |
| P06 | Replay library/bookmarks: `race.py:refresh_bookmarks`, `bookmarks.py` | только разрешённые записи профиля и допустимые Legacy, добавление/переименование/удаление закладок | **BLOCKED** | ownership + bookmark regressions |
| P07 | Export Replay / Legacy: `race.py:export/profile_export/profile_import` | выбранная запись, атомарный ZIP, отдельный legacy импорт/экспорт, тяжёлые операции в worker | **BLOCKED** | безопасные service callbacks, large ZIP |
| P08 | Пелотон: `race.py` Treeview + `field_packet` | позиция/имена/круг/интервалы/смеси; явное выделение своего болида | **Частично** обновляемый пелотон, UI-контраст/шапка регресс | улучшить тему и parity e2e |
| P09 | Состояние машины/аналитика: `race.py`, `strategy.py` | повреждения, телеметрия, последний завершённый круг, оценка стратегии, никакой выдуманной уверенности | **Частично / BLOCKED** | адаптер `StrategySnapshot` |
| P10 | Баг-репорты: `ui/bug_report.py`, `bug_reports.py`, `diagnostics.py`, `screenshots.py` | кнопка, локальная очередь, опциональная диагностика, вложения, подтверждаемая отправка в закрытый GitHub; никаких скрытых передач | **BLOCKED** | `FeedbackPort`; offline queue, consent, retry |
| P11 | Устойчивый lifecycle Tk: `race.py:close`, `ui/profile_transfer.py` | закрытие сокета/архива, отмена фоновых операций, без утечки SQLite | **Частично** новый Preview shutdown | lifetime stress tests |
| P12 | Доставка: `client/launcher_host.py`, `manager.py`, `update_center.py`, `update_crypto.py` | signed bundle, проверки подписи, установка, rollback, migration, ярлыки | **BLOCKED** | frozen full build + upgrade/rollback matrix |
| P13 | Сохранность данных: `app/storage.py`, `profiles.py`, `replay.py` | `%LOCALAPPDATA%/AI Race Engineer/Data`, неизменность старых SQLite и ZIP, profile_id ownership | **Не тестировалась в 0.9 EXE** | копия данных с хешами до/после |
| P14 | UI feedback/status + контекст пилота: `ui/theme.py:header`, `race.py` | кто пилот/инженер; кнопка смены; статус LIVE/REPLAY/пауза | **BLOCKED** кнопки не подключены | production shell port + UI QA |
| P15 | Средства тестирования и наблюдения: `qol.py`, `diagnostics.py`, `ci/build_windows_exe.py` | показатели UDP health, отчёты, Windows portable healthcheck | **Частично** собственный smoke 0.9 Preview | production smoke + migration |
| P16 | Новые 0.9 возможности (НЕ замена v0.8): `ui/car_schematic_090.py`, `live_screens_090.py`, `lap_analytics.py`, `lap_comparison.py` | болид/HUD, интерактивный пелотон, независимые аналитические функции | **В Preview**; функциональные порты ещё не подключены | сохранить компоненты, API contracts |

Границы проверки: это инвентаризация обнаруженных возможностей по исходникам, не исчерпывающий E2E-аудит каждого состояния. До выпуска нужно дополнить полную матрицу фактическими проходами на Windows + PS5 + старом Data/.

## 3. Архитектурное решение ADR-090-001 (TO-BE)

```mermaid
flowchart TD
    E["Windows launcher / signed update"] --> H["ARE 0.9 production application host"]
    H --> S["AppShell090 — view only / navigation"]
    H --> C["Application context: active profile, session, source"]
    H --> P["ProfileSessionPort"]
    H --> R["RecordingReplayPort"]
    H --> F["FeedbackPort"]
    H --> T["TelemetryPort"]
    H --> A["AnalysisPort"]
    P --> PS["v0.8.4 profiles.ProfileStore + onboarding"]
    R --> RP["v0.8.4 replay.Archive/load + bookmarks"]
    F --> BR["v0.8.4 bug_reports + diagnostics + UI"]
    T --> UDP["validated UDP decoder/receiver, one port owner"]
    A --> ST["v0.8.4 strategy + 0.9 pure analytics"]
    S --> V["0.9 UI widgets: Race Control car/HUD, Peloton, Replay"]
    C --> V
```

**Принципы, обязательные для реализации:**
1. **ONE production entrypoint, ONE active ProfileStore, ONE telemetry receiver, ONE recording coordinator.** `ci/preview_live_090.py` остаётся только QA-приложением и никогда не подменяет production host.
2. **Views are passive.** Canvas, Treeview и другие экраны получают immutable/copy snapshots и явные callbacks от host; никаких собственных socket, SQLite, GitHub CLI внутри view.
3. **Стабильный контекст владельца.** Identity связывается с записью до первого сохранённого пакета. Смена профиля при активной записи запрещена. При успешной смене обнуляем старые live/replay/analysis snapshots и подписки.
4. **Повторно использовать рабочие модули.** Первые адаптеры оборачивают `ProfileStore`, `choose_profile`, `show_report_dialog`, `Archive`, `load(clean=True)`, `bookmarks`, `strategy`; не писать второй набор storage/replay.
5. **Explicit capabilities.** В v0.9 кнопки «Сменить профиль»/«Сообщить об ошибке» показывать **только с реально подключённым callback**, и никаких заглушек в production. READ-ONLY Preview маркируется отдельно и не объявляется полным релизом.
6. **Single source of truth for telemetry.** Новый `LiveAccumulator090` и существующий `race.decode` должны пройти fixture parity, иначе не заменять production decoder. Реальные пакеты и синтетика имеют разные метки происхождения.
7. **No silent data migration.** Любая схема обновления Data/ — отдельный подписанный, обратимо-тестируемый этап с backup и отказом при неизвестной схеме; ZIP/SQLite старых профилей неизменны.
8. **Модульная навигация.** `SectionRegistry090` используется для новых страниц без правок монолита; старые пользовательские сценарии мигрируют по одному с реальными host callbacks.
9. **Compatibility/Release gate.** Windows 11 manual app, live UDP, Replay, ProfileStore, feedback, signed launcher update+rollback, old data hashes and full CI. Изолированные 434+ unit или preview EXE недостаточны.

## 4. Реальный маршрут внедрения (release gates)

| Gate | Изменение | Условие приёмки |
|---|---|---|
| G0 — Snapshot | Снимок стабильного тега `v0.8.4` + production host paths + matrix P01–P16 | документирован, релиз остаётся нетронут |
| G1 — Host boundary | `app_host_090` на базе текущей production функции; не запускать второй recorder; callback ports для профилей/ошибок | обе кнопки реально работают с постоянным хранилищем; два профиля на временном Data |
| G2 — LIVE+record | Новая 0.9 визуализация подключена к единому валидированному LIVE и архивированию | PS5/симуляция, один socket, запись+потеря сигнала+ошибка ownership |
| G3 — Replay+Strategy | Существующий Replay, закладки, экспорт/импорт и стратегия доступны из новой навигации | profile ownership, flashback, seek, 1/2/5/10, LIVE→Replay→LIVE |
| G4 — UX | Плотность Race Control + premium dark Peloton не хуже 0.8.4, визуальный эталон принят пользователем | Windows 100/125/150% DPI, resize, 20 строк, LIVE |
| G5 — Distribution | signed full app, Launcher upgrade/rollback, no user Data mutations, read-only smoke | verified whole-app EXE and user approval |

Ни один Gate не может быть отмечен PASS без конкретных тестов и демонстрации; сначала G1–G3, а затем G4–G5. Если G0 выявляет отсутствующие функции, расширить матрицу, не допуская удаления из roadmap.

## 5. PR и ответственность

- [#67](https://github.com/OldDubcev/AI-Race-Engineer/pull/67): `integration/are-090-release-candidate` → `main` — **замороженный релизный гейт, НЕ merge**; не содержит полного latest UI/LIVE.
- [#81](https://github.com/OldDubcev/AI-Race-Engineer/pull/81): `feature/are-090-race-control-peloton-fidelity` → `feature/are-090-simulated-udp` — **не production**; содержит нынешний рабочий компонент Race Control/Peloton и тесты.
- [#82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82): canonical parity blocker; [#80](https://github.com/OldDubcev/AI-Race-Engineer/issues/80): UX/design blocker.
- Все исторические stacked PR и базовые отдельные инициативы описаны в `docs/ARE_090_PR_PORTFOLIO.md`. **Не merge в main, не тегировать релиз, не загружать новых EXE пользователю во время сбора багов.**

## 6. Повторно используемые модули без переписывания

**Оставляем бизнес-логику:** `app/profiles.py`, `app/profile_portability.py`, `app/replay.py`, `app/storage.py`, `app/bookmarks.py`, `app/strategy.py`, `app/bug_reports.py`, `app/diagnostics.py`, `app/screenshots.py`, `app/session_metadata.py`, `client/update_crypto.py`, `client/update_center.py`, `client/launcher_host.py`, `client/manager.py`. Сохраняем их API и регрессии, меняем только при доказанном дефекте и отдельном тесте.

**Рефакторим на границе ответственности:** `app/race.py` сейчас одновременно содержит Tk UI, socket UDP, recorder, Replay, source/identity lifecycle и стратегию (проверено: ~594 строк). В v0.9 выносится orchestration в host/ports **поэтапно**, без удаления поведения; legacy race.py остаётся golden reference.

**Мигрируем только визуальный слой:** `app/ui/app_shell_090.py`, `app/ui/car_schematic_090.py`, `app/ui/live_screens_090.py`, `app/ui/section_registry_090.py`, `assets/`. Цвета и контраст Пелотона должны учитывать Tk `ttk.Style` родительской темы; на Windows header сейчас белый (доказано пользовательским скриншотом).

**Не утверждаем до дополнительного аудита:** эквивалентность обоих UDP-декодеров, performance improvement Replay, полностью рабочий профильно-зависимый Replay в production 0.9, безошибочный Launcher 0.9. Для них нужны новые fixture и integration tests.
