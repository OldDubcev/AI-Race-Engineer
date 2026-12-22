# AI Race Engineer — актуальный roadmap (22.12.2026)

**ARE ML LAB (согласовано 22.12.2026):** [дорожная карта ML-1–ML-7](docs/ARE_ML_LAB_ROADMAP.md) · [#168](https://github.com/OldDubcev/AI-Race-Engineer/issues/168). Исследование внешних датасетов, обучение и сравнение с правилами — без блокирования v1.0. Основной тестовый ПК: Intel Core i5-12400, RTX 4060 8 ГБ VRAM, 32 ГБ RAM; HP ProBook — дополнительная проверка ограниченных ресурсов.

**Стабильные версии:** [ARE 0.9.3](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.9.3), Launcher 2.0.1, Voice Engine Руслан 1.0.0. **[Актуальный путь к целевой v1.0 и оставшиеся критерии G1–G5](docs/ARE_V1_DEVELOPMENT_ROADMAP_G.md)** · [краткая карта](docs/ARE_G1_G5_SIMPLE_GUIDE_RU.md).

Главный незавершённый продуктовый блок — RACE ANALYTICS: доказательный послегоночный брифинг, текстовый Q&A, переходы к данным в Replay Studio; общий аналитический домен, полнота LIVE-инженера, gate стабильных имён модулей и финальная QA. Односторонняя голосовая связь уже выпущена в 0.9.3; не откладывается до v2.0. Распознавание речи и двусторонний голосовой диалог не реализованы и требуют отдельного решения. Исторические планы, версии и статусы ниже сохраняются как архив, а не текущие обязательства.

---

> **ARE 0.9.1** готовится к Windows-приёмке. Следующие этапы — достоверность и перемотка Replay на Bahrain, профили и папка данных на чистой установке и при обновлении, подписанный кандидат и проверка отката. [Трекер #117](https://github.com/OldDubcev/AI-Race-Engineer/issues/117) · [Матрица проверок](docs/ARE_091_BUG_TRIAGE_20261216.md#состояние-подготовки-19122026)

> **Launcher 1.8.4** опубликован 17.12.2026. Сборка прошла проверку версии и Tk-интерфейса, совместимости с подписанным ARE 0.9.0 и поставки подписанного ZIP. Владелец подтвердил версию, заголовок и ручную проверку обновлений. [Релиз 1.8.4](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v1.8.4) · [Закрытый BUGARE #135](https://github.com/OldDubcev/AI-Race-Engineer/issues/135)

> **Launcher 1.8.3 — релиз опубликован 16.12.2026:** [официальный signed Windows Release](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v1.8.3). Включены отдельное самообновление и кнопка ручной проверки, корректная версия frozen EXE, хранение текущей + предыдущей **управляемых** копий Launcher. GitHub Actions подписал полный пакет Ed25519 и проверил его на Windows вместе с настоящим ARE 0.9.0. Внешние ZIP папки не удаляются, никакого изменения записей/профилей/архива приложения. Первоначальный переход с 1.8.2 — ручное скачивание полного ZIP.

> **Launcher 2.0** вошёл в `main` и проходит отдельную приёмку. До выпуска нужно проверить подписанное обновление, ярлык, откат и новый интерфейс на Windows. [Редизайн #127](https://github.com/OldDubcev/AI-Race-Engineer/issues/127) · [Самообновление #23](https://github.com/OldDubcev/AI-Race-Engineer/issues/23)

> **Launcher #14 maintenance:** проверить все дочерние процессы (gh, PowerShell, app, worker, selftest, relaunch) с `CREATE_NO_WINDOW`, а затем real Windows process trace на новой версии Launcher. [Документ и QA](docs/ARE_091_LAUNCHER_CONSOLE_WORKERS.md).

> **BUGARE #39 / maintenance:** при старом менеджере v1.7 и уже установленной ARE 0.8.4/0.9.0 загружать соответствующий **подписанный** bundle только для восстановления менеджера, не запускать downgrade приложения. [Контракт QA](docs/ARE_091_LAUNCHER_LEGACY_REPAIR.md).

> **Launcher bugs #14/#37/#39/#51 для 0.9.1:** [техническая ревизия и план Windows QA](docs/ARE_091_LAUNCHER_BUG_AUDIT_20261216.md). Проверка 1.8.2 как установленного продукта, явное исправление ярлыка/PowerShell в новом подписанном менеджере; не закрывать сбои startup/icon/legacy upgrade без реального PASS и не переупаковывать launcher-v1.8.2.

> **0.9.1 / BUGARE #120:** исправить раздвоение `%LOCALAPPDATA%` на чистой установке: единый каталог Launcher/ARE с `Data` внутри. Существующую изолированную 0.9.0 базу не удалять и не переносить молча; использовать прежний путь до явной миграции. [Технический план и QA](docs/ARE_091_LOCALAPPDATA_ROOT.md).

> **0.9.1 Replay crash fix #118:** сохранить результат worker до его чтения UI при burst seek по таймлайну/графикам/событиям; не ошибочно закрывать ReplaySession во время heartbeat owner check. [Технический аудит/QA](docs/ARE_091_REPLAY_BURST_SEEK_FIX.md). Нужен PASS CI и воспроизведение на реальной Bahrain, прежде чем закрывать #118.

> **0.9.1, подтверждённые баги:** [BUGARE triage 16.12.2026](docs/ARE_091_BUG_TRIAGE_20261216.md). Исправляем автоподстановку имени инженера #68, отдельно проверяем P0 Replay #93 и старые Windows/Launcher баги #14/#37/#39/#51 на реально установленном 1.8.2; #90/#92 и локальный UX #102 остаются контролируемыми рисками. Любой fix Launcher frozen EXE выпускается с новой версией Launcher; не смешивать G4/G5 фичи с maintenance-патчем.

> **ARE 0.9.1 · утверждённое удаление страниц макета:** убрать боковые разделы «Темп», «Разбор гонки», «Шины» без затрагивания LIVE RACE, Обзор, Пелотон, REPLAY STUDIO, профилей, записи, Launcher и старых ZIP. [Техническая фиксация](docs/ARE_091_REMOVE_MOCKUP_SECTIONS.md), [Issue #114](https://github.com/OldDubcev/AI-Race-Engineer/issues/114). Будущие G4/G5 LIVE ANALYTICS/RACE ANALYTICS строятся заново и не являются переименованием старых экранов. Это планируемая v0.9.1, не уже выпущенный релиз.

> **ТЕКУЩИЙ ПЕРЕХОД К НОВЫМ ФИЧАМ — 15.12.2026:** [Architecture Foundation Freeze](docs/ARCHITECTURE_FOUNDATION_FREEZE_20261215.md) определяет границы UI/LIVE/Replay/Analytics/Launcher и даёт **GO для разработки G4/G5**, но не для выпуска 1.0. Этапы аудита [#34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34), P0 достоверности [#93](https://github.com/OldDubcev/AI-Race-Engineer/issues/93) и cleanup production `*_090` в [#88](https://github.com/OldDubcev/AI-Race-Engineer/issues/88) остаются отдельными обязательствами по применимым gates. Это статусный документ, не изменение расписания или номеров релизов.

> **ДЕЙСТВУЮЩАЯ ПОЛИТИКА — 15.12.2026:** утверждён переход от монолитной 0.9.0 к компактной 0.9.0 и последующим 0.9.x. Актуальные правила, границы и реестр устаревших утверждений: **[DEVELOPMENT_AND_RELEASE_POLICY.md](docs/DEVELOPMENT_AND_RELEASE_POLICY.md)**. Исторические планы/QA-блоки ниже сохраняются как свидетельства, но не определяют новый release scope. Не merge/release без parity и приёмки.

---

## ARE 0.9.0 — synthetic F1 25 UDP stream / local QA without PS5 (13.12.2026)

Пользователь подтвердил на Windows ветку PR #78: **6 focused tests OK (0,441 с)** и **`Ran 403 tests in 26.005s; OK (skipped=2)`** (401 passed). Поскольку PS5 сейчас недоступна, создан **отдельный ограниченный по времени симулятор** `ci/simulate_f1_udp_090.py --simulate --seconds 120`, отправляющий тестовые пакеты 1/2/4/6/7/10 **только на `127.0.0.1:20777`**, с 20 водителями `SIM DRIVER XX`, изменением скорости/оборотов/шин/ERS/топлива/отрывов. Реальный сетевой приёмник и независимые LIVE-экраны тестируются через `ci/preview_live_090.py --listen --bind 127.0.0.1 --simulation`. В UI **обязательная видимая маркировка `СИМУЛЯЦИЯ`** в заголовке, статусе и на экранах Race Control/Peloton; имитацию нельзя считать реальными данными F1 25. Время/скорость отправки ограничены; без записи в профили, без Archive/SQLite и реальных данных.

Добавлены **8 автоматических тестов**, ожидаемая полная выборка **411** (403+8), но текущая ветка пока **не тестировалась Windows-пользователем**. Команды обоих PowerShell-окон, правила остановки и ограничения описаны в [docs/ARE_090_SIMULATED_UDP.md](docs/ARE_090_SIMULATED_UDP.md). **P0 #74 остаётся блокирующим:** симулятор не подтверждает реальную PS5, запись в профиль, `strategy.analyse`, engine/damage, безопасный LIVE/Replay, EXE/Launcher/CI. Подписанные 0.8.4 и утверждённые ассеты 0.9 не меняются.

---

## ARE 0.9.0 — actual PS5 LIVE preview source entrypoint, P0 #74 stage 3 (13.12.2026)

Пользователь подтвердил **8 targeted tests OK, full 397 tests in 28.317s OK (skipped=2)** на базе PR #77. Создана новая изолированная кандидатная ветка `feature/are-090-live-host-preview`: `ci/preview_live_090.py --listen` **явно** запускает единственный host-owned UDP 20777 receiver через `LiveTelemetryService090` и существующие независимые `RaceControl090` / `Peloton090` с подтверждёнными телеметрическими полями, единым обновлением Tk, честным статусом WAITING/LIVE/LOST/ERROR и завершением фонового приёмника при закрытии. **Без обращения к ProfileStore, без Archive/SQLite и записи на диск; запускать только после закрытия ARE 0.8.4 и других приёмников UDP 20777.** Добавлены **6 тестов** с FakeService/настоящим Tk (ожидаем 403 total, но Windows прогон новой ветки НЕ выполнялся). Инструкция и ограничения: `docs/ARE_090_LIVE_HOST_PREVIEW_STAGE3.md`.

**Не трактовать как готовый выпуск:** настоящее LIVE подключение PS5/игры пользователь ещё не подтвердил; в едином приложении нет управления профилями/записью, `strategy.analyse`, engine/damage и безопасного LIVE↔Replay. P0 #74 открыт; EXE/Launcher и облачный CI только после восстановления функционального паритета. Дизайн 0.9.0 заморожен, `main` и подписанные ARE 0.8.4 / Launcher 1.8.1 нетронуты.

---

## ARE 0.9.0 — modular LIVE consumer screens / P0 #74 stage 2 (13.12.2026)

Пользователь подтвердил предыдущий LIVE core PR #76 на Windows: **10 targeted tests OK (0,040 с)**, полный **389 tests in 25.293s, OK (skipped=2)** (387 PASS). Поверх него созданы независимые модули `app/live_presenters_090.py` (чистые проверенные проекции `LiveSnapshot090` для скорости, оборотов, передачи, топлива, ERS, шин, времени круга и пелотона; отсутствие данных не подменяется нулём/выдумкой) и `app/ui/live_screens_090.py` (`RaceControl090`, `Peloton090`, один общий Tk таймер для обеих проекций, регистрация через `Section090`). Рендер при пропадании сигнала очищает показатели и строки. Новые разделы добавлены **без правок центрального `AppShell090`**, UDP-ресивера и исторических подписанных файлов. Добавлены **8 тестов** с настоящими Tk-виджетами и чистой моделью, ожидаемый общий набор **397**; ветка ещё **не прошла Windows**. [Стадия LIVE 2](docs/ARE_090_LIVE_CONSUMERS_STAGE2.md).

**Не считать P0 #74 закрытым:** нет связанного с реальной игрой production host, регистрации/записи за активным профилем, проверки живых UDP-пакетов на PS5, состояния повреждений/двигателя, рекомендаций инженера `strategy.analyse`, безопасного LIVE/Replay переключения или 0.9 EXE. Не merge/не release до соответствующих проверок. Функции и внешний вид старой ARE 0.8.4 / Launcher 1.8.1 нетронуты.

---

## ARE 0.9.0 — LIVE telemetry domain core / P0 #74 stage 1 (13.12.2026)

Пользователь подтвердил локальный Windows PASS новой расширяемой архитектуры PR #75: **7 targeted OK (0,486 с), полный `Ran 379 tests in 25.247s; OK (skipped=2)`** (377 PASS). Следующий этап P0 #74: добавлены независимые `app/live_protocol_090.py` (проверенный F1 25 2026 UDP decoder для пакетов 1/2/4/6/7/10, `LiveAccumulator090` с защитой от устаревших измерений, обнулением при смене сессии, копируемыми `LiveSnapshot090`) и `app/live_service_090.py` (явный единственный host-owned UDP 20777 receiver с background thread, `latest()` без Tk, `invalidate()`, `close()`, не стартует при импорте). Добавлены **10 тестов** с синтетическими пакетами и mock UDP (без реального порта и без пользовательских данных), ожидаемый общий набор **389**, но НОВАЯ ВЕТКА ЕЩЁ НЕ ПРОШЛА Windows тестирование. [Подробности: LIVE domain stage 1](docs/ARE_090_LIVE_DOMAIN_STAGE1.md).

**Не заявлять восстановления LIVE функциональности:** пока это только слой получения/нормализации данных; Race Control, Peloton, Tyres, `strategy.analyse`, профильная регистрация/recording lifecycle, настоящий запуск F1 25/PS5 ещё должны быть подключены к новой архитектуре и проверены. Изменений `app/race.py`, `app/replay.py`, `app/version.json` (подписанный 0.8.4) и Launcher 1.8.1 нет. Дизайн 0.9.0 заморожен. До восстановления LIVE parity (#74) выпуск и EXE-упаковка в качестве финального релиза заблокированы.

---

## ARE 0.9.0 — расширяемые разделы без правок ядра / architecture gate (13.12.2026)

По прямому требованию пользователя новые разделы и их наполнение должны добавляться **как независимые feature-модули**, без переписывания `race.py`, общего UDP-движка, центрального окна или произвольного Canvas-рисования. Выявлен и устранён первый архитектурный барьер: `layout_contract.SECTIONS` уже включает `peloton` и `diagnostics`, но `AppShell090` жёстко ограничивал меню семью пунктами и позволял `register_screen` только для существующих ключей. Добавлены `app/ui/section_registry_090.py` (`Section090`, независимый `SectionRegistry090`, validation/capability gating), `AppShell090.add_section` и общая фабрика навигации `_mount_nav_section`. Новый feature теперь подключается через отдельную Tk screen factory + разрешённую графическую PNG-иконку, при отсутствии подтверждённой capabilities остаётся нейтральная заглушка без ложных LIVE-данных. **Существующая утверждённая композиция из 7 разделов, Replay и картинок не меняется.**

Добавлено **7 новых тестов** с настоящим Tk-монтажом «Пелотона» и reject-case, ожидаемая полная обнаруженная выборка **379** (до подтверждённого Windows запуска; НЕ PASS). [Архитектурный контракт](docs/ARE_090_MODULAR_SCREEN_ARCHITECTURE.md). Это только первая основа для последующего host-owned `LiveTelemetryService`, отдельных модулей Peloton/Race Control/Engineer и восстановления критического #74; **LIVE ещё не реализован**, релиз и EXE заблокированы до полной функциональной приёмки. Подписанные ARE 0.8.4 / Launcher 1.8.1 и `main` не менялись.

---



### Windows real F1 25 A/B comparison acceptance — PASS (13 Dec 2026)
User ran target test `test_090_measured_lap_selector.py`: **`Ran 8 tests in 0.256s; OK`**. Full Windows 11 local suite: **`Ran 372 tests in 27.187s; OK (skipped=2)`** (370 passed, 2 skipped, zero failures/errors). User supplied a real screenshot of the separate **0.9.0-dev · ОФЛАЙН REPLAY** dashboard with 28 measured laps, best **1:33.492**, and functional native Combobox selectors for measured **lap A #5 = 1:34.125**, **lap B #27 = 1:34.740**. UI displays **`Круги 5 / 27: 0.615 с · круг A быстрее`**, matching 94.740 − 94.125 = +0.615 seconds. Proven manual Windows acceptance: measured-only A/B selector, correct sign and text, no fabricated sectors. This is **source-run offline replay, not live race or distributable EXE**. All styling remains frozen, no changes to signed 0.8.4 / Launcher 1.8.1. Next blockers: production lifecycle / secure active-writer policy, 0.9 EXE packaging and launcher compatibility, DPI and hosted CI. Release authorization still separate.

## ARE 0.9.0 — выбор двух реальных кругов в Replay / FEAT-014 UI (13.12.2026)

После Windows PASS **364 tests / OK (skipped=2)** и фактического офлайн-просмотра собственного F1 25 Replay (**28 измеренных кругов, лучший 1:33.492**) реализован следующий функциональный пункт: карточка **«Сравнение кругов»** содержит реальные `ttk.Combobox` **«Круг A / Круг B»**, доступные только при минимум двух проверенных завершённых кругах. Предлагаются только измеренные номера/времена из уже загруженной очищенной записи; дельта (`B-A`) показывается с точностью до 0.001 с, две одинаковые/чужие/отсутствующие записи не принимаются. `app/ui/lap_pair_selection_090.py` — чистая функция без диска, повторной загрузки, профилей и SQLite; выбор немедленно отражается в графической карточке, но не сохраняет состояние. Утверждённое расположение 7 карточек, логотип, PNG-ассеты, интерфейс Launcher и старый `app/race.py` не менялись. Ранее введённая статическая демо-дельта сохранена.

Добавлены **8 тестов** с чистыми измеренными моделями и Tk event behavior, ожидаемый общий набор **372** теста до локального Windows прогона (не заявлен как PASS). [Спецификация и проверка](docs/ARE_090_LAP_SELECTOR.md). Остаются обязательными: проверка на реальной записи, production host/writer-policy, отдельная Windows EXE-сборка v0.9.0, DPI и hosted CI после сброса квоты. `main`, подписанный `replay.py`, текущая ARE 0.8.4 / Launcher 1.8.1 нетронуты.

---



### Real F1 25 Replay on Windows — user-confirmed PASS (13.12.2026)
Пользователь подтвердил на настоящем **завершённом Replay F1 25** (офлайн-запуск отдельного source-run интерфейса v0.9.0-dev) успешную загрузку в утверждённый дашборд: **28 измеренных завершённых кругов**, отображаемый лучший круг **1:33.492**, статус `REPLAY · измеренные времена кругов`; пользователь предоставил реальный скриншот. Проверка нового офлайн-адаптера: **`Ran 8 tests in 1.002s; OK`**. Полный локальный набор Windows: **`Ran 364 tests in 23.991s; OK (skipped=2)`** (362 pass, 2 skipped). Это пройденный этап **реальных данных (только офлайн/read-only)**, а не только синтетический тест; сохранённое право доступа относится к активному профилю. Пиковые времена на графике не трактуем как пит-стопы без данных. Сравнение кругов пока без выбранной пары; доступность шин, секторов, telemetry/speed и контекста трассы не доказана — UI верно показывает отсутствие данных.

**Оставшиеся обязательные релизные задачи:** интерактивный выбор двух измеренных кругов, связь с живым хостом и проверкой активного писателя, аудит TOCTOU, отдельная Windows EXE-сборка v0.9.0 с реальными PNG/ICO, DPI 100–150%, hosted GitHub CI после восстановления квоты и явное согласование публикации. Подписанный `app/replay.py` предыдущего релиза, установленная ARE 0.8.4 / Launcher 1.8.1 и `main` не менялись. Визуальный дизайн заморожен.

## ARE 0.9.0 — Offline real Replay preview / next stage (13.12.2026)

После Windows PASS **356 tests, OK (skipped=2)** на PR #71 создан новый изолированный source-run просмотрщик **`ci/preview_owned_replay_090.py`** на ветке `feature/are-090-offline-replay-preview`. При **полностью закрытых F1 25 и ARE** он требует явно `--offline --data-root "<существующая Data>"`, считывает только зарегистрированные записи активного профиля из `app/ui/offline_registry_090.py` (`registry.sqlite?mode=ro`, **без импорта `storage`/создания директорий/миграций**) и открывает завершённый Replay в утверждённом дашборде через уже проверенный `OwnedReplayHost090`/worker и `app/ui/replay_readonly_090.py` (`mode=ro`). Неизвестные/свежие (менее 120 сек), активные, с `-wal/-shm/-journal`, не принадлежащие профилю или неподтверждённые Legacy записи не открываются. **Проверка отсутствия писателя эвристическая, не замена OS-lock**: старую ARE и игру необходимо закрыть. Пользовательские данные не импортируются и не меняются по замыслу. `app/race.py`, подписанный `app/replay.py`, `app/version.json`, версии и Launcher не изменены. 8 новых изолированных тестов используют только временные фикстуры, включая реально читаемые синтетические SQLite пакеты, без пользовательских данных.

**Статус:** предварительный код без нового локального Windows прогона и без фактического просмотра записей пользователя; ожидается **364** теста до подтверждения. Подробности и команда запуска: [docs/ARE_090_OFFLINE_REPLAY_PREVIEW.md](docs/ARE_090_OFFLINE_REPLAY_PREVIEW.md). Боевая интеграция в основной `race.py` и отдельная EXE-сборка v0.9.0 по-прежнему release blockers. Не merge в main и не менять утверждённый дизайн.

---



### Windows LOCAL PASS — 356 tests (13 Dec 2026)
Пользователь подтвердил результаты **на исправленной Replay ветке** `feature/are-090-owned-replay-host` после восстановления байт-в-байт подписанного `app/replay.py` и выноса нового `mode=ro` загрузчика в `app/ui/replay_readonly_090.py`: read-only Replay **5 OK за 0,079 с**, autoupdater **18 OK за 2,044 с**, manifest/version labels **5 OK за 0,036 с**, Windows update recovery **40 OK за 4,678 с**; **полный Windows unittest discover: `Ran 356 tests in 23.673s; OK (skipped=2)`**, т.е. 354 PASS, 2 skips, без ошибок. Ранее пользователь также подтвердил targeted owned Replay host **9 OK** после устранения проблемы `Combobox`/Tk selection.

**Локальный исходный код прошёл регрессию.** НЕ следует приравнивать результат к настоящей проверке F1 25 Replay на собственной записи, интеграции во входную точку приложения `app/race.py`, проверке профилей во время реальной записи, frozen Win EXE v0.9.0, мульти-DPI или GitHub Actions CI (квота исчерпана). Нельзя автоматически merge в main/публиковать релиз. Дизайн/PNG-ассеты заморожены по утверждению пользователя; ARE 0.8.4 / Launcher 1.8.1 нетронуты.

### Windows signed-replay / SQLite cleanup regression fixed (13 Dec 2026)

После устранения UI Combobox-глюка пользователь подтвердил **9 host tests, OK**. Но полный прогон **`Ran 354 tests in 20.107s; FAILED (failures=1, errors=15, skipped=2)`** выявил критическую совместимость: изменение `app/replay.py` ради нового `readonly=True` нарушило зафиксированный `sha256["replay.py"]` в историческом `app/version.json`; updater, rollback, Windows recovery и hash regression корректно отвергали пакет. **ИСПРАВЛЕНО:** `app/replay.py` восстановлен байт-в-байт из успешной baseline ветки (blob SHA `a953223752f788e7e941a2ae0ba680a4159eb7c8`), ни старый манифест, ни подписи не пересоздавались. Новый `app/ui/replay_readonly_090.py` изолирует копию только legacy timeline-algorithm с SQLite URI `mode=ro`; `ReplayOverviewWorker` использует его по умолчанию, существующие вызовы `replay.load()` не меняются.

Две ошибки `WinError 32` в `tests/test_090_readonly_replay.py` связаны с `with sqlite3.connect(...)`, который **не закрывает** connection при выходе (только транзакцию). Тесты теперь используют `contextlib.closing` и явно `db.commit()`, гарантируя разблокировку временного SQLite-файла до удаления `TemporaryDirectory`. Добавлены hash-contract и raw-timeline parity test; ожидание **356 тестов**, фактический результат Windows ещё требуется. Этот фикс относится к исходному коду, а не к `main`; **не считать PASS до повторной проверки**. Документ `docs/ARE_090_OWNED_REPLAY_HOST.md`, release plan, README и roadmap актуализированы.

### Windows Tk failure and targeted fix (13 Dec 2026)

Пользователь запустил на реальном Windows 11 `test_owned_replay_host_090.py`: **Ran 8 tests in 1.173s; FAILED (failures=1)**. Конкретно `test_real_shell_browser_button_feeds_existing_controller` обнаружил, что вызов кнопки не доходит до `FakeController.open()` (ожидалось 1, фактически 0). Код браузера создавал локальную `tk.StringVar` и привязывал её к `ttk.Combobox(textvariable=selected)`; после выхода из фабрики экрана Python может удалить локальную переменную, обнулить Tcl variable и `Combobox.current()` становится -1. **Исправление:** не использовать временную `StringVar`, держать выбор непосредственно в `ttk.Combobox`. Добавлены явные проверки sources/dropdown.current/enabled button, `gc.collect()` после фабрики экрана, дополнительный тест множественного открытия экрана. **Причина пока гипотеза, подтверждение только следующим локальным Windows запуском.**

Результат 8 тестов FAILED означает, что предыдущие 340 OK относятся к базовой ветке #67, а новый PR ещё не принят. После исправления ожидается 9 host-тестов и 354 теста в общем наборе, фактические показатели подтвердить Windows. Продукционное приложение не меняется.

## ARE 0.9.0 — Replay host integration / stage 2 (13.12.2026)

На основе проверенного интеграционного PR #67 (`340 tests OK, skipped=2` на Windows 11) создан **отдельный opt-in host bridge** для подключения реального Replay к согласованному новому UI. `app/ui/owned_replay_host_090.py` регистрирует раздел Replay, показывает только **подтверждённые записи текущего профиля из настоящего ProfileStore** и направляет выбор в существующий `ReplayOverviewController`/worker. Без создания профилей, архивов, чтения чужого Legacy и без изменений пользовательских данных на UI. Внешний host обязан передавать настоящую проверку активной записи и вызывать `before_profile_change()` **до** смены/удаления профиля; неизвестное состояние записи запрещает доступ.

Исправления безопасности: `replay.load(..., readonly=True)` с SQLite `mode=ro` для нового Replay-worker, двойная проверка полномочий перед/после фоновой загрузки (отзыв во время чтения блокирует публикацию), защита от пустой/неизвестной проверки активного писателя. При этом старый вызов `load(path, clean=False)` сохранён и не переключён; боевая 0.8.4 не меняется. Добавлены **13 новых тестов** (8 host, 3 SQLite RO, 1 revoke-during-load, 1 indeterminate-writer); ожидается `353` всего до подтверждённого Windows прогона.

**Это НЕ включение нового UI в боевой `race.py`**: отдельный безопасный интеграционный слой, который должен быть подключён к живому хосту и проверен на собственных F1 Replay перед выпуском. Известный остаточный TOCTOU-риск при замене файла во время чтения остаётся для security review. Подробности в `docs/ARE_090_OWNED_REPLAY_HOST.md`. Cloud CI заблокирован исчерпанием квоты, Windows сборка 0.9 EXE, DPI и release gate ещё не пройдены. Утверждённый дизайн и PNG-ассеты **не менялись**.

---

## ARE 0.9.0 — Stage 1 integration candidate (13.12.2026)

Создана отдельная `integration/are-090-release-candidate` на основе согласованного PNG-интерфейса #66; в неё без переписывания остальных файлов перенесён независимый workflow оптимизации CI из #62. По GitHub compare, ветка #66 уже включает stacked код #52/#53/#54/#55/#56/#57/#58/#59/#61/#63/#64. **Это не merge в main.** Дополнительно добавлены 7 интеграционных тестов с **настоящим ProfileStore**, временным SQLite-реестром, фальшивыми Replay-снимками, проверкой запрета чужого профиля/активной записи и контролем CI-процедуры. Документ проверки: `docs/ARE_090_INTEGRATION_GATE_STAGE1.md`.

**Честный статус:** предыдущие `333 OK (skipped=2)` относятся к #66 и не подтверждают ещё объединённую ветку; на новом candidate нужно выполнить локально `test_090_release_integration.py` и полный discover (ожидаем 340 тестов, если все 7 новых обнаружены). GitHub Actions при исчерпанной $12 квоте не работает. Отдельно блокируют релиз: внедрение реального Replay в `race.py` с защитой профилей, полноценный packaged 0.9 EXE (старые сборщики пока 0.8.x), frozen assets+иконки и физическая Windows/DPI приёмка. Пользователь утвердил дизайн: без нового редизайна.

---

## ARE 0.9.0 — USER DESIGN FREEZE / Windows local validation (13.12.2026)

Пользователь просмотрел скриншот фактического GUI на Windows 11 с отдельными PNG-ассетами и одобрил текущий дизайн для **ARE 0.9.0**: «Воот уже лучше. Давай на этом для релиза 0.9.0 пока закончим». Это означает **заморозку визуального направления**, а не разрешение публиковать релиз. Без дефекта, проблемы доступности или нового запроса дизайн больше не менять.

Полный локальный прогон ветки `feature/are-090-image-assets`: **Ran 333 tests in 20.747s; OK (skipped=2)** — 331 PASS, 2 skipped, 0 failures. PNG-логотип и иконки отобразились в Windows Tk preview. Источник данных в превью явно `ДЕМО`, искусственные времена не являются телеметрией F1.

Остаются обязательными: совместная интеграция stacked PR и проверка конфликтов, настоящие Replay и profile ownership, frozen Windows EXE + иконка Explorer/ярлыка, DPI 100/125/150, Linux/Windows/EXE CI после восстановления исчерпанной квоты Actions, отдельное разрешение на выпуск. `main`, установленная ARE 0.8.4 и Launcher 1.8.1 не изменены.

---

## ARE 0.9.0 — графические ассеты вместо Canvas-кода (UI-ASSET-01–04)

По прямому требованию пользователя логотип и семь иконок разделов теперь являются **физическими PNG-файлами** в `assets/branding/` и `assets/icons/`, а не отрисовываются Tk-полигонами в runtime. Добавлены master `assets/branding/are-logo.svg`, PNG-иконка окна и отдельный Windows `.ico`. Новый `app/ui/assets_090.py` загружает только разрешённые имена ресурсов нативным Tk `PhotoImage`, сохраняет ссылки на изображения и ищет их как из исходников, так и в будущей PyInstaller сборке. `AppShell090` использует новые файлы без изменений существующего Replay/controller/profile API. Будущий EXE-интеграционный контракт и проверка манифеста — `ci/ui_assets_manifest_090.py`; **пакет 0.8.4 / Launcher 1.8.1 не меняется**.

Полные детали, ограничения `.ico` и [Windows-проверки](docs/ARE_090_IMAGE_ASSETS.md). Добавлены `tests/test_image_assets_090.py` (7 проверок: бинарные подписи, настоящий Tk PNG иконки, whitelisted lookup, navigation switching, PyInstaller args). **Новая ветка пока не проверена локально; предыдущие 326 PASS относятся к старому UI.** GitHub Actions заблокирован исчерпанием квоты, PR draft; перед merge/релизом обязательны локальные unit/GUI и настоящий frozen EXE smoke.

---


**Visual pass 2:** отдельный dev-only `ci/preview_dashboard_090.py --demo` теперь показывает маркированные синтетические времена кругов для оценки наполненного графика и сравнения. Продакшен не принимает демонстрационные значения автоматически; обязательна настоящая Replay validation и Windows screenshot user gate.

## ARE 0.9.0 — VISUAL-FIX-02, второй проход по утверждённому макету

Создан отдельный слой визуальной точности поверх [FEAT-012 PR #63](https://github.com/OldDubcev/AI-Race-Engineer/pull/63), подробнее в [документе визуальных и совместимых критериев](docs/ARE_090_VISUAL_FIDELITY_PASS2.md). Шапка и нейтральная status capsule, единые векторные иконки меню, уточнённые 7 карточек с тремя рядами и заголовками, честные placeholder states без выдуманной телеметрии, измеренные оси графика и сохранённые разрывы кругов. GUI код изолирован от `race.py`, ProfileStore, Launcher; контракты `register_screen`, `unregister_screen`, `set_source_status` и Replay presentation сохранены. **Исправлена обратная совместимость** с прежним footer-only host/stub. Новые локальные GUI-регрессии в `tests/test_visual_fidelity_090.py`. Изменения не merged, нет CI PASS до восстановления квоты; нужна Windows визуальная приёмка по новому скриншоту.

---

## FEAT-012 — Визуальный эталон пользователя реализован в отдельном Tk-скелете (12.12.2026)

Пользователь прислал **конкретный эталон**: горизонтальная фирменная шапка с геометрическим ARE, слева компактная навигация, справа дашборд из **7 карточек** — (1) темп по кругам + (2) текущая сессия; (3) сравнение кругов + (4) сравнение телеметрии; (5) разбор гонки + (6) шины + (7) сводка телеметрии. Темно-синие/графитовые плоскости, холодный акцент, тонкие разделители, **без glow**. Предыдущий пустой экран с буквами `ARE` и значком пера Tk **не соответствует эталону** и отклонён пользователем.

Рабочая ветка `feature/are-090-approved-dashboard-visual` добавляет `app/ui/brand_mark_090.py` (векторный ARE-монограммный знак на Canvas, независимая 48×48 Tk window iconphoto вместо перьевой иконки), `app/ui/dashboard_090.py` (настоящие 7 карточек по макету), обновляет `app/ui/app_shell_090.py` (глобальная шапка, навигация, главная сетка) и `app/ui/overview_screen_090.py` (при подтверждённой Replay модели используется тот же дизайн dashboard, а не старый простой экран). Добавлены `tests/test_approved_dashboard_090.py` с GUI-smoke (реальный Tk на Windows, skip только при отсутствии display).

**Строгое ограничение:** на исходном пользовательском макете есть примерные линии `темп поля`, PIT, трасса/пилот, по-секторные delta, speed/brake/throttle, износ и некие аналитические выводы. ЭТИ ДАННЫЕ ПОКА НЕ ПОДТВЕРЖДЕНЫ В РЕАЛЬНОЙ ИНТЕГРАЦИИ и в новой оболочке отображаются как `Нет данных` либо `Не подключён`; не выдавать вымышленные значения за функциональность. Реальные измеренные круги/дельта из `build_overview` показываются при подтверждённом источнике. Это **первый интерфейсный срез**, не пиксельная реализация всех графиков и не production.

**EXE и taskbar gate:** пробная команда запуска `python -c ... tk.Tk()` использует иконку Tk по умолчанию, если хост не вызовет `install_window_icon`. В новом AppShell иконка устанавливается автоматически. Физический `.exe`/Explorer asset — отдельный `ci/build_windows_exe.py`/PyInstaller gate; базовые 0.8.4 и Launcher 1.8.1 **не заменяются**. Провести сравнение реального Windows скриншота 1280×800 и эталона, DPI 100/125/150%, accessibility, приёмку иконы в заголовке/таскбаре/проводнике.

Релиз/merge в `main` запрещён без локальных unit/GUI tests, синтетической и реальной Replay приёмки, затем общего Linux/Windows/EXE CI после восстановления исчерпанной квоты GitHub Actions. README/ROADMAP/релизный план синхронизированы.

---

## ARE 0.9.0 — Replay profile ownership security gate (FEAT-012)

В stacked draft PR после #59 добавлен `app/ui/replay_access_guard_090.py`: реальная **неизменяющая данные** интеграция с публичными API существующего `ProfileStore`. Перед чтением `replay.load(clean=True)` допускаются только запись из `sessions(profile_id)` в разрешённой папке пилота или явно привязанная Legacy-запись из `owned_legacy(profile_id)` (с проверкой SHA-256 самим ProfileStore). Отвергаются удалённые/неактивные профили, unassigned Legacy, неизвестные пути, симлинки, незарегистрированные файлы и **активно записываемая гонка**. Для последней обязателен callback `is_recording_active`; без него нельзя создать guard и случайно открыть живой SQLite. Проверка выполняется в фоне перед Replay loader, никогда не вызывает Tk и не меняет реестр.

11 новых тестов `tests/test_replay_access_guard_090.py` используют только временный каталог и fake ProfileStore: проверяют ownership, два профиля, Legacy, реестр, отказ при ошибке и симлинки. **Не объявлять полной защитой до реальной GUI/PS5 приёмки:** host ещё должен подключить guard в `ReplayOverviewController`, обеспечить callback активной записи и инвалидировать controller при смене пилота; возможна гонка TOCTOU между проверкой пути и sqlite3.connect, которая требует отдельного review перед production. GitHub CI #58/#59 ранее не стартовал; новое PASS не заявлено.

---

## ARE 0.9.0 — первый исполняемый каркас AppShell (без включения в production)

Ветка `feature/are-090-appshell-skeleton` основана на проверенной интеграционной ветке [PR #56](https://github.com/OldDubcev/AI-Race-Engineer/pull/56). Добавлен `app/ui/app_shell_090.py`: **реальный опциональный Tk Frame**, упрощённый ARE header, постоянное боковое меню, область содержимого, версия и источник, самостоятельные экраны через `register_screen(section, factory)`, responsive правила. Добавлены пункты «Пелотон» и «Диагностика» в реестр навигации. Пять headless тестов `tests/test_app_shell_skeleton_090.py` проверяют контракт расширения, ввод/безопасность и импорты.

**Важно:** это каркас, а не работающая сборка нового UI: `app/race.py` не переключён на него, реальные графики/карточки и фирменный векторный ARE логотип ещё не подключены. Режимы LIVE/Replay не включаются фиктивно. DPI 100–150%, доступность/клавиатура и реальные Windows скриншоты до приёмки обязательны; `app/version.json` не меняется.

---

## ARE 0.9.0 — интеграционный этап PR #52–55

Тестовая ветка `integration/are-090-foundation`: совместная проверка аналитических модулей двух кругов/темпа, синтетического Replay benchmark и расширяемого UI design contract. Это **не внедрение в production и не завершение функций**. [AS-IS аудит](docs/ARCHITECTURE_AUDIT_ARE_090_PHASE1.md) и [модульный дизайн-контракт](docs/ARE_090_MODULAR_UI_CONTRACT.md). Минималистичный концепт v2 одобрен пользователем: плоские graphite/navy панели, упрощённый ARE, никакого glow, адаптивная боковая навигация. AppShell/рендерер, настоящие визуализации и Windows/PS5 acceptance ещё не готовы.

---

## NEXT APPROVED PRODUCT SCOPE — ARE 0.9.0 (PLANNING ONLY)

**Confirmed by user, 12 December 2026.** This is the next **AI Race Engineer (ARE) application** target, not a release already built/published. The project delivery version, ARE version and AI Race Launcher EXE version remain independent. **No implementation or binary release has begun.**

**Canonical tracker:** [ARE 0.9.0 — #50](https://github.com/OldDubcev/AI-Race-Engineer/issues/50) · [Approved release plan](docs/RELEASE_PLAN_ARE_V090.md).

| Approved for ARE 0.9.0 | Issue | User-visible outcome |
|---|---|---|
| Full premium UI redesign + prominent ARE Precision Monogram | [FEAT-012 #41](https://github.com/OldDubcev/AI-Race-Engineer/issues/41) | Compare and approve mockups BEFORE coding |
| Two-lap comparison | [FEAT-014 #45](https://github.com/OldDubcev/AI-Race-Engineer/issues/45) | Verified speed/time/brake/throttle traces |
| Lap pace and consistency chart | [FEAT-015 #46](https://github.com/OldDubcev/AI-Race-Engineer/issues/46) | Laptimes and valid-stint trends |
| Post-race debrief | [FEAT-016 #47](https://github.com/OldDubcev/AI-Race-Engineer/issues/47) | Source-backed offline facts, not imagined AI |
| Tyre temperature/wear trends | [FEAT-017 #48](https://github.com/OldDubcev/AI-Race-Engineer/issues/48) | Verified per-tyre history and stint comparison |
| Current session card | [FEAT-018 #49](https://github.com/OldDubcev/AI-Race-Engineer/issues/49) | Circuit, session/mode, car/team/driver when known |

**Пользователь дополнительно утвердил пакет накопленных исправлений в составе ARE 0.9.0.** Обязательные: [BUG-012 #14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14) (вспышки gh.exe / E01 FAIL), [BUG-016 #43](https://github.com/OldDubcev/AI-Race-Engineer/issues/43) (неконтекстная строка в баг-репорте), [BUG-017 #37](https://github.com/OldDubcev/AI-Race-Engineer/issues/37) (Windows icon/metadata / F04 FAIL), [BUG-018 #51](https://github.com/OldDubcev/AI-Race-Engineer/issues/51) (ярлык Windows / G05 FAIL), а также F03 branding внутри [FEAT-012 #41](https://github.com/OldDubcev/AI-Race-Engineer/issues/41)/[#30](https://github.com/OldDubcev/AI-Race-Engineer/issues/30) и регрессия миграции [BUG #39](https://github.com/OldDubcev/AI-Race-Engineer/issues/39). [FEAT-013 #44](https://github.com/OldDubcev/AI-Race-Engineer/issues/44) — удаление ненужной панели закладок без потери ZIP v3/SQLite. Подробный перечень и release gates в [релизном плане](docs/RELEASE_PLAN_ARE_V090.md). N/A не интерпретировать как FAIL, а автоматическое обновление Launcher EXE [FEAT-001 #23](https://github.com/OldDubcev/AI-Race-Engineer/issues/23) не включать автоматически.

**Explicitly DEFERRED:** NEW-05 interactive Replay event timeline and NEW-06 driver results history. Also not included: Local AI, voice, Setup Laboratory or advanced predictive strategy.

**Preparatory/safety work:** FEAT-011 #34 architecture audit; FEAT-013 #44 remove Replay bookmark UI without deleting Data or breaking imported ZIP v3; BUG-012 #14 Windows command-window flashes; FEAT-010 #30 and BUG #37 branding/icons/shortcuts. Frozen Launcher EXE self-update #23 remains separate, not silently included. The user submitted ARE 0.8.4 acceptance **23 PASS / 5 FAIL / 15 N/A**, recorded [here](docs/ACCEPTANCE_V08_QOL_IDENTITY.md). Earlier status below is historical and must not override this decision.

---

## CURRENT MILESTONE — v0.8.4 PUBLISHED

[ARE v0.8.4](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.8.4) published on 12 December 2026 with portable Race Control, frozen Launcher 1.8.0, signed update bundle and SHA-256 files; official [CI #48996533025](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/48996533025) 4/4 jobs SUCCESS. User Windows/PS5 acceptance PENDING; v0.8.3 is last user-accepted version. Keep [release tracker #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31) open until acceptance.

**Launcher 1.8.0:** one-time manual installation of full new Windows ZIP required; FEAT-001 frozen binary self-update remains open. Next architectural initiative FEAT-011 #34 remains backlog, not part of v0.8.4. Any older WIP status below is historical.

---

## v0.8.4 delivery and post-release status

- Bundle FEAT-003–010 and BUG-012 in one grouped feature release, with chosen ARE Option B identity.
- **FEAT-001 split:** current manager and app signed updates remain functional, but native frozen Launcher EXE self-update not ready. v0.8.4 intentionally ships a **manual one-time full Launcher 1.8.0 ZIP replacement** with old Launcher retained; FEAT-001 stays open until secure binary updater implemented/tested.
- The detailed support for bookmarks, last completed lap, packet health, verified library metadata and clipboard report screenshots is in [release notes](docs/release-notes/v0.8.4.md). Real PS5/Windows acceptance is still outstanding; no checkbox pre-marked PASS.
- v0.9 Intelligence Dashboard, Setup Laboratory, local AI and voice remain future work. All accepted historical tests remain preserved. Issue tracker [#31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31).

---

## Стратегическая архитектурная инициатива — после v0.8.4

**[FEAT-011 / Issue #34 — полный аудит и оптимизация архитектуры приложения и Launcher](https://github.com/OldDubcev/AI-Race-Engineer/issues/34)** — одобренный будущий этап, **BACKLOG, не входит в v0.8.4**.

Провести AS-IS/TO-BE аудит всех компонентов: Tkinter/UI, PS5 UDP, Replay/Flashback/SQLite, аналитику, профили/ZIP, отчёты/скриншоты, Launcher/Ed25519/обновление/откат, Windows/PyInstaller/иконки, CI/CD, безопасность, потоки/ресурсы и документацию. Подготовить карту зависимостей, baseline CPU/RAM/latency/startup/seek/ZIP и реестр подтверждённых проблем. Решения выбирать только с замерами, альтернативами (ADR), риск-анализом и регрессионной проверкой — не переписывать стек ради новизны.

При внедрении: отдельные Issues для выявленных BUG и новых FEAT, постепенные измеримые улучшения, сохранение пользовательских данных, SQLite/UUID, переносимости ZIP, Replay, PS5 LIVE и rollback. Документировать сравнение до/после и обновлять README/ROADMAP/CHANGELOG. Инициатива начинается **после релиза и стабилизации v0.8.4**, без задержки текущей поставки.

---

# Current release scope — v0.8.x Quality of Life & Identity

**Updated:** 12 December 2026. **Current published and Windows-tested:** v0.8.3 (BUG-014 4/4 PASS). **Earlier acceptance:** v0.8.1 cumulative 16/16, follow-up 8/8; v0.7.3 11/11; v0.7.4 6/6. **Next version:** working label v0.8.4, not shipped. All historically written plans below must be read as *dated design history*, not current implementation status.

**Canonical release tracking:** [Issue #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31) · [Release plan](docs/RELEASE_PLAN_V08_QOL_IDENTITY.md) · [Combined Windows acceptance](docs/ACCEPTANCE_V08_QOL_IDENTITY.md) · [Brand brief](docs/BRAND_IDENTITY_BRIEF.md) · [Issue registration policy](docs/ISSUE_TRACKING_POLICY.md).

## Approved new player-facing features

| Issue | Function | Scope boundary |
|---|---|---|
| [FEAT-005 #25](https://github.com/OldDubcev/AI-Race-Engineer/issues/25) | Replay bookmarks | Manual markers on retained timeline, no automatic event recognition |
| [FEAT-006 #26](https://github.com/OldDubcev/AI-Race-Engineer/issues/26) | Last completed lap summary | Verified factual values only, no strategy prediction |
| [FEAT-007 #27](https://github.com/OldDubcev/AI-Race-Engineer/issues/27) | UDP health monitor | Passive valid packet freshness/rate, honest LIVE/REPLAY |
| [FEAT-008 #28](https://github.com/OldDubcev/AI-Race-Engineer/issues/28) | Library cards | Circuit/date/session/laps where known, no weekend schema migration |
| [FEAT-009 #29](https://github.com/OldDubcev/AI-Race-Engineer/issues/29) | Friendly, strict visual polish | **Do not radically change** the currently deployed UI |
| [FEAT-010 #30](https://github.com/OldDubcev/AI-Race-Engineer/issues/30) | Original brand and Windows app icons | Master logo + SVG/ICO + Launcher/Race Control coherence |

## Accumulated reliability & support work

- [BUG-012 #14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14): eliminate gh.exe console flashes; code candidate in [draft PR #22](https://github.com/OldDubcev/AI-Race-Engineer/pull/22), **not yet released or user-accepted**.
- [FEAT-003 #15](https://github.com/OldDubcev/AI-Race-Engineer/issues/15): Snipping Tool **Win+Shift+S → Ctrl+V** bitmap paste into report, preview, offline persistence and confirmed private authorized attachment upload. Text paste regression prohibited.
- [FEAT-004 #19](https://github.com/OldDubcev/AI-Race-Engineer/issues/19): user-previewed concrete diagnostic summary <=100 KiB text, short relevant errors/Replay/UDP context, no full SQLite/raw telemetry, and explicit consent. First **limited** technical-context slice in draft PR #22 is not whole feature.
- [FEAT-001 #23](https://github.com/OldDubcev/AI-Race-Engineer/issues/23): separately authenticated Launcher.exe frozen-binary self-update and rollback; conditional release inclusion only after proven recovery and Windows acceptance. Source manager updates already work; binary update **does not**.
- [FEAT-002 #24](https://github.com/OldDubcev/AI-Race-Engineer/issues/24): offline REPORT queue + private opt-in Issues shipped and accepted; historical record preserved.

**Release discipline:** one meaningful feature update, ordinary bugs included in common release; emergency hotfix only for critical startup/data/security. Each feature and bug **must** have a distinct GitHub Issue and criteria; link PR, build, acceptance and final status. Native GitHub milestone not yet configured; Issue #31 is the tracker.

**Excluded from 0.8.x:** major v0.9 Intelligence Dashboard, predictive strategy, full multi-session weekend schema, Local AI, voice and Setup Laboratory. These remain in their later roadmap sections.

---

## Политика релизов — утверждена пользователем 12 декабря 2026

**Не выпускать отдельную версию ради обычного мелкого бага.** Обычные дефекты копим в GitHub Issues с постоянными уникальными BUG-NNN, воспроизводим и исправляем с регрессионными тестами в рабочих ветках. Факт фикса в коде не означает его пользовательскую приёмку и не требует немедленной публикации.

**Следующий релиз — функциональный:** он должен объединять несколько накопленных исправлений с существенными пользовательскими улучшениями. Релизный пакет содержит общий CHANGELOG и единый чеклист приёмки. Номер версии определяется объёмом итогового изменения, а не каждым отдельным багом.

**Исключение:** срочный изолированный hotfix допустим при риске потери/повреждения данных, серьёзной проблеме безопасности или невозможности запустить/обновить программу; решение о срочности фиксируем в Issue.

Ближайшая продуктовая поставка 0.8.x: BUG-012 (окна gh.exe), FEAT-003 (вставка скриншотов из буфера обмена Windows в баг-репорт), FEAT-004 (компактная диагностика до 100 КиБ, без SQLite), улучшения Launcher и подписанного бинарного обновления. BUG-014 исправлен в v0.8.3 и **принят пользователем 4/4 PASS**; Issue #20 закрыта. **Ранее выпущенные версии не удалять и не переименовывать.**

## Решение: основной ПК — главная машина уже в 0.8.x

Добавлен обязательный этап **Launcher & Feedback** до дальнейшего редизайна. Launcher заменяет ручную распаковку EXE: отдельный обновляемый Windows-лаунчер, запуск основной/архивной версии, проверка обновлений при каждом запуске, независимая проверка подписей и rollback. В Race Control — форма «Сообщить об ошибке», локальная очередь + явная отправка в закрытый GitHub Issues и не переиспользуемые BUG-NNN. Frozen Launcher уже выпущен и проверен на основном Windows ПК, но **автообновление его бинарного EXE ещё не реализовано**. Этот пункт остаётся в FEAT-001 (Issue #23), а не переносится молча на 0.9. Подробности: docs/LAUNCHER_AND_FEEDBACK_V08.md и docs/BUG_REGISTER.md.

## Historical milestone — v0.8.0 (archive; superseded by v0.8.3)

v0.7.4 accepted 6/6; large profile ZIP 760 MB / 30 seconds; v0.7.3 accepted 11/11. v0.8.0 introduces first Race Control LIVE/Replay source banner and a Windows onedir portable EXE, built and smoke-tested in CI without Python/BAT/CMD on the destination. It is not a full installer, fully redesigned peloton, or Authenticode-signed application. Two-PC profile migration and EXE launch need real Windows acceptance.

# AI Race Engineer — Product Roadmap

**Архив первоначального плана (12 декабря 2026).** На сегодня актуальные статусы, приёмка и следующий релиз указаны в начале этого файла; текущая выпущенная и проверенная версия — **v0.8.3**. Платформа: Windows 11, UDP F1 25 (формат сезона 2026), PS5 в одной LAN. Интерфейс и персональный инженер — русский язык. Проект личный, полностью офлайн и бесплатный до и включая v1.0.0.

**Важно о нумерации:** номер версии формируется по реальному объёму изменений (SemVer). Этапы ниже — цели, а не заранее закреплённые версии. v0.6.0 и v0.6.1 уже выпущены; v0.7.0 разрабатывается, остальные номера уточняем по завершении этапов.

## 0. Принятая основа (2026-12-12)

| Направление | Реальное состояние |
|---|---|
| UDP телеметрия F1 2026, собственная машина, шины, топливо, ERS, пелотон | Рабочая базовая реализация; пользователь проверял совпадение основных параметров с игрой |
| SQLite запись телеметрии, Replay, library, export/import, очистка Flashback | Базовая реализация; Бахрейн + гонка Антонелли использованы в регрессии |
| Replay-контролы на всех вкладках, перемотка, скорости, переключение LIVE | Рабочая реализация v0.4.0, UX ещё не завершён |
| Version Manager, история/откат, подписанные GitHub Releases, private repo | Рабочая база v0.4.x; пользователь успешно обновился до v0.5.1 через GitHub |
| Strategy Intelligence: полный круг, топливо, износ комплекта, осторожные рекомендации | Реализован **первый алгоритмический слой** v0.5.0 |
| BUG-005/006: сохранение имён пилотов в Replay/LIVE и закрытие SQLite | v0.5.1; пользователь подтвердил исправление |
| Настоящие профили, отдельные инженеры и память | **Не реализованы**. «Владимир» пока текстовая метка в коде |

## 1. Следующий приоритет — Profiles & Premium UI, по этапам

**Последовательность согласована 12.12.2026:** сначала безопасный мост подписанного обновлятора, затем профили и поэтапный редизайн. Нельзя переносить профили, менять базу и переписывать весь интерфейс в одном релизе.

**Обязательная подготовка v0.5.2 (план):** текущий signed bundle принимает строго семь файлов приложения и data_schema=1. Нужен протестированный manifest/packaging bridge для UI-модулей и независимого профильно-ориентированного хранения. Сохранить возможность обновления от принятой v0.5.1 и корректный откат.

**v0.6.0 — Profile Identity & Design Foundation (план):**
- Новая единая тёмная дизайн-система и визуальный AppShell с профилем, инженером, статусом LIVE/REPLAY и общей панелью.
- Мастер создания/выбора профиля с UUID, отдельным engineer UUID, именем, языком, личностью. Убрать хардкод «Владимир».
- Новые записи создаются сразу у своего владельца; во время записи владелец неизменен.
- Старые Bahrain/Antonelli остаются нетронутыми и **непривязанными**, пока пользователь сам не решит; экспорт/импорт старых записей в профиль пока не производится.
- Каркас контекста игры/карьеры/машины без ложных обещаний R&D-распознавания.

**v0.7.0 — Profile Data & Migration (кандидат к приёмке):**
- Явное закрепление/открепление Legacy по UUID и SHA-256 без изменения оригиналов, раздельный личный Replay; полный ZIP-перенос профиля и инженера (сохранить UUID / копировать / объединить), проверка хешей и транзакционные записи без перезаписи чужих SQLite.
- Тесты двух профилей, архивов Бахрейна/Антонелли, повреждённых файлов, отката и переноса на другой Windows.

**v0.8.0 — Race Control UI:** редизайн LIVE/болид/пелотон, сохранение проверенных телеметрических чисел.

**v0.9.0 — Intelligence Dashboard:** редизайн аналитики/стратегии и прозрачные оценки уверенности.

**v0.10.0 — Replay & Ecosystem UI:** новый архив и таймлайн Replay, оформление Version Manager без нарушения подписи/rollback.

Номера после v0.6.0 — предварительные; важны независимые этапы приёмки. Не добавлять сюда пока Local AI, Voice, память, полноценный Setup Laboratory: эти компоненты идут после безопасного профильного фундамента и редизайна.

**Полный план поставки и регресса:** [UI & Profiles Staged Rollout](docs/UI_PROFILES_ROLLOUT.md).  
**Текущая миграция:** [v0.7.0 Data & Ownership](docs/PROFILE_DATA_V070.md) · [Приёмка на Windows](docs/PROFILE_ACCEPTANCE_V070.md).  
**Модель данных и изоляции:** [PROFILE_ARCHITECTURE.md](docs/PROFILE_ARCHITECTURE.md).

## 2. Game Context & Car Evolution Foundation — сквозная задача

**Новое обязательное требование (12.12.2026):** история пилота должна автоматически различать Driver Career, My Team, Grand Prix, Time Trial и другие режимы, а также учитывать конкретную команду, выбранного игрового гонщика, слот карьеры, игровой сезон и уровень развития машины. Сопоставлять гонки можно только с учётом этого контекста.

- Отдельные `game_context_id`, `career_save_id`, `car_spec_id`, `physics_profile_id`, `session_id` внутри каждого `profile_id`; сохраняя личную память инженера сквозь режимы.
- Использовать подтверждённые UDP-поля 2026 Session / Participants / Car Setups / Car Telemetry 2 для режима, команды, пилота, equal cars, идентификаторов сезона/уикенда/сессии и правил. Декодирование и offsets проверять по официальной спецификации и реальным PS5-пакетам.
- **R&D upgrades / аэродинамика / шасси / силовая установка / ресурс:** карьерные обновления фиксировать отдельными датированными снимками автомобиля с источником (UDP / подтверждение пользователя / оценка / unknown). Не приписывать игре недоступные UDP-поля.
- Поддерживать независимые карьерные сохранения с одинаковым пилотом и командой, а также двух управляемых пилотов одной команды в My Team; без автоматической подмены сохранения по team_id.
- При обнаружении перехода Career → GP → Career инженер остаётся прежним, но темп/деградация/ERS модели не смешиваются наивно.
- **Future-game adapters:** игровой клиент/год сезона/год регламента/UDP-пакет/физика имеют независимые версии. Отдельные адаптеры F1 25 2026 и будущей игры 2027+; неизвестные форматы блокируются/пишутся raw-only до подтверждённой реализации.
- При наличии только одной гонки не делать вид, что модель научилась физике разных машин; данные помечать как предварительные, а контекст как подтверждённый или неизвестный.
- Приёмочные сценарии: два карьерных слота, My Team с обновлением только одного болида, GP с равной производительностью, переход режимов, игровой сезон в другом календарном году, сохранность Replay после смены игры.

**Подробно:** [Game Context & Compatibility Architecture](docs/GAME_CONTEXT_AND_COMPATIBILITY.md).

## 3. Session & Weekend Foundation

- Надёжное определение фактического типа сессии и режима игры из UDP/контекста, без догадки по одному имени файла; подтверждение при неоднозначных карьерных слотах.
- Поддержка Grand Prix, Career/My Team, Practice, Qualifying, Race, Sprint, Sprint Qualifying, Time Trial и отдельных заездов — аналитика адаптируется к режиму.
- Группировка `профиль → сезон/карьера → Гран-при → сессии`, общая история weekend с независимой записью каждой FP/Q/Sprint/Race.
- Корректное завершение записи **после** получения доступных пакетов финишной классификации, а не в момент пересечения линии.
- Offline briefing перед заездом, post-session debrief, Replay и Standby даже с выключенной PS5.
- Протоколы и поля F1 2026 с неопределённым/непроверенным наличием должны быть исследованы и помечены как неизвестные, а не выдуманы.

## 4. Strategy Intelligence — профессиональная глубина

- Модель деградации по составу и комплекту, характеру трассы, температуре, темпу, длине stint и стилю пилота; строго раздельная калибровка по регламенту/физике, карьерному слоту и ревизии машины, с общей личной памятью пилота.
- Прогноз топлива на остаток заезда с запасом/расхождением, адаптация к SC/VSC.
- Реальное **окно пит-стопа** (а не условные 60%), потеря времени на пит-лейн, выбор состава, минимизация суммарного времени, stop-count.
- Undercut/overcut, traffic, gap prediction, позиция после выезда, реакции на соперников.
- Safety Car / Virtual Safety Car / Red Flag, изменения погоды и покрытия, повреждения, штрафы и команда «план Б».
- Предварительные сценарии с уровнем достоверности и указанием данных, которых не хватает. Числа не превращать в «команду» без проверки.
- После Flashback прежняя отменённая история не влияет на совет и не расходуется повторно на модели. Записанные исходные UDP сохраняются для диагностики, но пользовательский Replay — только реально оставшаяся история.

## 5. Replay & UX 2.0

- Карточки заездов, информативная навигация профилей/сезонов/уикендов.
- Интерактивная временная шкала событий PIT / OVERTAKE / CONTACT / VSC / SC / FLAG / PENALTY (только подтверждённые события); переход по клику, по кругу, по лучшему сектору.
- Общая панель на всех вкладках, горячие клавиши, перемотка, текущая позиция, session-time, понятные статусы LIVE/REPLAY/DEBRIEF/BRIEFING/STANDBY.
- Графики износа, топливного баланса, темпа, соперников, ERS, температуры и повреждений.
- Адаптивный тёмный интерфейс для разных разрешений, не требующий изучения UDP.
- Безопасный Version Manager, история изменений, диагностика и независимость пользовательской папки данных.

## 6. Engineer Memory — персональная история

- Оперативная память текущей сессии; отдельный контекст текущего уикенда; долговременная память карьеры владельца профиля.
- Пилотажный стиль, любимые настройки, решения по пит-стопам, удачные/ошибочные прогнозы самого инженера.
- История побед, сходов, штрафов, Flashback, сравнение Гран-при и сезонов, ссылка на источник каждого факта.
- После завершения гонки инженер доступен для подробного разбора сохранённого заезда текстом/в будущем голосом, даже когда телеметрия отключена.
- Память **никогда** не переносится между профилями автоматически; перенос между компьютерами доступен через экспорт только своего профиля.

## 7. Local AI Core — бесплатный автономный интеллект

- Детерминированное ядро математики и решений отдельно от языкового интерфейса. Языковая модель не выдумывает физику F1 и числа.
- Локальная русскоязычная модель с профилями производительности Lite / Balanced / Performance по результатам реального теста GPU/CPU/RAM.
- Целевые машины: тестовый HP ProBook 445 G7 / Ryzen 7 4700U / 16 GB; основной Intel Core i5-12400 / 32 GB RAM / RTX 4060 8 GB VRAM (уточнено владельцем 22.12.2026). Конкретную модель, скорость и качество подтвердить тестами, не обещать заранее.
- Без обязательного облака, аккаунта, подписки или OpenAI API в v1.0.0.
- Поддержка свободного текстового диалога в LIVE, Replay, Briefing, Debrief, Standby; независимая память каждого инженера.

## 8. Voice & Personality — «Владимир» как член команды

- Русская TTS-озвучка и локальное распознавание речи, выбор микрофона и режима активации (по кнопке / открытый микрофон, если технически надёжно).
- Живой, эмоциональный, аутентичный формат командного радио, но с приоритетами: аварийное/критическое > стратегическое > плановое/юмор.
- Умная частота реплик без засорения эфира на торможениях/сложных участках; минимальные задержки и резервный текстовый интерфейс.
- Стабильная личность и стиль уникального инженера по профилю; смена голоса/локальной модели не обнуляет историю.
- Проверка качества на обоих ПК и с PS5 по LAN. Мобильное устройство/удалённый микрофон через LAN — возможное развитие, **не гарантия v1.0.0**.

## 9. Setup Engineering & FP Test Laboratory

**Требование заказчика, 12.12.2026:** Владимир должен помогать находить наилучшую из проверенных конфигураций болида для конкретной трассы и конкретной машины, используя фактические данные свободных практик и персональный стиль пилотирования. Не выдавать интернет-сетап за гарантированный оптимум.

- Декодировать `PacketCarSetupsData` (UDP packet 5) для F1 25 2026 Season Pack, сверить 20 доступных в меню параметров и отдельный Fuel Load с PS5, вести снапшоты сетапов и изменений во времени.
- Учесть все шесть категорий: Aerodynamics (2), Transmission (2), Suspension Geometry (4), Suspension (6), Brakes (2), Tyres (4).
- Эксперименты A/B по FP: базовый сетап → несколько сопоставимых полных кругов → гипотеза по темпу/балансу/температуре/износу → изменение одного-двух параметров → повторная серия → вердикт с границами достоверности.
- Разделять квалификационный темп и длинные серии, сухую и мокрую трассу; не смешивать разные Career R&D / car_spec / physics / regulation.
- Профильная память хранит версию сетапа, контекст, подтверждённые значения, результаты A/B, обратимость изменений и источник наблюдений.
- Не советовать недоступные в игре ползунки (в частности engineBraking может присутствовать в UDP/сайтах, но отсутствовать в интерфейсе). Не предполагать возможность автоматически применить сетап на PS5 по UDP — это read-only.
- Учитывать ограничения на изменение настроек во время сессий (parc fermé) и риск ошибочных рекомендаций на маленькой выборке.
- На первом этапе в v0.6.0 заложить только профильный контекст/ссылку на будущий setup snapshot; полный Setup Laboratory после проверки packet 5 и реальных данных.

**Отдельная техническая спецификация:** [Setup Engineering](docs/SETUP_ENGINEERING.md).

## 10. Performance Engineering & Full Weekend Intelligence

- Тренировки FP1/FP2/FP3: длинные серии, расход/деградация, баланс болида, программы тренировки, настройка под трассу/погоду.
- Квалификация Q1/Q2/Q3 и Sprint Qualifying SQ1/SQ2/SQ3: подготовка круга, прогрев резины, трафик, ERS, стратегия выездов, сравнение с лучшими секторами.
- Sprint Race и основная Race: самостоятельные тактические планы, адаптация к реальному формату уикенда и времени сессии.
- Setup Engineering: анализ параметров из UDP packet 5, программа практических A/B-тестов, отдельные целевые сетапы FP/Q/Race/Wet, рекомендации по пилотажу и ERS. Отдельно хранить подтверждённый setup и R&D; численные советы только после проверки источников.
- Сравнение практики, квалификации и гонки, развитие настроек по уикенду, parc fermé и доступные комплекты шин — только в рамках подтверждённой F1-телеметрии.
- Автоматический итог уикенда, чемпионатная аналитика, прогресс пилота и инженера в долгой карьере.

## 11. Integrated Race Engineer, Reliability & v1.0.0

- Проактивное сопровождение всего игрового процесса, от свободных практик до разбора после финиша; все игровые режимы равноправны.
- Возможность частично/полностью заменить встроенное радио F1 — **амбициозная цель**, зависит от доступной телеметрии, качества моделей, задержек и ограничений PS5; не гарантия 100% замены.
- Надёжная запись больших гонок, восстановление после сбоя, неразрушающие миграции, откат и обновление; проверки нескольких Flashback и сложных событий.
- Полноценная упаковка/установка Windows, обновление по GitHub Releases, понятная диагностика и перенос профилей между ПК.
- Условия выпуска 1.0: пройденные тесты Windows 11 на реальной PS5/телеметрии, корректное восстановление данных, успешная запись+Replay всего уикенда, проверенные сценарии инженера, отсутствие критических проблем, документированные ограничения.
- До v1.0.0 пользователь ничего не оплачивает сверх уже имеющегося оборудования. При наличии внешних компонентов с потенциальной лицензией/расходами — заранее проверять условия.

## 12. Только ПОСЛЕ v1.0.0 (не релизные обязательства)

- Опциональная интеграция OpenAI API / Hybrid Mode с индивидуальным выбором модели **по профилю и типу сессии** (ранее согласованный пример: главная гонка OpenAI, FP/Q/Sprint/Replay/Debrief локально), полным отключением и автоматическим fallback.
- Лимит бюджета по профилю, предупреждение и остановка платежей при пороге; API оплачивается отдельно от ChatGPT Plus; интернет только для облачного режима.
- По желанию PIN/шифрование/контроль доступа, email-авторизация или облачная синхронизация (потребует отдельной архитектуры, а возможно инфраструктурных затрат), LAN/mobile client — по отдельному решению.
- Публичный продукт, маркетплейс, монетизация и коммерческий выпуск **не входят** в текущую цель личного проекта.

## 13. Правила качества DREAM TEAM ENGINEERING

- Реализованное ≠ согласованное; тест ≠ обещание.
- Любые цифры и советы только по источникам телеметрии и с обозначенной достоверностью.
- Пользовательские данные важнее версий приложения; отдельный профиль — отдельная память.
- Без лишних индивидуальных патчей: собирать большие понятные релизы, критичные исправления — отдельным PATCH.
- SemVer, Changelog и статусы приёмки должны быть понятны, диагностические ошибки видны без чтения кода.
- Действия в GitHub и проверка CI — в рамках активного ответа; **никакой незаявленной фоновой разработки**.

## 14. Следующие точки приёмки

1. **Profile Foundation + Game Context Skeleton**: два независимо работающих профиля/инженера, без потери старых записей; отдельные career/game contexts; безопасный перенос и переключение. 
2. **Car Evolution + Session/Weekend Library**: реальный выбор карьерного контекста, отдельные ревизии машин и физики; FP/Quali/Sprint/Race и постсессионный разбор.
3. **Strategy/Race Awareness**: пит-окно, SC/VSC/соперники, пояснения и допуски.
4. **Engineer Memory / Local AI / Voice**: личность, постоянная память, текст/речь и производительность на двух ПК.
5. **Integrated v1.0**: прогон полноценного уикенда, полная регрессия, обновления, экспорт/восстановление.

Точные версии после v0.6.0 не фиксируются заранее.
