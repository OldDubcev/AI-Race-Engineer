# CURRENT PRODUCTION STATUS — 22 December 2026

**Published:** [ARE 0.9.3](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.9.3), Launcher 2.0.1, standalone Voice Engine Ruslan 1.0.0. Signed install/rollback [PASS](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/51106019219); release [published](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/51108718245). One-way offline Russian radio is shipped; text Q&A on a completed race, shared post-race analytics and evidence links remain target v1.0 work. Real-race evaluation of approved voice is post-release. See [current G1–G5 roadmap](ARE_V1_DEVELOPMENT_ROADMAP_G.md). The following earlier production snapshots are historical.

---

## CURRENT PRODUCTION STATUS — 12 December 2026

**Published:** [ARE v0.8.4](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.8.4) including frozen Launcher 1.8.0. [PR #36](https://github.com/OldDubcev/AI-Race-Engineer/pull/36) merged to main; official [release Actions #48996533025](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/48996533025) completed 4/4 jobs SUCCESS, six release assets uploaded. This supersedes WIP status below.

**Human acceptance:** Windows 11 / PS5 real-user testing PENDING; v0.8.3 is the last fully user-accepted release. [Windows checklist](ACCEPTANCE_V08_QOL_IDENTITY.md), [tracking #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31) remains open until user QA.

**Upgrade:** frozen Launcher 1.7.0 cannot self-update. Download *entire* AI-Race-Launcher-v0.8.4-Windows.zip from private official release, extract into a NEW folder, retain old folder and profile backup for rollback, and run Launcher 1.8.0. Signed Race Control bundle update may then proceed with explicit consent. FEAT-001 binary self-update stays open.

**Bug:** BUG-015 #35 CI hang/packaging issue closed after bounded historical-launch smoke, Pillow and dynamic module bundling fixes. Original CI run #48992288865 was manually cancelled; official v0.8.4 release CI completed SUCCESS.

---

## v0.8.4 release integration — ARE QoL & Identity

- User approved grouped feature release and Option B brand, and requested production deployment. Release code assembled in `release/v0.8.4-integrated` from latest `main`, with app/version.json 0.8.4 and aligned core app/manager. User's old v0.8.3 profile and Replay acceptance are preserved.
- WIP source was validated by independent GitHub Actions workflow: Ubuntu/Windows test suite and PyInstaller frozen app/Launcher smoke PASS; official signed publish workflow still to run on merged release commit.
- New v0.8.4 needs frozen **Launcher v1.8.0** because Pillow image handling isn't present in old frozen v1.7.0. Binary self-update FEAT-001 is **not implemented**; deliberately require explicit safe manual upgrade to a new extracted folder first, preserve old executable for rollback.
- [Detailed release notes](release-notes/v0.8.4.md) and [Windows acceptance checklist](ACCEPTANCE_V08_QOL_IDENTITY.md) document missing human PS5 test, privacy and signed update gating. Close individual FEAT/BUG Issues only after evidence, not CI alone.
- Branch source and release notes do not themselves mean tag was published. Final release job needs to complete before users install v0.8.4.

---

## CURRENT APPROVED SCOPE — v0.8.x QoL & Identity (12 Dec 2026)

- **Latest released, Windows-user-accepted:** v0.8.3 (BUG-014 4/4 PASS). Earlier acceptance v0.8.1 cumulative 16/16, follow-up 8/8; prior v0.7.3 11/11 and v0.7.4 6/6 preserved.
- **Next grouped release working label:** v0.8.4 (NOT published); tracking [Issue #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31) and [Release plan](RELEASE_PLAN_V08_QOL_IDENTITY.md).
- **New approved Issues:** FEAT-005 [Replay bookmarks #25](https://github.com/OldDubcev/AI-Race-Engineer/issues/25), FEAT-006 [last completed lap #26](https://github.com/OldDubcev/AI-Race-Engineer/issues/26), FEAT-007 [UDP health #27](https://github.com/OldDubcev/AI-Race-Engineer/issues/27), FEAT-008 [library cards #28](https://github.com/OldDubcev/AI-Race-Engineer/issues/28), FEAT-009 [UI polish #29](https://github.com/OldDubcev/AI-Race-Engineer/issues/29), FEAT-010 [brand + ICO #30](https://github.com/OldDubcev/AI-Race-Engineer/issues/30).
- **Open carryover:** BUG-012 #14, FEAT-003 #15, FEAT-004 #19, FEAT-001 #23 (frozen launcher binary self-update). FEAT-002 #24 shipped and closed. Draft PR #22 contains partial implementation but is not merged/released.
- **Release rules:** all new bugs/features need permanent BUG-/FEAT- Issue; one meaningful feature-batched release rather than microtags. [Combined acceptance](ACCEPTANCE_V08_QOL_IDENTITY.md), [Brand brief](BRAND_IDENTITY_BRIEF.md), [Issue policy](ISSUE_TRACKING_POLICY.md). The design is strict but friendly and must preserve deployed UI layout.
- **Non-goals:** Intelligence Dashboard v0.9, setup engineering, local AI and voice are deferred.

---
## BUG-014 — Windows user acceptance complete (12 Dec 2026)

- **4/4 PASS**, no errors: Ctrl+A all three fields (Russian + English), Ctrl+V replaces selection exactly once, right-click «Выделить всё». [BUG-014 / Issue #20](https://github.com/OldDubcev/AI-Race-Engineer/issues/20) closed after real user acceptance of v0.8.3.
- Earlier baseline **v0.8.1 16/16 PASS**, additional **v0.8.1/v0.8.2 8/8 PASS**, v0.7.3 11/11, v0.7.4 6/6 preserved. Separate BUG-012 and pending FEAT-003/004 not marked accepted.
- Product policy: no new microrelease; batch next changes with useful features and QA.

## Cumulative v0.8.1 acceptance clarification — 16/16 PASS

The eight additional user checks contain **all five previously untested** v0.8.1 checklist items plus three BUG-013 regression checks. Accordingly, the original v0.8.1 checklist is now **16/16 PASS**, and the follow-up is **8/8 PASS**. None of the original five remain untested. The newly reported Ctrl+A failure is **BUG-014**, a distinct issue outside those passed tests.

## Additional main-PC Windows acceptance & BUG-014 (12 December 2026)

- **8/8 PASS** in additional v0.8.1/v0.8.2 acceptance: automatic update check does not freeze, version list and earlier version launch, rollback with temporary profile, no personal SQLite in EXE folder, BUG-to-registry link, and three text Ctrl+V/Shift+Insert/context-menu paste checks. Earlier **11/16 PASS** and v0.7.3 11/11, v0.7.4 6/6 preserved; all five previously unchecked base items were explicitly passed, so original checklist is now 16/16 PASS.
- BUG-013 is user-accepted as fixed in v0.8.2. **BUG-014** new user-reported Ctrl+A missing in bug-report form; linked to [Issue #20](https://github.com/OldDubcev/AI-Race-Engineer/issues/20). v0.8.3 signed release and Windows EXE assets published; Linux/Windows unit and frozen EXE CI PASS; Windows user acceptance pending.
- BUG-012 windows console flashes still open. FEAT-003 screenshot clipboard and FEAT-004 lightweight diagnostics not implemented.

## Основной ПК — обновление пользовательской приёмки v0.8.1

- **11 PASS / 0 FAIL / 5 не проверено** из 16; подтверждены локальные и приватно отправленные REPORT без дубликатов. [Issue #17](https://github.com/OldDubcev/AI-Race-Engineer/issues/17) закрыта как тестовый отчёт, BUG-код не присваивается.
- Оставшиеся проверки (автопроверка обновлений, старые версии, откат, расположение SQLite и связь BUG-кода после триажа) остаются неиспытанными. История с одной версией на новом ПК может быть пустой.
- Новый запрос [FEAT-004](https://github.com/OldDubcev/AI-Race-Engineer/issues/19): автоматическая подготовка ограниченной диагностики к отчёту с предпросмотром, маскировкой чувствительных сведений, явным opt-in для UUID/SQLite/сырой телеметрии и приватной доставкой. Пока не реализована.

## BUG-013 text Ctrl+V — v0.8.2 candidate

- Пользователь сообщил, что в форме баг-репорта не вставляется даже обычный текст через Ctrl+V. Открыта [Issue #16](https://github.com/OldDubcev/AI-Race-Engineer/issues/16) и назначен постоянный BUG-013. Патч связывает вставку с физической клавишей V независимо от русской раскладки, добавляет Shift+Insert и контекстное меню. Подтверждение на Windows ожидается.
- FEAT-003 (скриншот через Ctrl+V) пока **не реализована**, её нельзя считать исправленной этим патчем. BUG-012 также остаётся открытым.

## Main Windows PC / v0.8.1 live acceptance (user report, 12 Dec 2026)

- Main PC Launcher and Race Control started; laptop profile imported and Replay works. **Detailed checklist 7 PASS, 0 FAIL, 9 untested**. Earlier v0.7.3 11/11 and v0.7.4 6/6 acceptance preserved.
- **BUG-012**, [Issue #14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14): console GitHub CLI windows flash during launcher startup update checks; unwanted UX behavior, not yet fixed. Automatic check status itself remains untested.
- **FEAT-003**, [Issue #15](https://github.com/OldDubcev/AI-Race-Engineer/issues/15): optional screenshot attachment in bug report with local preview, privacy controls and explicit private submission. Not implemented.
- Single installed version on new PC means older-version list can correctly be empty. Rollback and historic-version launch not tested and should not be forced on the sole real profile.

## Frozen Launcher (v0.8.1 signed source + Windows launcher assets published; user acceptance pending)

- Implemented frozen Launcher.exe (PyInstaller onedir) with embedded Python, bootstrap key, signed first-install from private GitHub, historical version runner and frozen updater process integration. CI verifies `--healthcheck`, archived game app and installed manager from the launcher EXE without user SQLite.
- Launcher UI modules update via existing signed bundle; **launcher bootstrap EXE binary itself does not yet self-update**. Signed runtime binary upgrade and fresh-main-PC manual acceptance are the next 0.8.x gate.
- Race Control bug reports now use local persistent queue, retry, explicit private Issues via GH CLI, and official BUG codes only after central triage.

## v0.8.x Launcher & Bug Pipeline (first milestone v0.8.1 released; binary-runtime update pending)

- User requires main PC to become primary within 0.8.x. Version Manager must be a Launcher with old versions, signed updates for both launcher and app, automatic background check and rollback; needs an actual frozen launcher and safe independent binary updater before acceptance.
- «Сообщить об ошибке» prototype now in Race Control: offline REPORT receipt, opt-in private GitHub Issue via authenticated CLI. Permanent BUG-NNN assigned on triage and logged in docs/BUG_REGISTER.md; history BUG-003–011 retained.
- No chat push delivery, anonymous GitHub access or automatic telemetry upload; a friendly no-GitHub-account submission path needs additional secure backend work.
- Architecture and blockers: docs/LAUNCHER_AND_FEEDBACK_V08.md. This work is in a draft branch, not yet available via Version Manager.

## v0.8.0 — Race Control + portable EXE (released; user acceptance pending)

- v0.7.4 accepted 6/6 without defects, export 760 MB in 30 seconds; v0.7.3 accepted 11/11.
- Race Control: added explicit LIVE UDP / Replay status in dashboard while retaining telemetry and strategy behavior.
- Windows EXE: independent PyInstaller onedir release ZIP without console/BAT/CMD, version and smoke-test bundled; CI on Windows/Linux and real frozen EXE healthcheck passed. GitHub Release includes ZIP and SHA-256. User Data persists independently in LOCALAPPDATA.
- Portable EXE is **not Authenticode-signed**, has no independent update mechanism and is not yet accepted on the second PC. SHA-256 is for file integrity. Existing Version Manager signed source bundle remains.

## v0.7.4 (подписанный релиз опубликован; приёмка Windows не завершена)

- v0.7.3 прошла 11/11 пользовательских проверок; обнаружены два UX-дефекта: экспорт Replay требует предварительно открыть запись, а сжатие профиля при активном Replay может очень долго показывать одно сообщение.
- В кандидат v0.7.4 внесены: экспорт выбранной записи без просмотра, корректная неактивная кнопка, автоматическая пауза Replay при переходе в гараж, порционный ZIP с видимым объёмом и ограничение времени SQLite backup. Проверка Windows пользователем впереди.

# AI Race Engineer — инженерный статус

**Обновлено: 12 декабря 2026 года.** **v0.7.1** опубликована и частично принята пользователем (19/25 расширенных проверок): подтверждены сохранность, Legacy, Replay, экспорт ZIP и импорт как копии. **v0.7.2** опубликована в подписанном релизе; пользовательская Windows-приёмка ещё впереди. Шесть проверок ещё не выполнены.

## Реализовано и проверено

- F1 25 2026 UDP, базовая телеметрия, LIVE, пелотон, сохранение SQLite, Replay, очистка Flashback, аналитика топлива/шин.
- v0.5.1: имена участников сохраняются при уменьшении списка после сходов; пользователь подтвердил.
- v0.5.2: Version Manager 1.6 принимает подписанный старый протокол v1 и модульный v2; пользователь подтвердил 6/6 проверок на Windows.
- v0.6.0: независимые UUID профилей и инженеров в новом `Data/registry.sqlite` (schema 1), отдельные каталоги `Data/profiles/<uuid>/recordings` для новых заездов, фиксируемый владелец, выбор/редактирование инженера, имя в аналитике вместо жёсткого «Владимир», единый премиальный тёмный UI-каркас.
- v0.6.0: старые гонки оставлены в Legacy/Не привязано, по умолчанию скрыты от личного архива; никаких изменений исходной SQLite и никаких переносов/присвоений автоматически.
- v0.6.0: Pull Request #4 прошёл **140 unit tests на Windows и Linux**, финальный GitHub Actions успешно создал подписанный релиз `v0.6.0`. GUI реально на пользовательском ноутбуке и настоящий UDP на PS5 ещё не испытаны.
- v0.6.1: обратимое удаление профиля через точный ввод имени, восстановление исходных UUID/инженера/сессий без удаления файлов, UI-пояснения характеров и будущих реплик. **152 теста Windows/Linux PASS; пользователь подтвердил 5/5 проверок**.


## Реализовано в v0.7.0/v0.7.1, частично принято пользователем

- Новые таблицы `legacy_assignments` и `legacy_reserved` (в том же SQLite user_version=1) закрепляют старые гонки за человеком без перемещения или изменения исходных файлов и не дают повторно использовать историю удалённого профиля.
- Replay показывает личные и подтверждённые Legacy-записи; чужие прикреплённые Legacy не открываются из диалога выбора файлов.
- `profile_portability.py` формирует отдельный ZIP профиля из проверенных SQLite backups, инженера и метаданных с SHA-256; импорт поддерживает исходный UUID, отдельную копию и строгий merge одного и того же UUID.
- Принудительного связывания по имени игрового гонщика/команде нет. Нет облака, шифрования архива, новых гоночных алгоритмов и физического удаления истории.
- **Текущий статус:** v0.7.1 установлена пользователем на Windows 11, 19/25 проверок пройдено. На экспорте ZIP около 700 МБ пользователь заметил ~20 секунд «Not responding»; созданные копии имели одинаковые имена.
- **Патч v0.7.2 (опубликован):** рабочий поток с индикатором этапов, уникальные имена копий, отображение дат/UUID и атомарное переименование без изменения записей. Физический перенос между двумя ПК планируется на v0.8.0. Подробнее: [Profile Data & Migration](PROFILE_DATA_V070.md).

## Не реализовано

- Физический перенос между двумя ПК ещё не проверен; отдельные негативные сценарии ZIP, merge и восстановления остаются в приёмке v0.7.x.
- Распознавание карьеры/GP/My Team, R&D и CarSpec, расчёт сетапа FP и полноценное Setup Laboratory.
- Завершённый редизайн внутренних LIVE/пелотон/аналитика/Replay/Version Manager. В v0.6 обновлены **каркас, первичный профильный интерфейс и основные общие стили**, внутренние панели остаются поэтапным UX-планом.
- Настоящее окно пит-стопа, полноценные SC/VSC/соперники, отработанные setup-тесты.
- Локальная LLM, полноценная долговременная память, русский голос, динамическое командное радио, интеллектуальный разбор всего уикенда.
- Опциональная платная OpenAI API-интеграция запланирована **после полностью бесплатного и офлайн v1.0**.

## v0.7.3 (подписанный релиз опубликован; приёмка Windows не завершена)

- Разделены название профиля и имя пилота (не меняется UUID); перенос названия через `are-profile-v2` при сохранении чтения старых v1 ZIP.
- Общая неблокирующая загрузка Replay и единые операции ZIP для Replay/Legacy, остаётся необходимость Windows-приёмки.
- История советов инженера / долговременная память не реализованы. Файл переноса не может содержать эти будущие данные.

## Следующая приёмка

**v0.7.2 / Windows 11:** [Обновлённая приёмка переноса, владения и Replay](PROFILE_ACCEPTANCE_V070.md). До пользовательских проверок v0.7.2 не считается принятой. Ожидаемые результаты: два независимых пилота и инженера, сохранность после перезапуска, Legacy отдельно, корректные имена в стратегических репликах, отсутствие потери старых гонок, поддержка rollback. По возможности короткая FP-проверка новой записи вместо полной гонки.

## Следующий этап

После полного принятия v0.7.x — v0.8.0 Race Control UI и первый Windows EXE (отдельная сборка и проверка между ПК). Далее — редизайн Analysis, Replay/Manager по этапам, а затем Career Context, Setup Lab, память/голос, v1.0.

- [Roadmap](../ROADMAP.md)
- [Подробный план поставки и регресса](UI_PROFILES_ROLLOUT.md)
- [Архитектура профилей](PROFILE_ARCHITECTURE.md)
- [Игровые контексты и будущая совместимость](GAME_CONTEXT_AND_COMPATIBILITY.md)

## Правила DREAM TEAM ENGINEERING

1. Не выдавать идею за реализацию.
2. Не объявлять тест успешным до запуска.
3. Не придумывать телеметрию, биографию и историю инженера.
4. Не жертвовать стабильностью ради дизайна.
5. Stable только после реальной приёмки.
6. Все ошибки видимы без чтения исходного кода.
7. Защита данных, неразрушающие backup/миграции важнее скорости.
8. Диагностика понятна без программирования.
9. История пилота независима от версии приложения.
10. Отдельные профили не смешивают записи, модели и память.
11. Версии имеют понятные SemVer-номера и изменения.
12. Никакой фоновой разработки между сообщениями.

*In data we trust.*
