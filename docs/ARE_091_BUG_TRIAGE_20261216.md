# BUGARE — повторная ревизия всех багов перед ARE 0.9.1

**Дата:** 16.12.2026 · **Источник:** все 26 открытых Issue и 88 закрытых записей с первой страницы GitHub Issues (включая PR в выдаче), детальные тела открытых BUGARE; `main` после squash PR #115, released ARE 0.9.0 / Launcher 1.8.2. **Не изменять автоматически версии, подписанные пакеты или пользовательские Data.**

**Решение владельца:** актуальные ошибки должны быть исправлены в ближайшей серии поставок 0.9.1; запланированные G4/G5-функции в этот релиз не смешивать. Там, где исправление требует **нового frozen Launcher**, правка одной версии ARE не изменит уже установленный Launcher.exe: предусмотреть **отдельный версионированный Launcher-пакет** и Windows/Explorer QA. `0.9.1` до доказанного результата CI/приёмки НЕ выпускать.

## Состояние подготовки 19.12.2026

Последнее опубликованное приложение — ARE 0.9.0. Стабильный Launcher — 1.8.4. Общий трекер подготовки — [#117](https://github.com/OldDubcev/AI-Race-Engineer/issues/117).

| Работа | Что проверяем перед выпуском |
| --- | --- |
| В `main` вошли #114 (навигация), #68 (имя инженера), #118 (быстрая перемотка), #120 (папка данных). | Проверить на Windows визуальную навигацию, первый и следующий профиль, редактирование старого профиля, быстрые переходы в Replay, чистую установку и обновление с непустой старой папкой Data. |
| P0 Replay [#93](https://github.com/OldDubcev/AI-Race-Engineer/issues/93). | Сверить имена, команды и участников событий на записи Bahrain, проверить повторные сообщения и Flashback, убедиться в неизменности исходного файла и отсутствии SPTP в журнале. Дедупликация по полям конкретного типа события покрыта синтетическими тестами. Подтверждение пит-стопов по LapData ещё предстоит. |
| [#90](https://github.com/OldDubcev/AI-Race-Engineer/issues/90), [#92](https://github.com/OldDubcev/AI-Race-Engineer/issues/92), [#102](https://github.com/OldDubcev/AI-Race-Engineer/issues/102). | Измерить холодное открытие и повторный запуск с кэшем Bahrain, проверить жизненный цикл Tk и локальные действия с отчётом/буфером обмена. Публичная отправка скриншотов отключена. |
| Launcher 1.8.4, исторические #14/#37/#39/#51. | На стабильной 1.8.4 сверить запуск без консоли, Explorer-иконку, ярлык и восстановление старого менеджера. Владелец уже подтвердил версию, заголовок и кнопку проверки обновлений. #125 и #135 закрыты. |
| Поставка ARE 0.9.1. | Подготовить версионированный кандидат, релизные примечания и отдельный preflight для 0.9.1. Действующий [production-процесс](../.github/workflows/publish-release-090.yml) принимает 0.9.0. Прогнать Linux/Windows CI и Windows G3/Visual QA, затем проверить подписанное обновление ARE 0.9.0 → 0.9.1 и откат с Launcher 1.8.4 и получить приёмку владельца. |
| Launcher 2.0, [draft PR #138](https://github.com/OldDubcev/AI-Race-Engineer/pull/138). | Для выпуска Launcher нужны визуальная приёмка, подписанное самообновление 1.8.4 → 2.0, проверка ярлыка и отката с двумя управляемыми версиями. [#127](https://github.com/OldDubcev/AI-Race-Engineer/issues/127) · [#23](https://github.com/OldDubcev/AI-Race-Engineer/issues/23) |

## Открытые BUGARE по состоянию на 16.12.2026

| Issue | Статус по доказательствам | Приоритет и 0.9.1-гейт |
| --- | --- | --- |
| [#68](https://github.com/OldDubcev/AI-Race-Engineer/issues/68) «Владимир» | **Подтверждена в историческом `ui/onboarding.py` (подписанная 0.8.4):** только для первого профиля дефолт `'Владимир' if not profiles`. Повторение на каждом пилоте кодом не подтверждено; `ProfileStore.create` принимает явное имя. | **P1 / INCLUDE 0.9.1**: удалить подсказку-значение, проверить первый/второй профиль и редактирование; не переписывать существующие имена. |
| [#93](https://github.com/OldDubcev/AI-Race-Engineer/issues/93) достоверность событий Replay | **P0 остается**: SPTP в 0.9.0 уже исключён из пользовательского журнала и неверных pit-stop-сообщений; event-details и идентификация участников/команд, transitions, повторные сообщения и Bahrain подтверждены не полностью. | **P0 / INCLUDE correctness 0.9.1** в отдельном scoped PR: подтверждённые payload/участники/пит-стопы и fail-closed; до решения не выдавать выводы за достоверные. Полная G3.4 UX вне bugfix-scope. |
| [#14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14) всплывающие консоли | **Пользователь подтвердил FAIL на 0.8.4** несмотря на `CREATE_NO_WINDOW` в `client/update_center.py`; процесс-источник неизвестен. Нынешний Launcher 1.8.2 на этом сценарии не подтверждён. | **P1 / RECHECK + FIX IF REPRO**. Исследовать process tree именно текущего Launcher; `client/manager.py:shortcut()` вызывает PowerShell без скрывающего флага, но это действие по кнопке, **не доказанная** причина стартового всплытия. Исправление frozen Launcher потребует собственного релиза, а не только ARE 0.9.1. |
| [#37](https://github.com/OldDubcev/AI-Race-Engineer/issues/37) ICO/VersionInfo | Автоматическая VERSIONINFO/EXE branding QA существует и проходила, **реального Windows Explorer/Taskbar sign-off нет**. | **P1 / RECHECK** установленный 1.8.2 + будущий ARE 0.9.1; при реальном дефекте исправить отдельно упакованный Launcher/ARE. Не закрывать только по зелёному CI. |
| [#39](https://github.com/OldDubcev/AI-Race-Engineer/issues/39) старый manager после установки нового EXE | Код `_repair_legacy_manager()` в `client/launcher_host.py` теперь есть: opt-in + pinned Ed25519 signed bundle, но нет подтверждения сценария на пользовательской старой установке. | **P1 / RECHECK** legacy upgrade в чистой изолированной копии (с согласия владельца); не переписывать `Data/` или подпись. При воспроизведении новый Launcher с отдельной версией. |
| [#51](https://github.com/OldDubcev/AI-Race-Engineer/issues/51) ярлык Windows | Последний подтверждённый G05 FAIL был на прежней поставке. `client/manager.py:shortcut()` выбирает `sys.executable` в frozen режиме, но это не доказывает правильный путь старого ярлыка после ручной установки и рабочую иконку. | **P1 / RECHECK + FIX IF REPRO**: проверить Desktop `.lnk` target/working dir/icon до и после manual upgrade, автотест + реальный Windows acceptance. Может требоваться новая версия Launcher. |
| [#90](https://github.com/OldDubcev/AI-Race-Engineer/issues/90) скорость Replay | **Частично исправлена:** настоящий Bahrain CACHE HIT 0,9с, cold MISS около 27,4с; не измерены CPU/RAM и финальная инвалидация на слабом ноутбуке. | **P2 / CHECK** для 0.9.1: минимальные smoke read-only/source-hash/cached reopened; не обещать полного performance-рефакторинга или гарантии cold load без реального before/after. |
| [#92](https://github.com/OldDubcev/AI-Race-Engineer/issues/92) Tk Tcl_AsyncDelete CI | Независимые процессы тест-модулей убрали нерегулярный crash из последних CI, но исходная причина неправильной финализации Tcl/Tk **не доказана исправленной**. | **P1 / CHECK** свежие Windows, frozen GUI start/close; root-cause отдельный план и обязательная регрессия для релизной сборки; не удалять изолированный runner. |

**Важно:** слово `RECHECK` не значит «неактуально». Без нового пользовательского теста 1.8.2 нельзя честно утверждать, что всё исправлено, как и без воспроизведения нельзя считать, что старый баг сохранился.

## Ранее закрытые BUGARE и не закрытый ими scope

| Исходные Issue | Текущее значение |
| --- | --- |
| [#89](https://github.com/OldDubcev/AI-Race-Engineer/issues/89) | Принято исправление G3.2 host-owned Replay/позиции; сохранить регрессию. |
| [#74](https://github.com/OldDubcev/AI-Race-Engineer/issues/74), [#82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82) | Устаревшие релизные блокеры **старого** scope 0.9.0, заменённые компактной 0.9.0; LIVE/профили уже приняты. |
| [#69](https://github.com/OldDubcev/AI-Race-Engineer/issues/69), [#70](https://github.com/OldDubcev/AI-Race-Engineer/issues/70), [#43](https://github.com/OldDubcev/AI-Race-Engineer/issues/43) | Закрыты **как перенесённые**, а не исправленные. Текущий держатель — [#102](https://github.com/OldDubcev/AI-Race-Engineer/issues/102): UI копирования/контекстных формулировок проверить в 0.9.1; **сетевая отправка скриншотов запрещена в публичный GitHub**, пока нет приватного получателя, согласия и полной приёмки. Не включать небезопасную отправку ради «закрытия бага». |
| [#60](https://github.com/OldDubcev/AI-Race-Engineer/issues/60), [#35](https://github.com/OldDubcev/AI-Race-Engineer/issues/35) | Исторические CI incident/timeout, уже закрыты; состояние новых workflow проверять заново. |
| [#20](https://github.com/OldDubcev/AI-Race-Engineer/issues/20), [#16](https://github.com/OldDubcev/AI-Race-Engineer/issues/16) | Ранее приняты Ctrl+A/Ctrl+V, не переносить как новые текущие дефекты без нового воспроизведения. |

Не являющиеся сообщениями об ошибках Issues (G4/G5 новые функции #86/#88, расширенный Studio #87, full architecture #34, автообновление Launcher binary #23 и т.д.) остаются backlog со своими gate и **не превращаются в баги 0.9.1 автоматически**. [#114](https://github.com/OldDubcev/AI-Race-Engineer/issues/114): удаление «Темп/Разбор гонки/Шины» выполнено в коде PR #115, но версия 0.9.1 ещё не выпущена.

## Текущие этапы исправлений 0.9.1

1. **BUGARE-0068:** сохранить неизменным защищённый `ui/onboarding.py` из подписанной 0.8.4; в новой `ui/onboarding_091.py` убрать неявное значение «Владимир», направить **production bootstrap и смену профиля в LIVE** в новый chooser; новый профиль пустой, редактируемый — содержит сохранённое имя. Проверить SHA старой версии, ProfileStore и Tk форму, без миграции SQLite. Временный versioned fork свернуть только отдельным проверенным архитектурным PR до v1.0.
2. **BUGARE-0093:** отдельный P0 Replay correctness PR со source-verified decoder/participant proof и fail-closed; не подменять «скоростной замер» пит-стопом и не выдумывать имена. Обязателен реальный Bahrain QA и recheck записи read-only.
3. **Windows/Launcher issues #14/#37/#39/#51:** доказательно сверить текущую Launcher 1.8.2, а не произвольно переносить старые FAIL в 0.9.1. Всё воспроизводимое исправить и проверить отдельным Launcher maintenance release, если меняется frozen binary.
4. **Regression #90/#92 и локальный feedback UX из #102:** выполнить применимую QA; опасную передачу на public GitHub не включать. Зависимые большие улучшения не маскировать фиктивным фикс-статусом.
5. Linux+Windows full unit CI, packaged Windows EXE/Launcher, verify signed updates/rollback/profile isolation, затем выпуск приложения 0.9.1 и Windows user acceptance. До этого **никаких новых release tags**.

Значения «исправлено», «внедрено в main», «выпущено» и «проверено владельцем» — разные стадии. Только фактическая проверка даёт основание закрывать соответствующие Issue.
