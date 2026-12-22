# ARE v1.0 — актуальный статус после 0.9.3 (22.12.2026)

**ARE ML LAB (согласовано 22.12.2026):** [дорожная карта ML-1–ML-7](ARE_ML_LAB_ROADMAP.md) · [#168](https://github.com/OldDubcev/AI-Race-Engineer/issues/168). Исследование внешних датасетов, обучение и сравнение с правилами — без блокирования v1.0. Основной тестовый ПК: Intel Core i5-12400, RTX 4060 8 ГБ VRAM, 32 ГБ RAM; HP ProBook — дополнительная проверка ограниченных ресурсов.

**Стабильная поставка:** [ARE 0.9.3](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.9.3), [Launcher 2.0.1](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v2.0.1), отдельный Voice Engine **Руслан 1.0.0**. [Подписанный CI: обновление и откат](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/51106019219), [публикация](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/51108718245). Голосовые образцы утверждены владельцем; окончательная оценка радиосвязи в настоящей гонке перенесена на после релиза. **v1.0 пока NO-GO.**

## Что осталось до v1.0

| Gate | Выполнено / выпущено | Незавершённое обязательство |
|---|---|---|
| G1 | Интегрированная модульная оболочка, профили | Финальная регрессия владения данными, профилей и навигации |
| G2 | LIVE RACE, UDP, пелотон, запись; исходный аппаратный gate 18/18 PS5 PASS ([#84](https://github.com/OldDubcev/AI-Race-Engineer/issues/84)) | Регрессия нового интегрированного инженера, отсутствие устаревших фактов и потери записи |
| G3 | Самостоятельный REPLAY STUDIO (компактный 0.9.0, 28/28 базовой приёмки), clean replay, плеер, события; 0.9.3 добавил текстовый журнал радио | G3.5: проверенный deep link из вывода к точному clean-времени/графикам; G3.6: финальный ownership/Flashback/performance QA. Остальной расширенный UX — открытый [#87](https://github.com/OldDubcev/AI-Race-Engineer/issues/87), сверить остатки перед RC; не обещать весь backlog |
| G4 | Проверенные LIVE facts, контекстные правила и наблюдения, bounded LIVE analytics, replay-симуляция, актуальность/anti-spam | Довести общий LIVE + REPLAY домен, послегоночные метрики и evidence_refs; завершить доказательный UDP/lifecycle/performance gate [#144](https://github.com/OldDubcev/AI-Race-Engineer/issues/144). Не создавать второй движок |
| G5 | LIVE ANALYTICS с 0.9.2, в 0.9.3 — активные рекомендации и голосовая радиосвязь (Руслан), настройки голоса и журнал | **RACE ANALYTICS:** итоговый брифинг, темп/секторы, шины/stints, события, тактика и ошибки только при подтверждённых данных; текстовый Q&A по выбранной гонке; evidence-переходы; проверка полноты/пользы LIVE по [#86](https://github.com/OldDubcev/AI-Race-Engineer/issues/86); финальный gate [#88](https://github.com/OldDubcev/AI-Race-Engineer/issues/88) |

### Детальные критерии оставшихся G-gates (не порядок релизов)

Порядок утверждён владельцем: [ROADMAP](../ROADMAP.md) — 0.9.4 Foundation, 0.9.5 Intelligence, 0.9.6 RACE ANALYTICS, 0.9.7 Architecture & Performance, 1.0 RC, 1.0. SETUP LAB обязателен до v1.0; ML LAB независим. Ниже критерии сохраняются, но не переопределяют порядок.

1. **Доказательная аналитическая основа + RACE ANALYTICS MVP**: общий G4 домен для завершённых Flashback-clean гонок, сводка, темп, шины, топливо/ERS, подтверждённые пит-стопы и события, объяснение недостатка данных. Backlog [#46](https://github.com/OldDubcev/AI-Race-Engineer/issues/46), [#48](https://github.com/OldDubcev/AI-Race-Engineer/issues/48), [#49](https://github.com/OldDubcev/AI-Race-Engineer/issues/49) — источники требований; не обещать весь их объём или отдельный экран на каждый пункт.
2. **Русскоязычный текстовый диалог по гонке**: вопросы о причинах/темпе/ошибках, выводы с проверяемыми источниками и переходом в REPLAY STUDIO; разделять факт, гипотезу, рекомендацию. Сохранить выбранную гонку и владельца, недостоверные ссылки отклонять. Отдельный полноценный плеер в аналитике не нужен. Выбор LLM/локальных правил по качеству; платный API только после явного согласия.
3. **Довести LIVE до продуктового gate**: тестировать на существующих полных RAW-записях как LIVE (ускоренная/реальная симуляция), включая Flashback, SC/VSC, потерю UDP, приоритеты, актуальность речи, трафик/темп/технику пилотирования по данным; не читать приборы вслух и не обещать оптимальную стратегию. Финально проверить на реальной PS5 с утверждённым Русланом. #86 остаётся открыт.
4. **Техническая канонизация до RC**: карта импортов, owners, стабильные имена production-модулей и entrypoint вместо необоснованных `*_090.py`, миграция PyInstaller/CI без изменений схем и данных. На срезе main после 0.9.3 — 47 отслеживаемых Python-файлов с суффиксом `_090` в app/; классифицировать, а не переименовывать вслепую. [#88](https://github.com/OldDubcev/AI-Race-Engineer/issues/88) и [#34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34).
5. **v1.0 RC и финальная приёмка**: полный Windows/Linux CI, синтетический UDP и записанные гонки, физическая PS5 и оба Windows ПК, точность, latency/нагрузка, безопасность профилей/архива, Launcher signed update/rollback, feedback без утечки в публичный GitHub, актуальные README/release notes. Проверить оставшиеся открытые дефекты и разделить блокирующие отложенные задачи. Выпуск только после явного решения владельца.

**Голосовой roadmap актуализирован:** прежний ориентир «озвучка в v2.0» отменён фактом выпуска 0.9.3. Уже работает одностороннее радио инженер → пилот, локальный TTS с отдельно версионируемым голосовым компонентом; это не голосовое распознавание или двусторонний разговор. **Текстовый диалог по записанной гонке — обязательная цель v1.0.** Микрофон, распознавание команд и двусторонний разговор голосом — возможное отдельное развитие, не утверждённый новый объём v1.0 или фиксированный срок v2.0. Полноценная персональная память, Career/Setup Lab, расширенный уикенд и продвинутый отдельный Replay backlog требуют отдельной сверки scope с владельцем; не отменять их историческую постановку и не автоматически делать release-blocking.

Ниже — исторические проектные срезы и детальные контракты G1–G5 от 14–15.12.2026. Старые статусы issue, версии и результаты CI относятся к своей дате; актуальная таблица и трекеры выше имеют приоритет.

---

## BUGARE #93 — Bahrain real-archive QA: active Participants + journal exclusion (15.12.2026)

**Owner redacted Bahrain diagnostic:** `player_car_index=21`, `participants_active_counts=[22,22,20]`, `player_index_within_active_samples=2`, `player_slot_name_present_samples=3`, three same-session Participants snapshots. Previous overly strict player-identity consensus rejected all three snapshots as soon as the late `m_numActiveCars=20` snapshot had `21 >= 20`, even though the earlier two snapshots **legitimately included index 21**. This dev change computes player/each-car consensus **only over snapshots where that specific index is within the active range**. The late out-of-range record is *not proof of a name mismatch* and is never read as authoritative identity. Two in-range snapshots must still agree; an in-range name/team conflict or no valid observations yields `Не определено`. Same UID/player index and source provenance guards still apply. The actual Bahrain driver/team may now be recovered; it MUST be verified by owner before acceptance.

**Owner UX decision: REMOVE SPTP (Speed Trap) from race-event journal**, including «Последние 40», «Только важные», advanced full-history search, category menu, digest and user-visible event timeline. Speed-trap remains a verified source message in `CleanEventMarkers090.markers` and the read-only original source and is retained for **explicit QA diagnostics/future speed analytics**; the visible journal instead uses `journal_markers` and excludes `SPTP` in all its query methods. This prevents technical trap measurements from displacing meaningful race incidents in the last-40 window. Eight source SPTP messages between 05:10 and 05:15 have **eight distinct UDP car indices** (2,6,8,10,11,14,16,20); none are pit stops. Counts 618 SPTP, 990 OVTK etc are source messages, NOT unique pit stops/overtakes. No source data deleted.

**Tests and acceptance:** new regression for Bahrain 22→22→20 player21, conflict among two valid observations, correct empty/fail-closed behavior, preserved source SPTP but not UI, 618-sample journal bound, advanced search/menu exclusion, redacted diagnostic preservation. Full Windows/Linux unit + packaged Windows QA and Visual Preview must pass on final HEAD. **G3.3C USER QA / P0 #93 remain OPEN** pending actual pilot/team validation and later verified pit-stop events. Main, signed v0.8.4 and Launcher unchanged.

### Этап G3.3C — корректировка UX по пользовательской Bahrain QA (15.12.2026)

**Задача открыта:** [официальный UX-контракт](ARE_G3_3_REPLAY_STUDIO_UX_SPEC.md), Issue #87. Реализовать паспорт Session/Track/Driver/Team из проверенных source packet #1/#4 без догадок, в отдельной шапке Studio и с сохранением G3.2 Session. Перенести «К списку» из плеера; заменить густую дорожку event spikes чистым playhead; лента последних 40 событий **по чистому игровому времени** / важных (filter before limit), ручное удержание scroll и «К текущим событиям». Усилить заголовок компактного Active Aero, не менять режимы ON/OFF/«—» и независимый availability. Требуются новые unit tests, настоящие Windows Tk smoke, Windows/Linux CI, Windows QA и owner UX PASS на Bahrain. Не сливать с v1.0 release до приёмки G3.3C.

# ARE v1.0 — обновлённый план разработки по G (14.12.2026)

**Статус:** утверждённое продукт-видение, актуализированный план реализации; статус этапов отражает имеющиеся свидетельства, а не автоматическое закрытие GitHub Issues. G3.1: подтверждены пользователем Bahrain CACHE MISS 27,4 с и CACHE HIT 0,9 с (повторно и после перезапуска); Play/Pause/Seek/Events PASS. BUGARE-0090 остаётся открытой до финальных критериев, Windows CI нестабильность отслеживается BUGARE-0092; весь G3 не закрыт.  
**North star:** полезный AI-инженер во время PS5 F1 25 гонки **и** доказательная русскоязычная послегоночная аналитика с Q&A.  
**Связанные документы:** [архитектурная спецификация](ARE_V1_AI_ENGINEER_PRODUCT_ARCHITECTURE.md), [#88 — архитектура](https://github.com/OldDubcev/AI-Race-Engineer/issues/88), [#86 — LIVE инженер](https://github.com/OldDubcev/AI-Race-Engineer/issues/86), [#87 — Replay](https://github.com/OldDubcev/AI-Race-Engineer/issues/87).

## Таблица этапов

| Gate | Статус | Основная цель | Критерий окончания |
|---|---|---|---|
| **G1 — интеграционная оболочка** | Базовая интеграция существует; отдельные исторические issue остаются открыты | Модульная оболочка, реальные ProfileStore / QA-профили / переходы | Все прежние функции доступны без подмены разделов, регрессии на Windows |
| **G2 — настоящий LIVE и записи** | Техническая аппаратная приёмка: **18/18 PS5 PASS**, зафиксирована в #86 | Один UDP-приёмник, завершённые owned-записи, честный LIVE | Подтверждена реальными PS5 UDP и SQLite, без фейковых LIVE-данных |
| **G3 — REPLAY STUDIO** | **В работе**; G3.1 performance и G3.2 Shared Session user PASS на Bahrain; визуальная часть G3.3–G3.6 ещё не принята | Один Replay; скоростной и надёжный индекс, единый контекст, графики, читаемые события, evidence-seek | Bahrain 875 MiB, Flashback, Windows QA, owner approval, без 28с повторной загрузки |
| **G4 — общий ANALYTICS ENGINE** | Запланировано | Единый live-capable движок фактов, тенденций, гипотез, evidence refs, anti-spam | Детерминированные сравнения проверенных сессий; тесты live-simulation, пропусков пакетов и недостатка данных |
| **G5 — AI ENGINEER / v1.0 интеграция и релизный gate** | Запланировано | LIVE ANALYTICS + RACE ANALYTICS + русскоязычный текстовый Q&A, briefing, live usefulness, release readiness | Физическая PS5, финальный Windows EXE, пользовательская проверка качества и затрат, решение о публикации |
| **Голосовой канал (исторический план, обновлено 22.12)** | Односторонняя озвучка выпущена в 0.9.3 | Руслан 1.0.0; двустороннее голосовое взаимодействие не реализовано и требует отдельного решения | Реальная гонка; отдельная приёмка будущего голосового ввода |

**Решение владельца по G3.3 (14.12.2026):** [утверждённый UX-контракт REPLAY STUDIO](ARE_G3_3_REPLAY_STUDIO_UX_SPEC.md) имеет приоритет над прежними формулировками «RAW в пользовательском Replay». d317220 прошёл тех. CI, но UX **НЕ принят**: обязательны отдельный верхнеуровневый REPLAY STUDIO с библиотекой, только Flashback-clean public replay, продуктовый redesign графиков/плеера/журнала и компактный Active Aero внутри карточки автомобиля. До приёмки G3.3A и G3.3B — G3.3 OPEN.

**Обязательные границы ответственности:** LIVE RACE = онлайн-приборы; LIVE ANALYTICS = онлайн-рекомендации; REPLAY STUDIO = просмотр и графики; RACE ANALYTICS = брифинг и вопросы. Никаких двух самостоятельных плееров, двух AI-инженеров, двух UDP-приёмников. Существующие «Обзор», «Темп», «Шины», «Пелотон», «Разбор гонки», «Профиль» сохраняются до явной карты миграции функций и тестов; в частности, LIVE RACE не заменяется «Обзором».

## G3 — этапы реализации и порядок

1. **G3.1 Performance:** измерить раздельные затраты на очищающий индекс, SQLite reader, event catalogue, UI startup; затем спроектировать **безопасный отдельно лежащий проверяемый cache/index** по fingerprint и версии алгоритма. Сохранять RAW как read-only и делать invalidation на смене владельца/архива. Первая измеренная загрузка Bahrain — **28 секунд на основном ПК с быстрым SSD**, цель — заметно быстрее повторные открытия без повторного полного сканирования; точные SLA устанавливать только после измерений.
   **Технический slice G3.1:** версия и fingerprint источника, изолированный бинарный cache/index с SHA-256, проверками владельца и граничных RAW пакетов, status CACHE HIT/MISS/INVALID в G3 QA; на изменениях/ошибках — перестроение. Bahrain до оптимизации: первая загрузка 43,6 с, повторная 29,3 с; после: 27,4 с CACHE MISS и 0,9 с CACHE HIT (включая запуск после полного перезапуска), 32,6× быстрее. Пользователь подтвердил Play/Pause/seek/events. На кодовом 0880b0d CI PASS; позднее на c13d1dd Windows unit неожиданно завершился Tcl_AsyncDelete (BUGARE-0092), поэтому не объявлять последний HEAD полностью прошедшим CI. BUGARE-0090 остаётся OPEN до проверки остаточных критериев.
2. **G3.2 Shared Session:** владение выбранным профилем, записью, clock, playhead, паузой и worker-ресурсами вне Tk-страницы. Смена страницы сохраняет индекс и позицию (по умолчанию пауза), смена профиля/отозванный доступ инвалидирует сразу. Никаких чтений 875MiB в Tk callback.
   **G3.2 — техническая и пользовательская приёмка PASS (14.12.2026):** `ui/replay_session_090.py` — один host-owned transport и воспроизведение; при смене вкладки UI detach ставит паузу, но не закрывает SQLite/index. При возврате worker делает обязательную проверку active profile/recording owner/writer и fingerprint до показа сохранённого состояния; `SESSION RESUME` не маскируется как загрузка. К списку/смена профиля/выход освобождают сессию. Автотесты реального lifecycle/worker и синтетического хранения состояния. На реальной Bahrain после Replay → Обзор → Replay: `22:01 / 49:01`, paused, `SESSION RESUME`; «К списку» → открыть CLEAN снова: `00:00 / 49:01`, `CACHE HIT 0,9 с`. Full Windows/Linux unit CI, Windows QA EXE/Preview PASS на `e3bfd38` (Windows 595 тестов, Linux 595 тестов с 60 display skips). BUGARE-0089 подтверждена исправленной и закрывается. Не путать успешную приёмку G3.2 с финальной G3.6 по смене профиля, инвалидированию при изменении файлов, производительности и безопасности; весь G3 пока OPEN.
3. **G3.3 Replay Studio UI — UX-контракт УТВЕРЖДЁН (14.12.2026), код d317220 владельцем НЕ ПРИНЯТ:** [единая обязательная спецификация](ARE_G3_3_REPLAY_STUDIO_UX_SPEC.md). **G3.3A:** отдельный верхнеуровневый пункт REPLAY STUDIO вместо старого Replay; библиотека завершённых записей этого профиля и выбор внутри; только единая каноническая Flashback-clean история в пользовательском UI, **без RAW/clean mode chooser**. RAW остаётся внутренним источником/диагностикой. **G3.3B:** современная телеметрическая карточка Speed/Throttle/Brake, показатели автомобиля, единая хронология-плеер, сгруппированный журнал вместо 84 страниц; компактный Active Aero **в карточке автомобиля** с ON/STRAIGHT, OFF/CORNER и «—»/нет данных плюс независимый статус доступности. Использовать утверждённый эскиз как композиционный ориентир, не как реальные измерения. 100/125/150% DPI, доступность, один Session/worker/index, G3.1/G3.2 без регрессий. **Сначала принять G3.3A, затем G3.3B.**
   **G3.3B dev implementation slice (CI PASS на b26e003, User PASS ожидается):** новая иерархия экрана телеметрия + компактный «Автомобиль» (Active Aero три состояния + отдельная доступность), единая хронология с player controls, журнал групп по типу сообщения с поиском/категориями/подгрузкой подробностей вместо 84 страниц; чисто verified records и один Session/worker. Реальные Windows визуальные/DPI/Bahrain проверки обязательны, G3.3 OPEN. 
   **G3.3A code slice от 15.12.2026:** пользовательский раздел REPLAY STUDIO, экран библиотеки и единственная clean-only кнопка открытия вместо RAW/CLEAN выбора; вторичное подключение SQLite сохранено, route id `replay` оставлен внутренним alias для совместимости G3.2. В том же коммите введены раздельные GitHub Actions `run-name`, без самостоятельного cosmetic commit. **До CI и реальной приёмки отмечать только Implemented (dev), НЕ User PASS.**
   **Исторический G3.3 dev UI slice на d317220 (CI PASS, UX REJECTED):** один CleanReplayTransport090 с bounded sampled packets #6 по verified Flashback index; три графика SPEED/THROTTLE/BRAKE в общем окне времени, разрывы на пропусках и удалённых ветках Flashback, щелчок по графику через существующий `seek`, единственный playhead и журнал событий. Адаптивный двухколоночный workspace с вертикальным scrolling при недостаточной ширине; подтверждённые KPI. Тесты pure read model + GUI responsive; Windows/Linux CI 604 теста, Windows QA EXE и Visual Preview — PASS на кодовом `3819a1a`; заголовок QA окна обновлён на G3.3; пользовательская приёмка Bahrain **ещё обязательна**. Не дублирует RACE ANALYTICS или AI ENGINEER.
4. **G3.4 Race UI semantics:** понятные русские сообщения событий (теги F1 — внутренние идентификаторы), отличие количества сообщений от количества уникальных инцидентов и расширенная семантика подтверждённых режимов. **Композиция компактного Active Aero в «Автомобиль» и три состояния ON/OFF/«—» уже обязательны в G3.3B**, не откладывать их UX до G3.4. Доступность данных показывать отдельно, если она достоверно установлена; отсутствие телеметрии не трактовать как OFF. Навигация без потери контекста.
5. **G3.5 Evidence deep-link contract:** проверенная запись, Fingerprint/clean-index-version, game time после Flashback, proof channel/packet/lap refs и разрешения. Точный переход из будущих RACE ANALYTICS в REPLAY STUDIO с guard/fail-closed. **AI/Q&A в Replay не создавать**.
6. **G3.6 QA/sign-off:** синтетические unit, Windows EXE, пользовательский полный Bahrain, performance baseline и regression для LIVE RACE/Обзор/профилей/Launcher. Без согласования владельца G3 не закрывать.

Этапы внутри G3 могут реализовываться небольшими согласованными порциями и тестироваться независимо, не переписывая release history.

## Обязательный архитектурный gate до v1.0: стабильные имена модулей

**NARE-0088 / TRACKARE-0050 — P1, release-blocking для v1.0 (NO-GO без доказанного завершения).** Решение владельца от 14.12.2026: изолирующие разработку суффиксы `_090` у production-модулей нельзя бессрочно переносить в `main` и расширять новыми `_100`/`_110`; имена должны выражать ответственность сервиса. Сейчас в `app/` есть 36 файлов `*_090.py`; часть связана статическими/скрытыми импортами PyInstaller. **Никакого массового rename до приёмки G3.1 на Bahrain.**

- [ ] После приёмки G3.1 подготовить карту версионных модулей, import graph, entrypoints и PyInstaller/CI связей, проверить конфликты с legacy `app/replay.py` и существующими сервисами.
- [ ] Отдельным небольшим PR консолидировать production-модули на устойчивых именах (пример: `replay_index_cache.py`, `ui/replay_player.py`, `live_protocol.py`) без копий одних и тех же engine/worker/UDP и без изменения поведения.
- [ ] Мигрировать все импорты, QA/production packagers, entrypoints, assets, тесты, README и release docs; только обоснованные compatibility aliases.
- [ ] Не менять версии внешних/сохраняемых форматов ради переименований. Сохранять отдельные версии схем SQLite/ZIP, UDP, индекса/кэша и их инвалидацию. Исторические тесты/CI-скрипты могут оставаться версионными с обоснованием.
- [ ] Получить Linux/Windows unit CI PASS, frozen Windows QA/EXE smoke PASS, сравнение поведения LIVE/Replay/профилей/Flashback, пользовательскую Windows-приёмку без регрессий, ссылка на PR/коммит/артефакты.
- [ ] Перед финальным v1.0 RC подтвердить отсутствие необоснованных `_090` у production-модулей и запрет новых `_100` для тех же обязанностей; исключения задокументировать в NARE-0088. Без этого шага **v1.0 NO-GO**.

**Текущий статус:** только документирование требования, **не реализовано**. Не считать G3.1 или G3.2 автоматически закрытыми. Подробный контракт: [архитектурная спецификация](ARE_V1_AI_ENGINEER_PRODUCT_ARCHITECTURE.md#7-обязательная-канонизация-имён-модулей-перед-v10-nare-0088).

## G4 — аналитический домен без UI-дублирования

- Единые измеримые типизированные \`RaceFact\`, \`Trend\`, \`Finding\`, \`EvidenceReference\` с временем, provenance, версией вычисления, confidence, data gaps; поля без реальных данных должны оставаться неизвестными.
- Разделить **verified measurement**, **hypothesis**, **recommendation**; не объявлять корреляцию причиной.
- Работать как на bounded streaming LIVE snapshots, так и на чистой Replay-хронологии; использовать воспроизведение RAW в локальной симуляции LIVE для воспроизводимых тестов.
- Ввести приоритеты, cooldown, актуальность/TTL и bounded queue; CPU, UDP receiver, SQLite recording и Tk не блокируются.
- Контракты предупреждений и рекомендаций по темпу, шинам, ERS, топливу, пит-стопам только при наличии доказательств.

## G5 — продукт AI-инженера и выпуск v1.0

- **LIVE ANALYTICS:** важные русские советы и замечания во время гонки, без потока бессмысленных сообщений, с настройками приоритета.
- **RACE ANALYTICS:** краткий и подробный брифинг, история выводов, **вопросы по выбранной гонке**, доказательные ссылки **«Открыть связанные данные в Replay Studio»**.
- Один \`AI Engineer\` слой — детерминированные шаблоны и при желании заменяемый cloud LLM; cloud допустим при явном согласии, минимизации и ограничении расходов, не считать платный API бесплатным.
- Действия пилота проверяем на реальной PS5 и сохранённой Bahrain/Interlagos телеметрии, не требуя пользователя ради каждого CI запускать новую гонку.
- Совместимость с проверенным v0.8.4 / Launcher и модульным UI, отдельные release/roll-back gate.
- **Release gate v1.0:** не публиковать финальный RC без выполненного и проверенного плана именования production-модулей (NARE-0088); G3.1 тестировать до этого рефакторинга.

## Управление работой и безопасность

- Работа в **\`feature/are-090-race-control-peloton-fidelity\`**, PR #81 draft, production и \`main\` не меняются без разрешения владельца.
- Один содержательный коммит на независимый этап вместо цикла дорогих GitHub Actions; автоматически сработавшие CI — только по необходимости.
- В каждом функциональном изменении обновить README, релевантную документацию и GitHub Issue.
- Реальные личные SQLite/архивы не пушить. Не использовать fake LIVE как настоящую гонку.
- Новые общие сервисы и экраны — через модульную регистрацию, а не копирование логики по страницам.
- **G3.1 и G3.2 фактическая приёмка:** на Bahrain CACHE MISS 27,4 с, CACHE HIT 0,9 с в двух сценариях; session resume с позицией 22:01 и паузой, выход «К списку» создаёт новую сессию 00:00 за 0,9 с. User PASS обоих этапов; остаточные release-критерии BUGARE-0090 и надёжности Tk/Windows CI BUGARE-0092 остаются открыты. Следующий шаг G3.3 Replay Studio UI; весь G3 остаётся открыт.


## Утверждённое дополнение 22.12.2026 — ARE 0.9.4

[SETUP LAB & WEEKEND ENGINEERING (#172)](https://github.com/OldDubcev/AI-Race-Engineer/issues/172) — следующий продуктовый этап, базовая подготовка болида в практиках входит в целевой v1.0. Подробный план SE-1–SE-10, Weekend Context, Parc Fermé Controller и Setup Memory: [SETUP_ENGINEERING.md](SETUP_ENGINEERING.md). SETUP LAB — отдельное рабочее место, но не отдельный инженер/UDP/аналитический движок. Имя инженера пользователь задаёт при создании профиля. Руслан — название голосовой модели, а не фиксированное имя инженера. ML LAB развивается параллельно и не блокирует релизы. RACE ANALYTICS и Q&A остаются обязательными целями v1.0. Статус: план утверждён, реализация не начата.
