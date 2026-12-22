> **✅ Актуальный стабильный релиз (22 декабря 2026): [AI Race Engineer v0.9.3](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.9.3) · [AI Race Launcher v2.0.1](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v2.0.1).** Обновите ARE через существующий Launcher. При первом запуске голос Руслан 1.0.0 скачивается один раз (157 МБ), затем работает офлайн; portable содержит голос. [Подписанная приёмка и откат — PASS](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/51106019219). [Публикация проверенных артефактов — PASS](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/51108718245). Дополнительная проверка в настоящей гонке — после релиза по решению владельца.

> **ARE ML LAB (согласовано 22.12.2026):** [дорожная карта ML-1–ML-7](docs/ARE_ML_LAB_ROADMAP.md) · [#168](https://github.com/OldDubcev/AI-Race-Engineer/issues/168). Исследование внешних датасетов, обучение и сравнение с правилами — без блокирования v1.0. Основной тестовый ПК: Intel Core i5-12400, RTX 4060 8 ГБ VRAM, 32 ГБ RAM; HP ProBook — дополнительная проверка ограниченных ресурсов.

> **Цель v1.0 — что осталось (22.12.2026):** [актуальная карта G1–G5](docs/ARE_V1_DEVELOPMENT_ROADMAP_G.md) · [краткий путеводитель](docs/ARE_G1_G5_SIMPLE_GUIDE_RU.md). G1/G2 и компактный Replay выпущены; LIVE-инженер с голосом Руслан выпущен в 0.9.3, раньше исторического ориентира v2.0. Остаются общий LIVE+REPLAY аналитический домен, полноценный RACE ANALYTICS с русским текстовым Q&A, доказательные переходы в Replay, доводка LIVE на сохранённых гонках и реальной PS5, канонические имена production-модулей и финальная приёмка v1.0. Голосовой ввод/двусторонний разговор отдельно не реализованы и не включаются автоматически в v1.0. [#86](https://github.com/OldDubcev/AI-Race-Engineer/issues/86) / [#88](https://github.com/OldDubcev/AI-Race-Engineer/issues/88) остаются открытыми.


> **0.9.3 · Independent Voice Engine (released):** Launcher 2.0.1 stays unchanged. Ruslan v1.0.0 is a separate immutable Windows x64 release ZIP, with its size, SHA-256 and every member's digest bound to the signed application `version.json`. ARE checks the portable pack or its content-addressed `%LOCALAPPDATA%/AI Race Engineer/VoiceEngine/components` cache on a background worker; a missing/damaged pack downloads once from the exact GitHub release, then operates offline. Safe staged extraction and atomic publish; rejects unknown files, links, traversal and corrupt DLLs. Progress and retry in LIVE ANALYTICS; Windows male fallback explicitly identified. No telemetry or voice data sent. Source update member/size limits and published Launcher unchanged. Published from the exact successful signed 0.9.2 → 0.9.3 install/voice/rollback gate; no new Launcher.

> **0.9.3 · Completed-session radio journal (released):** Replay Studio → «Радио инженера» shows the last 500 generated radio messages with capture-time offsets and lap numbers. The journal is saved in the same completed-session SQLite file, even across Flashback, independently of cleaned game time. It records text, not audio or guaranteed playback; simulation/test phrases and abandoned sessions are excluded. Legacy recordings remain readable. An optional journal-write failure does not invalidate telemetry.

> **0.9.3 · Ruslan approved for release:** owner approved the final diction samples; retain this exact voice profile. Offline neural speech keeps native rate, smooth utterance levels, minimal 3 ms sentence-edge de-clicks, moderate EQ and natural phoneme timing. Radio text uses Russian cardinal/fraction words with correct case/number agreement for gap, lap delta, wear and penalties; contextual imperative stress overrides preserved. Seven WAV samples and real phonemization checks in CI. Physical race feedback is deferred to after release at the owner's request; signed update/rollback validation passed. Ruslan dataset CC BY-NC-SA 4.0: noncommercial release, with attribution and separate rights review before commercial distribution.

## Архив разработки 0.9.3 (исторические статусы, не текущие инструкции)

> **0.9.3 · Offline neural voice candidate (historical Dmitri iteration, superseded):** the unsigned Windows candidate now builds an isolated Piper 1.9.2 sidecar with pinned Russian male Dmitri medium model. No Python installation, credentials, internet connection or voice uploads at runtime. The model warms off the UI thread, persists between utterances and uses two-phase synth/play with fresh race-state revalidation and cancellation. Windows male SAPI remains the explicit fallback; the section shows the active backend. Candidate CI checks real frozen neural synthesis and emits WAV listening samples plus synthesis latency. Signed Launcher packaging and real Windows listening acceptance are still open. See `docs/radio-realism-093.md`.

> **0.9.3 · ERS tactical radio iteration (candidate):** ERS is not removed. An actionable charge plan requires measured gaps to both rivals, own position, persistent low reserve and a green on-track situation; defence preparation requires an actual closing rear gap. A charge-ready call is conditional on in-game Overtake Mode availability. Shared cooldown, same-rival validation, revalidation immediately before speech, and native rewind reset keep battery percentages/recovery narration off the radio. Offline RAW replay emits per-message measurements for local QA. See `docs/radio-realism-093.md`.

> **0.9.3 · RADIO realism iteration (historical, superseded):** automatic radio prioritizes nearby rivals, damage, penalties, rain, safety car, fuel deficit and tyre wear; a conditional tyre-wear trend can suggest preparing for a stop. A native FLBK resets analytics without restarting conversation; connection status is visual-only. ERS is silent except sustained critical depletion. Speech expires before playback (3–5 s), is revalidated against live telemetry and prefers a Russian male Windows SAPI voice (no automatic female fallback). Natural neural voice and Windows auditory acceptance remain open. Local offline full-race QA: `python ci/replay_radio_093.py path/to/race.sqlite` replays compressed RAW packets through the production decoder and a virtual 250 ms polling clock, with no network or data upload. The private recording is not included in the repository. See `docs/radio-realism-093.md`.

> **ARE 0.9.3 · LIVE интеллектуальный инженер, блок B (код, ещё НЕ релиз):** на основе проверенной истории последовательных кругов формируются **три осторожные контекстные рекомендации**: устойчивое снижение ERS; заметный наблюдаемый расход топлива; рост максимального износа шин текущего комплекта. Каждая рекомендация содержит численные доказательства, номера кругов, понятное действие и явно указывает, что зелёные круги/пит-стопы/условия трассы не подтверждены — **нет выдуманного прогноза до финиша, «пит-окна» или обвинения пилота в ошибке**. Native F1 25 `FLBK` (включая перемотку внутри того же круга) и `SCAR` обнуляют накопленный LIVE-контекст, не ломая RAW Replay. Используется тот же UDP-приёмник, existing UI timer и антиспам, без SQLite, новых платных API или голосового режима. Автоматические тесты проверяют источники, пропущенные пакеты, смену комплекта, Flashback и ложные срабатывания. **Стабильная версия пока ARE 0.9.2, Launcher 2.0.1.** Следующий этап C — приоритеты, настройка уведомлений, TTL и пользовательская приёмка [#155](https://github.com/OldDubcev/AI-Race-Engineer/issues/155).

> **0.9.3 · RADIO REDESIGN (незавершённый кандидат):** вместо исчезающих при восстановлении ERS карточек — единый хронологический журнал (новые сверху) и локальный Windows SAPI TTS, получающие **одни и те же подтверждённые сообщения**. Без фильтров по приоритетам; голос отключается отдельно. При отсутствии рисков инженер даёт редкие сводки с измеренными ERS/топливом; не выдумывает погоду или прогноз стратегии. История пока хранится **только в памяти текущей сессии (до 500 записей)**, перенос в архив завершённой гонки и испытание русской озвучки на реальной Windows/гарнитуре — отдельные незавершённые ворота релиза. Звук выводится на **аудиоустройство Windows по умолчанию**, а не автоматически на PS5 Pro/PULSE Elite. [Задача #162](https://github.com/OldDubcev/AI-Race-Engineer/issues/162). **0.9.3 не выпускать до повторной пользовательской приёмки.**


> **0.9.3 QA BLOCKER — реальная дождeвая гонка на 5 кругов (21.12):** владелец не увидел ни одной рекомендации; пользовательская приёмка **FAIL**, публиковать 0.9.3 нельзя. [Issue #160](https://github.com/OldDubcev/AI-Race-Engineer/issues/160). Ранние рекомендации допускаются только при двух сравнимых проверенных наблюдениях и выраженном изменении ERS/износа, без выдуманного прогноза. Новым профилям предлагается режим «Все рекомендации»; экран различает ожидание данных, отсутствие реального тренда и скрытые режимом уведомления. Стабильная 0.9.2 не изменена. Повторное PS5 QA обязательно.


> **0.9.3 · Release Gate (candidate, НЕ релиз):** [Unsigned Windows Candidate CI](.github/workflows/are-093-candidate.yml) собирает production-entrypoint Windows EXE после проверки контекстных рекомендаций на детерминированных искусственных F1 25 2026 UDP-пакетах через настоящий декодер. Это не физическая PS5 и не подписанное обновление. [Что проверять на PS5 и ограничения рекомендаций](docs/release-notes/v0.9.3.md). Публикация 0.9.3 возможна только после owner QA PASS и signed Launcher 2.0.1 upgrade/rollback gate; стабильная версия остаётся 0.9.2.

> **ARE 0.9.3 · Блок C (кандидат, не релиз):** LIVE ANALYTICS показывает актуальные советы инженера по приоритету, с указанием измеренных каналов и осторожных формулировок. Доступны режимы «Без уведомлений», «Только важное» (по умолчанию) и «Все рекомендации»; выбор сохраняется локально отдельно для каждого профиля. Устаревшие/отозванные рекомендации убираются с экрана (TTL 60 секунд, потеря сигнала, исчезновение условия); повтор допускается лишь после восстановления условия и cooldown. Никаких внешних API, новых UDP receivers или SQLite-схем. Синтетическая проверка сценариев доступна без PS5, но не заменяет финальную QA на физической консоли. **Это не выпуск 0.9.3; опубликованная 0.9.2 остаётся неизменной.**


> **ARE 0.9.3 · LIVE интеллектуальный инженер, блок A (исходники в разработке):** добавлен чистый ограниченный по памяти `app/live_race_context.py`, который на существующем UI polling получает **только проверенные LIVE facts**, запоминает измерения на переходах между кругами (до 16 якорей), хранит наблюдённые изменения топлива и ERS, отбрасывает запоздавшие поля и сбрасывает историю при смене сессии/профиля, пропаже UDP, пропусках кругов и Flashback. Эти изменения **ещё не являются советами**, не выдают подтверждённый зелёный круг, прогноз расхода, пит-окно или причину потери темпа. Новых UDP-сокетов, обращений к SQLite и платных API нет. **Опубликованная стабильная версия остаётся ARE 0.9.2, Launcher 2.0.1.** Основной план релиза: [#155](https://github.com/OldDubcev/AI-Race-Engineer/issues/155).

> **Предыдущий релиз (21 декабря 2026): [AI Race Engineer v0.9.2](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.9.2) · [AI Race Launcher v2.0.1](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v2.0.1).** В 0.9.2 выпущен **LIVE ANALYTICS**, второй раздел сразу под LIVE RACE: проверенные русскоязычные предупреждения о низком ERS и топливе, anti-spam, отдельные иконки и защита от устаревшей телеметрии. Обновление через Launcher 2.0.1, включая проверку подписанного пакета 0.9.1 → 0.9.2, сохранности пользовательских Data и отката, прошло [производственные CI-гейты](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/50816027575). Windows portable ZIP также опубликован. Дальнейшие советы инженера по стратегии/темпу **ещё в разработке**. [Результаты релиза #151](https://github.com/OldDubcev/AI-Race-Engineer/issues/151).

**История G4 QA и подготовительных испытаний (ниже).** Эти инструкции относятся к тестовым сборкам и не меняют статус опубликованной v0.9.2.

> **G4 Windows QA · замечания владельца по скриншотам (20.12.2026), PR #150:** имя тестового EXE и GitHub-артефакта исправлено на **AI Race Engineer G4 QA**; окно и верхняя панель отмечены G4. Первое создание пилота в G4 QA использует актуальный `ui.onboarding_091`, где имя инженера пустое до явного ввода. **Ранее сохранённые профили не меняются автоматически.** Порядок меню: **LIVE RACE → LIVE ANALYTICS → Обзор → REPLAY STUDIO → Профиль → Пелотон**. Для LIVE RACE (руль) и LIVE ANALYTICS (кривая телеметрии) используются два разных внешних прозрачных PNG из `assets/icons/`, а не иконка «дом». Исторический изолированный каталог `%LOCALAPPDATA%\\AI Race Engineer G2 QA` **сохранён для доступности старых QA-записей**: не переносится и не удаляется. QA-кандидат **не обновляет установленную 0.9.1**.

> **G4 · LIVE ANALYTICS — первый видимый MVP (в разработке, не релиз):** экран «LIVE ANALYTICS» зарегистрирован через `LiveScreens090` и питается тем же проверенным `ProductionLive090.latest_facts()`, что использует LIVE RACE. Первые сообщения инженера на русском языке: измеренный низкий остаток топлива (≤2 кг) и ERS (≤15%), с приоритетом, подтверждёнными полями, подавлением повторов и очисткой при смене сессии/профиля или потере сигнала. Никаких прогнозов до финиша, голосового AI, облачных/платных запросов и второго UDP. Тестовый UDP требует **полного production-host с профилем**; изолированный preview без профиля показывает отсутствие авторизованных данных. Это ранние измерительные предупреждения, а не готовый тренер, реальные пороги/UX предстоит согласовать на PS5. Стабильные ARE 0.9.1 и Launcher 2.0.1 не обновлялись. [LIVE приоритет #86](https://github.com/OldDubcev/AI-Race-Engineer/issues/86).

**Проверка LIVE ANALYTICS на Windows без PS5**

Полностью распакуйте архив Windows QA, закройте другие приёмники на UDP 20777 и запустите `LIVE ANALYTICS DEMO.cmd`. Выберите тестовый профиль. Сборка сама откроет LIVE ANALYTICS и на 24 секунды включит синтетический поток через `127.0.0.1:20777`. Python отдельно устанавливать не нужно. Обычный запуск EXE оставляет симуляцию выключенной.

На 5-й секунде ожидается предупреждение об ERS (15%), на 10-й — о топливе (2 кг). Повторное падение на 19-й секунде не должно дублировать карточки. После остановки потока и истечения времени ожидания карточки исчезают. Завершённой записи в Replay Studio не будет. Для повторной проверки закройте QA и снова запустите командный файл.

Декодер UDP передаёт ERS в процентах. При подготовке данных для инженера приложение переводит проценты в долю от 0 до 1. В LIVE RACE единицы измерения остались прежними.

> **G4 · анализ последовательных кругов — source-only (20.12.2026):** новый чистый адаптер `app/clean_lap_assessment.py` **переиспользует** существующие `lap_analytics.py` и `strategy.py` для подтверждённых времён кругов, темпа, расхода топлива и износа текущего комплекта. Принимает только уже **проверенную владельцем Flashback-clean** временную шкалу, отвергает откаты времени/кругов и не выдаёт неизвестный Safety Car-флаг за зелёный круг. Нет новой базы, UDP-приёмника, визуального экрана, API или автоматического анализа пользовательских архивов. Привязка к проверенному Replay Session, реальные замеры и пользовательская приёмка ещё впереди. **Не релиз**; ARE 0.9.1 и Launcher 2.0.1 не изменены. [G4 #144](https://github.com/OldDubcev/AI-Race-Engineer/issues/144).

> **G4 · проверенные данные о состоянии гонки (в разработке):** к существующей read-only модели LIVE добавлены измеренные значения топлива (кг), доли ERS, возраста шин (круги), номера круга и времени предыдущего круга (мс). Источник — уже декодируемые UDP-поля F1 25; контролируются владелец сессии и свежесть каждого канала. Никаких прогнозов расхода топлива, тактики пит-стопа, «валидности» прошлого круга или рекомендаций без доказательств. Добавлены отдельный pure модуль `app/measured_race_status.py` и тесты. Это исходники для v1.0, **не пользовательский релиз**; установленные ARE 0.9.1 и Launcher 2.0.1 не изменяются. [G4 #144](https://github.com/OldDubcev/AI-Race-Engineer/issues/144).

> **Текущие стабильные версии (19.12.2026):** [AI Race Engineer 0.9.1](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.9.1) и [AI Race Launcher 2.0.1](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v2.0.1). Более ранние заметки ниже являются историей разработки и не заменяют этот актуальный статус.

> **G4 в разработке — #144:** общий LIVE-приёмник теперь предоставляет дополнительное **read-only** представление измеренных фактов с проверкой владельца профиля, идентификатора сессии и **свежести каждого отдельного канала**. Чистые правила умеют описывать факт нажатия газа/тормоза; это ещё **не AI-рекомендации**. Есть синтетический bounded slow-sink benchmark и fault-injection тесты, без новой SQLite/UDP-службы. **Только source-изменения, установленное 0.9.1 не обновлялось и новый релиз не выпускался.** [Задача #144](https://github.com/OldDubcev/AI-Race-Engineer/issues/144).

> **Стабильное приложение** — [AI Race Engineer 0.9.1](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.9.1). В Launcher 2.0.0 обнаружена ошибка запуска установщика при обновлении с приложения 0.9.0; исправление подготовлено для Launcher 2.0.1. После публикации обновите сам Launcher до 2.0.1, затем установите приложение 0.9.1 его кнопкой обновления.

> **ARE 0.9.1 готовится к публикации.** Владелец принял Windows-кандидат по записи Bahrain. Для выпуска добавлен отдельный [workflow 0.9.1](.github/workflows/publish-release-091.yml): production-подпись, проверка обновления с опубликованной 0.9.0 через Launcher и откат выполняются перед публикацией. [Трекер 0.9.1](https://github.com/OldDubcev/AI-Race-Engineer/issues/117) · [Результаты проверки](docs/ARE_091_BUG_TRIAGE_20261216.md)

> **Launcher 2.0** вошёл в `main` как отдельный кандидат. В нём новый интерфейс и общая проверка обновлений приложения и Launcher. Для выпуска нужны визуальная приёмка на Windows и сквозная проверка подписанного обновления, ярлыка и отката. [PR #138](https://github.com/OldDubcev/AI-Race-Engineer/pull/138) · [Спецификация](docs/LAUNCHER_200_REDESIGN.md) · [Самообновление Launcher](https://github.com/OldDubcev/AI-Race-Engineer/issues/23)

> **ARE 0.9.1 · единая папка данных на чистой установке:** [BUGARE #120](https://github.com/OldDubcev/AI-Race-Engineer/issues/120) — Launcher и приложение используют `%LOCALAPPDATA%\AI Race Engineer` (профили/гонки в `Data`). Уже существующие данные 0.9.0 в старой `AI Race Engineer 0.9\AI Race Engineer\Data` остаются на месте и не мигрируются автоматически. [Контракт хранения и приёмка](docs/ARE_091_LOCALAPPDATA_ROOT.md). Релиз 0.9.1 ещё не опубликован.

> **0.9.1 · Replay Studio.** Исправление закрытия записи при быстрой перемотке вошло в `main`. На реальной записи Bahrain локальный Windows-прогон подтвердил перемотку, восстановление позиции при повторном входе и отсутствие замеров скорости в журнале. Изменение дедупликации учитывает содержимое события на одном кадре и покрыто регрессионными тестами. Пользовательская приёмка релизной сборки впереди. [Результаты проверки Bahrain](docs/ARE_091_BUG_TRIAGE_20261216.md#локальная-проверка-bahrain-на-windows-19122026) · [Быстрая перемотка #118](https://github.com/OldDubcev/AI-Race-Engineer/issues/118) · [Достоверность событий #93](https://github.com/OldDubcev/AI-Race-Engineer/issues/93)

> **0.9.1 · Пит-стопы в Replay Studio.** Журнал гонки получил фильтр «Пит-стопы». Событие появляется после наблюдаемого увеличения счётчика LapData на единицу, когда машина находится на пит-стопе и таймер остановки ненулевой. В Bahrain все 51 события по 22 машинам совпали с итоговой классификацией. [Проверка #93](docs/ARE_091_BUG_TRIAGE_20261216.md#пит-стопы-bahrain-по-lapdata)

> **Владелец принял Windows-кандидат 0.9.1 по сценарию Replay Bahrain.** Сборка `python ci/build_windows_candidate_090.py --version 0.9.1` использует отдельный профильный каталог `%LOCALAPPDATA%\AI Race Engineer 0.9.1 QA`. Обновление с 0.9.0 и откат проверены на Windows с тестовой подписью. Перед выпуском нужна проверка с production-подписью. [Инструкция и результаты QA](docs/release-notes/v0.9.1-windows-qa.md)

> **0.9.1 · Профили и навигация.** При создании профиля имя инженера вводится явно. Из боковой навигации убраны «Темп», «Разбор гонки» и «Шины». [Имя инженера #68](https://github.com/OldDubcev/AI-Race-Engineer/issues/68) · [Изменения навигации #114](https://github.com/OldDubcev/AI-Race-Engineer/issues/114)

> **G1–G5 простыми словами:** [Путеводитель по пяти этапам развития AI Race Engineer](docs/ARE_G1_G5_SIMPLE_GUIDE_RU.md) — назначение G1/G2/G3/G4/G5, подэтапы REPLAY STUDIO, текущий статус, четыре целевых раздела и границы v1.0. Подробный технический план остаётся в [G-roadmap](docs/ARE_V1_DEVELOPMENT_ROADMAP_G.md).

> **ARCHITECTURE FOUNDATION FREEZE · 15.12.2026:** [Правила и readiness для развития v1.0](docs/ARCHITECTURE_FOUNDATION_FREEZE_20261215.md). Подготовительный этап не блокирует **старт новых фич** (G4/G5). Полный аудит [#34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34), точность событий [#93](https://github.com/OldDubcev/AI-Race-Engineer/issues/93), Windows lifecycle [#92](https://github.com/OldDubcev/AI-Race-Engineer/issues/92) и другие риски **остаются открыты**. Это не новый релиз и не v1.0 GO на публикацию.

> **REPLAY STUDIO — аудит производительности:** для актуального G3-плеера добавлены изолированные синтетические замеры скорости построения Flashback-clean индекса, cache MISS/HIT, перемотки по времени захвата и ограниченного чтения RAW. Реальные PS5-гонки, пользовательские профили и SQLite не используются; улучшения скорости пока не заявляются. [Методика и ограничения](docs/REPLAY_STUDIO_PERFORMANCE_BASELINE.md).

> **Исторический релиз 1.8.2:** [Launcher 1.8.2](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v1.8.2) исправил frozen-зависимости `concurrent`/`hmac`; теперь новая стабильная версия — **1.8.3**. Старый релиз остаётся неизменным для отката.

> **CI / архитектурный аудит после 0.9.0:** исходный код приложения и релизные файлы не затрагиваются. PR [#109](https://github.com/OldDubcev/AI-Race-Engineer/pull/109) гарантирует запуск Linux/Windows unit-checks даже на Markdown-only PR и добавляет отдельный тестируемый прототип классификатора изменений; подключение классификатора к экономной сборке EXE проверяется в [PR #110](https://github.com/OldDubcev/AI-Race-Engineer/pull/110); подписанные релизные сборки остаются без изменений. Замеры реальной производительности и другие оптимизации выполняются по [#34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34) и [документу аудита](docs/ARCHITECTURE_CI_AUDIT_PHASE2_20261215.md).

> **Финальный релизный контракт 0.9.0:** все девять обязательных проверок имеют реальные ссылки на Windows/PS5 приёмку и GitHub Actions. Подготовлена запись `docs/ARE_090_RELEASE_ACCEPTANCE.json`, причём свидетельство test-key установки **не выдаётся за production-подпись**. Настоящая Ed25519-подпись, Windows установка и откат обязаны пройти в отдельном `signed-install` job ДО публикации. Один раз после защищённого merge приёмки в `main` запускается контролируемый production-release workflow; при любом провале публикации не будет. [Документация](docs/ARE_090_PRODUCTION_RELEASE_PIPELINE.md).

> **G5 обязательный production-контроль:** процедура выпуска 0.9.0 теперь включает отдельный Windows CI job `signed-install` после настоящей Ed25519 подписи: реальный опубликованный update_worker из v0.8.4 устанавливает подписанную 0.9, запускает bootstrap, затем проверяется откат на 0.8.4 и целостность Data. `publish` технически зависит от успеха этого job; тестовым ключом подменить нельзя. [Подробнее](docs/ARE_090_PRODUCTION_RELEASE_PIPELINE.md).

> **G5 Windows upgrade test:** отдельный изолированный CI-сценарий `ci/verify_090_legacy_updater_ci.py` теперь использует **реальный старый update_worker.py из тега v0.8.4** и временный тестовый Ed25519-ключ: проверяет установку bridge-пакета 0.9.0, старт нового bootstrap, откат на 0.8.4 и неизменность Data. Это не production-подпись и не публикация; результаты считаются подтверждёнными только после успешного Windows Frozen Smoke. [Контракт](docs/ARE_090_PRODUCTION_RELEASE_PIPELINE.md).

> **Совместимость реального Launcher 1.8.1:** релиз 0.9.0 проверяется с **опубликованным бинарным лаунчером от v0.8.4**, а не только со свежесобранным тестовым EXE. Старый подписанный установщик требует входной файл `race.py`; для подписанного пакета 0.9.0 готовится минимальный контролируемый bridge `ci/release090_legacy_entry.py` → `production_bootstrap_090.py`. Оригинальный `app/race.py` 0.8.4 остаётся побайтно неизменным. Не считать переход/откат пройденным, пока он не подтверждён в Windows и на production-подписи. [Детали](docs/ARE_090_PRODUCTION_RELEASE_PIPELINE.md).

> **Подготовка source-release 0.9.0:** теперь production-упаковка использует временный проверенный `out/release-090/version.json`, созданный только после прохождения release gate, вместо перезаписи подписанного baseline `app/version.json` 0.8.4. Отдельная Windows-сборка и Ed25519 source-bundle используют идентичный manifest. История 0.8.4, пользовательские записи и предыдущие версии не изменяются. Подробности: [release pipeline](docs/ARE_090_PRODUCTION_RELEASE_PIPELINE.md).

> **Решение владельца 15.12.2026 — feedback DEFERRED:** ради компактной 0.9.0 не блокируем релиз отсутствием приватной отправки отчётов. Сетевой submit в публичный GitHub остаётся **отключён**, локальные отчёты/очередь работают. [Backlog #102](https://github.com/OldDubcev/AI-Race-Engineer/issues/102). Релизный контракт обновлён до `ARE-0.9.0-compact-v2-feedback-deferred` (9 обязательных технических gates). Подписанное обновление и откат **по-прежнему обязательны**.

> **P0 privacy — 15.12.2026:** основной GitHub теперь PUBLIC. Старый feedback-модуль отправлял отчёты и вложения в него, ошибочно обещая приватность. До настройки отдельного приватного получателя отправка в процессе 0.9 заблокирована, локальные отчёты сохраняются. **Не отправляйте отчёты из установленной 0.8.4.** По решению владельца это **НЕ блокер 0.9.0**: приватная отправка перенесена в [issue #102](https://github.com/OldDubcev/AI-Race-Engineer/issues/102); 0.9 хранит отчёты локально, передача в публичный GitHub заблокирована. Подробности — [компактный контракт](docs/ARE_090_MINIMUM_RELEASE_SCOPE.md).

> **0.9.0 production publish route (15.12.2026):** исходный 0.8.4 release workflow переведён в ручной режим, чтобы он не опубликовал 0.9.0 со старыми пакетами. Для утверждённой 0.9.0 подготовлен отдельный [ручной workflow](.github/workflows/publish-release-090.yml) с проверкой исходников, Windows-переносимой сборкой, Ed25519 подписью и проверкой хэшей. Он **не запускается** до завершённой приёмки и утверждённого `app/version.json` версии 0.9.0. Launcher 1.8.1 остаётся отдельной работающей версией. [Границы и требования](docs/ARE_090_PRODUCTION_RELEASE_PIPELINE.md).

> **Frozen Launcher smoke (15.12.2026):** кандидатный workflow теперь дополнительно собирает настоящий Windows Launcher и проверяет его запуск установленного v0.9.0 source-entrypoint в изолированном CI-окружении. Staging source **НЕ подписан production-ключом**, не публикуется и не устанавливается пользователю; проверка тестовой Ed25519-подписи/отката остаётся отдельно. Это технический gate, не финальная Windows/PS5-приёмка.

> **RELEASE GATE 0.9.0 — 15.12.2026:** критерии автоматической проверки подписи и приёмки обновлены до утверждённого [компактного scope](docs/ARE_090_MINIMUM_RELEASE_SCOPE.md). Историческая полная parity 0.8.4 больше не обязательна, но подписанный Launcher, профили, LIVE/PS5, запись, базовый Replay, защита данных и реальная Windows-приёмка обязательны. Feedback-сеть отложена до отдельного релиза (#102), не является release gate 0.9.0. CI-кандидат 0.9 пока **не выпуск**; файл приёмки не создан без доказательств.

> **ДЕЙСТВУЮЩАЯ ПОЛИТИКА — 15.12.2026:** утверждён переход от монолитной 0.9.0 к компактной 0.9.0 и последующим 0.9.x. Актуальные правила, границы и реестр устаревших утверждений: **[DEVELOPMENT_AND_RELEASE_POLICY.md](docs/DEVELOPMENT_AND_RELEASE_POLICY.md)**. Исторические планы/QA-блоки ниже сохраняются как свидетельства, но не определяют новый release scope. Не merge/release без parity и приёмки.

---

## BUGARE #93 — Bahrain real-archive QA: active Participants + journal exclusion (15.12.2026)

**Owner redacted Bahrain diagnostic:** `player_car_index=21`, `participants_active_counts=[22,22,20]`, `player_index_within_active_samples=2`, `player_slot_name_present_samples=3`, three same-session Participants snapshots. Previous overly strict player-identity consensus rejected all three snapshots as soon as the late `m_numActiveCars=20` snapshot had `21 >= 20`, even though the earlier two snapshots **legitimately included index 21**. This dev change computes player/each-car consensus **only over snapshots where that specific index is within the active range**. The late out-of-range record is *not proof of a name mismatch* and is never read as authoritative identity. Two in-range snapshots must still agree; an in-range name/team conflict or no valid observations yields `Не определено`. Same UID/player index and source provenance guards still apply. The actual Bahrain driver/team may now be recovered; it MUST be verified by owner before acceptance.

**Owner UX decision: REMOVE SPTP (Speed Trap) from race-event journal**, including «Последние 40», «Только важные», advanced full-history search, category menu, digest and user-visible event timeline. Speed-trap remains a verified source message in `CleanEventMarkers090.markers` and the read-only original source and is retained for **explicit QA diagnostics/future speed analytics**; the visible journal instead uses `journal_markers` and excludes `SPTP` in all its query methods. This prevents technical trap measurements from displacing meaningful race incidents in the last-40 window. Eight source SPTP messages between 05:10 and 05:15 have **eight distinct UDP car indices** (2,6,8,10,11,14,16,20); none are pit stops. Counts 618 SPTP, 990 OVTK etc are source messages, NOT unique pit stops/overtakes. No source data deleted.

**Tests and acceptance:** new regression for Bahrain 22→22→20 player21, conflict among two valid observations, correct empty/fail-closed behavior, preserved source SPTP but not UI, 618-sample journal bound, advanced search/menu exclusion, redacted diagnostic preservation. Full Windows/Linux unit + packaged Windows QA and Visual Preview must pass on final HEAD. **G3.3C USER QA / P0 #93 remain OPEN** pending actual pilot/team validation and later verified pit-stop events. Main, signed v0.8.4 and Launcher unchanged.

---

## BUGARE #93 — Bahrain QA: player index 21 vs participant validity (15.12.2026)

**User-supplied redacted QA v1:** Race / Bahrain, playerCarIndex=21, three verified Session snapshots and three Participants snapshots, 20 participant names; pilot+team UNKNOWN. This does **not** prove m_numActiveCars=20, only that 20 names could be validated by the existing decoder. Official EA 2026 UDP allows **24 car slots**, but Participants validity is constrained by `m_numActiveCars` (range 0–24). New unit tests prove that player index 21 is accepted when `numActiveCars>=22`, but rejected when `numActiveCars=20`. Under no circumstances silently promote bytes in a slot beyond `m_numActiveCars` into verified driver/team data.

**Redacted QA extension** (same `Скопировать QA` user-triggered button, no extra SQLite scanning or automatic upload): output `participants_active_counts` from all sampled #4 packets; number of samples in which player index is in active range; count of samples containing non-empty name bytes in player slot even when outside active range (diagnostic-only, never identity). A targeted **05:10–05:15** focus shows event counts, distinct raw car indices and up to 30 source event rows; still no driver names, session UID, profile, source database bytes or filesystem paths. The original source reports **990 OVTK, 618 SPTP, 40 COLL, 8 PENA, 7 SCAR, 2 RTMT + three finishing/summary messages**; these are processed packet messages, not unique racing actions. No assumption that 8 earlier speed traps were duplicates until real focus data is inspected.

**Acceptance gate:** user reruns QA on same Bahrain, shares redacted v2 JSON and verifies new passport reason; exact database file remains untouched. Follow-up fixes depend on real active counts and focused event evidence. G3.3C / #93 NOT USER PASS, PR #81 Draft, main/v0.8.4/Launcher unchanged.

---

## BUGARE #93 — безопасная пользовательская диагностика недостающих участников

В dev QA `REPLAY STUDIO` введена кнопка **«Скопировать QA»** в верхней шапке; по явному нажатию пользователя копирует в буфер небольшой JSON технической диагностики. Никаких raw UDP, путей файлов, UID сессии, имён участников, команд, названий профилей или иных персональных данных в JSON не входит. Включены только тип сессии/трасса, индекс управляемой машины, причина отсутствия Participants, число проверенных снимков/имён и количество событий по кодам, а также **не более 30** первых типизированных событий с относительным временем, UDP-индексами машин и sequence ID. Это позволяет отличить отсутствие `Participants #4` от противоречий в метаданных исходного Bahrain и проверить повторяемость сигналов, не пересылая ~875 МиБ SQLite. Работает на готовом in-memory worker snapshot, **не открывает SQLite/не делает новых файлов и не отправляет ничего автоматически**. Ожидается ручной QA исходного Bahrain и P0 пока OPEN.

---

## BUGARE #93, #92 — этап 2: смысл штрафов и изоляция Tk CI (15.12.2026)

**G3.3C всё ещё USER FAIL / G3 OPEN.** По подтверждённой структуре EA 2026 EventDataDetails расшифровка `PENA` различает предупреждения, временные штрафы и подтверждённые аннулирования круга (коды penaltyType 10–15), известные infringementType переводятся в конкретные нарушения, неизвестные коды остаются номерами вместо выдуманного содержания. Имя пилота / team из отсутствующих Participants не восстанавливается искусственно. Остаётся не реализован verified детектор **настоящего посещения боксов** по `LapData m_pitStatus/m_numPitStops`; `SPTP` = speed trap.

**Windows Tcl QA:** общий набор стандартного `unittest discover` дважды завершился `Tcl_AsyncDelete` при начале фонового live-worker теста, после предыдущих GUI-тестов. Это риск межтестового освобождения старого Tk-интерпретатора не в UI-потоке. Для Windows добавлен `ci/run_windows_unit_isolated.py`: тот же полный набор файлов `tests/test_*.py` выполняется с real Tk **в отдельном Python-процессе на модуль**, после завершения каждого Tcl-интерпретатор уничтожается вместе с процессом; отказ любого теста, авария, timeout и исчезновение значительной доли набора являются красным CI. Linux продолжает обычный запуск. Это не заменяет тестирование настоящей сборки и не является оправданием для скрытия конкретных провалов.

Требуются успешные Windows/Linux workflow, frozen Windows QA, затем реальный Bahrain: участники, команды, осмысленные штрафы, уникальность событий/пакетов, производительность. `main`, v0.8.4 и Launcher не изменены.

---

## BUGARE #93 — этап 1: проверяемые подробности EventData (15.12.2026)

**G3.3C USER FAIL / G3 OPEN:** после Bahrain QA исправлена ошибка `SPTP` = speed trap (коммит 9c765b0). Текущий dev-этап дополняет обработчик **EventDataDetails** из официальной EA 2026 Season Pack UDP spec: typed `OVTK` (кто кого), `COLL` (два участника и severity), `PENA` (виновник, второй участник, код штрафа, нарушение, круг), `SPTP` (автомобиль и измеренная скорость), `RTMT` (автомобиль и причина), `SCAR` (тип и событие), `RCWN` (победитель). Недопустимые payload/индексы не превращаются в гоночные факты. Подтверждённые имена сопоставляются с `Participants #4`, проверенным UID и источниками выбранного CLEAN архива. **При отсутствии имён показывается именно UDP-индекс машины**, а не выдуманный гоночный номер/фамилия.

**Защита от ложных повторов:** для dedup используется только совпадающая проверенная пара `session UID + overallFrameIdentifier + game time + code + event payload`. Похожие сообщения в разных кадрах не удаляются, поскольку могут быть разными событиями. Без прямой проверки Bahrain нельзя заявлять, что все дубляжи устранены. Полная исходная SQLite сохраняется без изменения; чтение идёт в существующем owned Replay worker, а UI потребляет уже подготовленные данные.

**Диагностика паспорта:** отображаем причину неизвестного участника: отсутствуют Participants #4 в сохранённой CLEAN-истории; несовпадает UID/player index; конфликтуют имена; отсутствует/неизвестен team ID. Количество sample-пакетов и существующие source refs доступны в bounded context; сами значения не угадываются по профилю или имени файла. Пока не изучен реальный Bahrain, нельзя уверенно определить конкретную причину.

**Остаётся P0:** полноценные пит-стопы из подтверждённых `LapData m_pitStatus`/`m_numPitStops`, проверка неоднозначных повторов, точная классификация штрафов по официальным enum, проверка имен и деталей на исходном Bahrain, новые приёмочные QA скриншоты. **Этот этап не закрывает #93 и не является полной пользовательской приёмкой.** Main, v0.8.4 и Launcher не меняются.

---

## P0 QA-блокер G3.3C: смысловая корректность событий (15.12.2026)

**По результатам пользовательского Bahrain QA 4b9d20a — 15 PASS / 1 FAIL плюс серьёзный вопрос о достоверности всех событий. Не принимать G3.3C и не использовать текущие сообщения для выводов G4/G5.** Подтверждена фундаментальная ошибка: официальный код F1 `SPTP` = **Speed Trap Triggered / замер скорости**, а не pit stop. В этом функциональном исправлении `SPTP` переименован на всех пользовательских экранах, удалён из фильтра «Только важные» и тесты обновлены. **Это не реализация детектора пит-стопов**: настоящие пит-стопы ещё нужно доказывать по LapData и переходам pit state/numPitStops, а детали EventData payload и участники пока не декодируются полноценно.

**Обязательная работа до user PASS:** [GitHub Issue #93](https://github.com/OldDubcev/AI-Race-Engineer/issues/93): корректные индексы/имена гонщиков для OVTK/COLL/PENA/RTMT/SCAR/SPTP; доказательная дедупликация, не теряющая самостоятельные события; диагноз «Не определено» у пилота и команды на исходном Bahrain; контроль отсутствующих Participants #4 и конфликтов; проверка правильности всех смысловых ярлыков по официальной EA 2026 UDP spec; отдельные real-archive и GUI проверки. Пока открытый архив Bahrain не разобран, **не заявлять**, что 8 сообщений — 8 уникальных speed traps или что водитель/команда восстановлены. Основной read-only clean pipeline и source SQLite не изменять.

## G3.3C — паспорт гонки и события по времени (dev, 15.12.2026)

**Техническая реализация внесена в dev, до CI/Windows EXE и реальной Bahrain-приёмки не считать принятой.** UX с учётом обратной связи владельца: спокойная единая хронология-плеер без «музыкальной дорожки» из тысяч маркеров; навигация «← К списку записей» вынесена **в шапку REPLAY STUDIO**; Active Aero остаётся внутри карточки автомобиля, с более заметным заголовком и прежней строгой логикой ON/OFF/«—».

В блоке **СОБЫТИЯ ГОНКИ** два основных режима: **«Последние 40» (по умолчанию)** и **«Только важные»**. Обе ленты связаны с текущим **очищенным игровым временем**, показывают **не больше 40 подтверждённых сообщений в хронологическом порядке**, без будущих событий, фильтрация важных PENA / COLL / SPTP / SCAR / RTMT происходит **до** отсечения. Аннулированные круги не придумываем — пока нет проверенного Event decoder для этой категории. Предусмотрены ручная прокрутка без автопрыжков и **«К текущим событиям»**, а полный журнал остаётся доступен через вторичный поиск.

**Паспорт выбранной записи** под REPLAY STUDIO: **тип сессии / трасса / пилот / команда**. Источники — только проверенные Session #1 и Participants #4 из retained Flashback-clean индекса в **существующем read-only Replay worker**, с форматом EA 2026 Season Pack, player car index, проверками session UID и исходных последовательностей. Team ID декодируется только по известному mapping, неизвестный ID и конфликты показываются «Не определено». Никакого угадывания по файлу SQLite, профилю ARE или LIVE-сессии. Один bounded context snapshot возвращается из worker open, host-owned G3.2 Session Engine сохраняет его при SESSION RESUME и очищает при смене записи. Метаданные сохраняют source sequences для будущей G4/G5 аналитики, **не создают AI-анализа в G3**.

**Граница приёмки:** прогнать pure chronology/context tests и настоящие Tk GUI тесты на Windows, полный Windows/Linux unit, packaged G3 QA и визуальный Windows preview; затем реальное подтверждение владельцем на Bahrain (все четыре поля должны быть достоверны или честно недоступны). Существующие G3.1 CACHE HIT, G3.2 SESSION RESUME, profile guard, raw archive и G3.3A/B остаются. Main, подписанные v0.8.4 и Launcher не изменяем. **G3.3C и общий G3 OPEN** до пользовательской приёмки.

---

## G3.3B — продуктовая композиция REPLAY STUDIO (dev, 15.12.2026)

**Готовый к реальной QA технический срез после G3.3A; проверенная версия `b26e003`: Windows 611 unit PASS, Linux 611 PASS (61 skips GUI), Windows G3 QA EXE и Visual Preview PASS.** В следующем небольшом изменении добавлена понятная легенда таймлайна (повторная CI-проверка обязательна); **UX пользовательская приёмка на настоящей Bahrain НЕ ПРОВЕДЕНА, G3.3A/B OPEN**. Новый `ui/replay_studio_layout_090.py` собирает заголовок, проверенные графики и компактную карточку «Автомобиль» в верхнем ряду; ниже — **одну видимую хронологию с управлением и игровым временем**, затем журнал. `ttk.Scale` пока остаётся лишь невидимым internal state readback для совместимости приёмочных тестов, не является второй публичной полосой перемотки. Адаптивность 100/125/150% DPI — двухколоночное/одноколоночное расположение и вертикальная прокрутка. Скоростной график получил честно подписанную динамическую ось, легенду и hover реальных значений; данные всё ещё поступают только из очищенного проверенного worker-index без дублирующих потоков.

Журнал: `ui/replay_journal_090.py` показывает по умолчанию **одну группу на тип сообщения** с количеством подтверждённых сообщений вместо 84 страниц; детальная история доступна через категории, поиск, bounded `Показать ещё`, точный переход к времени. Повторяющиеся OVTK — **сообщения**, не уникальные обгоны. Compact Aero: `ui/replay_aero_presentation_090.py` показывает **ON = подтверждённый Straight, OFF = подтверждённый Corner, «—» = неизвестно**, доступность — отдельной строкой; не порождает OFF на отсутствии данных. Функции G3.1/G3.2, видимая навигация G3.3A и privacy/ownership остаются неизменными. Добавлены pure regression tests и настоящий Windows Tk smoke; **реальное Bahrain UI sign-off остаётся обязательным**. Внутренний RAW diagnosis и исходная SQLite не удалены. `main`, подписанная v0.8.4 и Launcher не меняются.

---

**Тестовые доказательства G3.3B:** [Windows/Linux Unit #552](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49395550343), [Windows QA EXE #120](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49395550390), [Windows Visual Preview #232](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49395550346). Прогоны относятся к `b26e003`, последующий код также требует успешного CI. Финальную композицию тестируем по пользовательским скриншотам, а не только по Tk unit.

## G3.3A — REPLAY STUDIO как самостоятельный пользовательский раздел (dev, 15.12.2026)

**Реализован кодовый срез, технический CI/Windows QA и пользовательская приёмка пока не проверены.** Видимый пункт левой навигации — **REPLAY STUDIO**, внутри — единая библиотека завершённых записей текущего профиля. Выбор из библиотеки открывает **только каноническую Flashback-clean историю** в том же host-owned ReplaySession090, без кнопок RAW/CLEAN и без устаревшего перехода в «Обзор» как отдельного действия. RAW source, ReplayOverviewController и внутренние diagnostic API не удалены. Для стабильности уже принятых API внутренний route key всё ещё `replay`; это **идентификатор**, а не старый вложенный пользовательский раздел. Вторичное подключение SQLite остаётся под прежним guard, без модификации RAW. В **этом же функциональном коммите** настроены короткие индивидуальные `run-name` GitHub Actions (Unit Tests / Visual Preview / Windows QA Build) без изменений триггеров/работы. Изменены GUI regression tests. **G3.3B — следующий обязательный подэтап**, все его UX-пункты и real Bahrain sign-off остаются открытыми.

---

## G3.3 — УТВЕРЖДЁННЫЙ UX-КАНОН REPLAY STUDIO (14.12.2026)

**Продуктовый gate: G3.3 QA на d317220 НЕ принят пользователем из-за неверной навигации и чернового UX (даже при успешном CI).** Обязательная спецификация: [docs/ARE_G3_3_REPLAY_STUDIO_UX_SPEC.md](docs/ARE_G3_3_REPLAY_STUDIO_UX_SPEC.md). **G3.3A:** единственный верхнеуровневый раздел REPLAY STUDIO вместо Replay, библиотека и выбор записи внутри, автоматическое открытие только Flashback-clean истории; кнопки RAW / «Очищенный Replay» убрать из публичного UX, RAW сохранить только для внутренней диагностики. **G3.3B:** дружелюбные синхронные графики, единая хронология-плеер, журнал смысловых сгруппированных событий вместо 84 страниц, компактная карточка «Автомобиль» с Active Aero. Для Aero строго **ON = подтверждённый STRAIGHT MODE, OFF = подтверждённый CORNER MODE, «—» = недостаточно достоверных данных**; доступность передачи отдельно, никакого ложного OFF. **До реализации G3.3A и G3.3B не просить новую пользовательскую приёмку старой компоновки.** G3.1/G3.2 сохраняются; main/v0.8.4/Launcher не меняются.

---

## G3.3 — REPLAY STUDIO: синхронные графики и адаптивный workspace (dev QA)

**Технический срез от 14.12.2026; Windows/Linux CI и Windows G3 QA/Visual Preview PASS на кодовом SHA `3819a1a` (Windows 604, Linux 604, 61 Tk GUI skips). Пользовательская Bahrain UI/Performance приёмка пока не проведена.** Экран CLEAN Replay теперь называется **REPLAY STUDIO**; единая проверенная игровая шкала времени управляет профессиональными графиками **скорость / газ / тормоз**, таймлайном событий, плеером и текущими компактными показаниями. График кликабелен и использует тот же `seek` существующего `ReplaySession090`; отдельного SQLite-reader/плеера/UDP-потребителя/аналитического engine нет. Данные попадают на графики **только** из официального F1 25 telemetry packet #6 с валидной длиной, профилем, session UID, chronologically retained `CleanReferenceCollection090` и source rowid; при пробелах и смене Flashback-ветки соединительная линия разрывается, неподтверждённые каналы отмечаются отсутствующими. Чтение ограничено **96 выборками на окно** в том же worker-потоке, график перестраивается не чаще одного раза в 2 игровых секунды при воспроизведении, не выполняет SQLite/I/O в Tk UI и не пересканирует Bahrain. Начальный viewport — 0–12 игровых секунд; при просмотре — до 24 секунд назад и 12 вперёд. Режим RAW остаётся диагностикой и не выдаёт захваченное время за исправленную историю. Рабочая область на широких окнах делится на телеметрию/события и перестраивается в один столбец на узких или при 125/150% DPI с вертикальной прокруткой; основная шкала и кнопки остаются наверху.

**Windows Tk lifetime mitigation (BUGARE-0092):** `AppShell090` явно удаляет PNG-ресурсы логотипа и навигации на UI-потоке при уничтожении оболочки; иконка окна создаётся один раз на Tk-root, повторное создание AppShell не осиротляет предыдущий `PhotoImage`, ресурс освобождается в обработчике уничтожения самого root. Добавлен реальный Tk-тест очистки ресурсов. Это прицельное исправление жизненного цикла, а не отключение GC или пропуск тестов. Полный Windows unit на `3819a1a` прошёл 604/604; BUGARE-0092 остаётся открытой до проверки стабильности нескольких прогонов и финального G3.6.

**Обязательные доказательства:** `tests/test_090_replay_traces.py` (ограничение выборки, пропуски, source-binding, Flashback seam, реальные каналы), `tests/test_090_replay_tk_smoke.py` (Tk chart + responsive), полный Windows/Linux CI, Windows QA frozen EXE и реальная приёмка на Bahrain. Это **G3.3, не G3.4**: русский смысл событий и Active Aero семантика отдельно, как и evidence deep-link G3.5. Заголовок Windows QA исправлен с `G2 LIVE QA` на `G3 QA · LIVE/REPLAY` отдельным build-label патчем, не изменяющим логику. [Windows unit](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49383648835), [Windows QA EXE](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49383648517), [Visual Preview](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49383648637). G3 и PR #81 остаются открытыми; v0.8.4 / Launcher / `main` не затронуты.

---

## G3.2 — host-owned Replay Session Engine: пользовательская приёмка PASS (14.12.2026)

**Реализовано и подтверждено на настоящей Bahrain ~875 МиБ (14.12.2026); Windows/Linux unit CI, G3 QA EXE и Windows Preview — PASS на SHA `e3bfd38`.** Реализован `ui/replay_session_090.py`: выбранная запись, одно соединение с SQLite, индекс Flashback-clean, clock/playhead и последнее проверенное состояние принадлежат `OwnedReplayHost090`, а не временной Tk-панели. При переходе Replay → Обзор → Replay панель уничтожается, но Session/transport сохраняются, воспроизведение автоматически ставится на паузу; перед повторным показом предыдущих данных worker проверяет владельца, активную запись и fingerprint файла; пока Replay виден, даже на паузе, лёгкий heartbeat worker повторяет проверку примерно раз в 1,5 с и инвалидирует сессию при отзыве доступа. Возврат не запускает повторную индексацию; в диагностике `SESSION RESUME` вместо выдуманного `CACHE HIT` или повторного времени загрузки. Явное «К списку», смена профиля и закрытие host освобождают сессию; изменение архива или отзыв прав не дают восстановить предыдущую картину. RAW и CLEAN используют один и тот же ownership-принцип, но не два одновременных worker-а. Добавлены детерминированные сценарии `tests/test_090_replay_session.py` и настоящая Tk/SQLite интеграция в `tests/test_owned_replay_host_090.py`. **Пользовательская приёмка G3.2 — PASS.** Replay → Обзор → Replay: прежняя позиция **22:01 / 49:01**, пауза, `SESSION RESUME`, данные и события остаются на месте без повторного построения индекса. Нажатие «К списку», затем повторный выбор Bahrain CLEAN: новая сессия **00:00 / 49:01**, `CACHE HIT 0,9 с`, отсутствует `SESSION RESUME`; повторная индексация не запускается. Оба сценария пользователь подтвердил скриншотами с основного Windows ПК. Полный Windows Tk/SQLite тест на настоящую кнопку «К списку» и повторное открытие, а также Linux suite прошли на SHA `e3bfd38` ([unit](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49379263487), [QA EXE](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49379263499), [Preview](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49379263485)). BUGARE-0089 — закрываем по доказательствам, отдельные не прошедшие личную пользовательскую проверку сценарии смены профиля и активной записи остаются в плановой финальной G3.6-регрессии; worker ownership guards покрыты unit-тестами. Сами снимки и личную SQLite в публичный GitHub не загружаем. Никаких изменений signed v0.8.4 / Launcher / `main`.

---

## G3.1 — Bahrain: пользовательская приёмка кэша PASS (14.12.2026)

**Результат владельца на реальном Windows ПК, Bahrain ~875 МиБ, 49:01:** первое открытие **27,4 с / CACHE MISS** (индекс 26,7 с), повторное из Replay **0,9 с / CACHE HIT** (индекс 0,2 с), повторное после полного закрытия и нового запуска приложения **0,9 с / CACHE HIT** (индекс 0,2 с). До G3.1 измерено 43,6 с первое и 29,3 с повторное открытие. Повторный доступ ускорился в **32,6 раза**, длительность снизилась на **96,9%**, целевой ориентир ≤2 с достигнут. Пользователь отдельно подтвердил корректную работу Play/Pause/Seek/событий. Три пользовательских скриншота сохранены в приватном чате; не загружать в публичный GitHub оригинальные файлы гонок/личные данные.

**Точный статус:** пользовательская проверка основного G3.1 performance-сценария — PASS, но [BUGARE-0090](https://github.com/OldDubcev/AI-Race-Engineer/issues/90) остаётся **OPEN** до проверки SHA исходного файла / 15 Flashback / инвалидации кэша на конечной Windows-сборке и CPU/RAM на HP ProBook. Проверки CI на кодовом `0880b0d` прошли; позднейший документационный `c13d1dd` получил нестабильный Windows unit crash `Tcl_AsyncDelete` при успешных Linux/Windows QA/Preview, зафиксировано [BUGARE-0092](https://github.com/OldDubcev/AI-Race-Engineer/issues/92). Это не отменяет реальных результатов пользователя, но **не позволяет объявить последний HEAD полностью зелёным**. Весь этап G3 по-прежнему открыт, следующий функциональный пункт — G3.2 host-owned session ([BUGARE-0089](https://github.com/OldDubcev/AI-Race-Engineer/issues/89)). Отдельное обязательство до v1.0: канонизация production-модулей без `_090` [NARE-0088](https://github.com/OldDubcev/AI-Race-Engineer/issues/88), после performance QA и отдельными проверяемыми изменениями. Продуктовый релиз, `main`, подписанные v0.8.4 и Launcher не изменены.

---

## Обязательный архитектурный gate перед v1.0 — имена production-модулей (14.12.2026)

Решение владельца: **не развивать цепочку файлов `*_090.py → *_100.py → *_110.py`** в основном коде приложения. Промежуточный суффикс `_090` был полезен для изоляции dev v0.9.0 от signed v0.8.4, но при merge в `main` имена сохранятся. В ветке G3.1 обнаружены **36 `*_090.py` внутри `app/`** (62 Python-файла во всём репозитории включая tests/CI). Перед финальным **v1.0 release candidate** обязателен отдельный проверяемый рефакторинг: инвентаризация импортов и коллизий с legacy-модулями, стабильные доменные имена/пакеты, один канонический service owner, обновление entrypoints, PyInstaller `--hidden-import`, QA/workflows, полные Linux/Windows и frozen EXE тесты, регрессия LIVE/Replay/Flashback/профилей/Launcher. Версии форматов данных, UDP и кэша сохраняются независимо от имён Python-файлов; исторические тесты и нужные совместимые адаптеры допускаются с обоснованием. **G3.1 Bahrain QA сначала, миграция после пользовательской приёмки G3.1, до v1.0 RC — без исключений без явного согласования.** Текущий статус: **запланировано, не реализовано**, релиз v1.0 без прохождения gate = **NO-GO**. Подробности: [архитектурный контракт](docs/ARE_V1_AI_ENGINEER_PRODUCT_ARCHITECTURE.md), [G1–G5 roadmap](docs/ARE_V1_DEVELOPMENT_ROADMAP_G.md), [NARE-0088](https://github.com/OldDubcev/AI-Race-Engineer/issues/88) и [TRACKARE-0050](https://github.com/OldDubcev/AI-Race-Engineer/issues/50). `main`/v0.8.4/Launcher этим документальным решением не меняются.

---

## G3.1 — безопасный постоянный кэш Replay (14.12.2026)

В ветке `feature/are-090-race-control-peloton-fidelity` добавлен экспериментальный бинарный кэш Flashback-clean индекса (`app/replay_index_cache_090.py`). При первом открытии индекс строится из авторизованной SQLite (CACHE MISS), при повторном используется отдельный файл кэша (CACHE HIT) после проверки владельца, read-only SQLite cursor, OS fingerprint (размер/mtime/ctime/inode), SHA-256 и граничных RAW-пакетов. При повреждении/устаревании кэша — CACHE INVALID и безопасное перестроение. SQLite неизменна; writer-active/foreign-profile доступ запрещён; незавершённый Flashback не кэшируется. В GUI отображаются реальные секунды индексации и статус HIT/MISS/INVALID. Синтетические регрессионные тесты — `tests/test_090_replay_index_cache.py`; ещё нужны CI PASS и реальный замер Bahrain 875 MiB (до оптимизации: 43,6 с первое и 29,3 с повторное открытие). Это только G3.1, не решение G3.2 по сохранению позиции. `main`, подписанные v0.8.4 и Launcher не изменены.

---

## GitHub Issues: аудит, единая нумерация и дефекты v1.0 (14.12.2026)

Проведена [полная ревизия 45 GitHub Issues](docs/ISSUE_AUDIT_2026-12-14.md): 30 открыты, 15 закрыты. Все названия приведены к схеме `NARE-####` (функция/архитектура), `BUGARE-####` (дефект), `TRACKARE-####` (релизный tracker), `QAARE-####` (небаговый тест), где `####` — номер GitHub Issue; старые BUG/FEAT алиасы сохранены. [Новые правила](docs/ISSUE_TRACKING_POLICY.md). Зафиксированы BUGARE-0089 (Replay теряет сессию при переключении) и BUGARE-0090 (Bahrain повторно индексируется ~28 секунд); это **открытые баги**. Исторические #31, #60, #85, #47 закрыты с объяснением и ссылками-преемниками, не выданы за завершённую функциональность. CI не подтверждает пользовательскую приёмку и не снимает остальных release blockers. Изменения этого аудита касаются только Issues и документации, а не production/release кода.

---

## Новый roadmap v1.0 (14.12.2026) — G3→G5 и старт G3.1

Владелец утвердил новый план на основе [единой архитектуры AI-инженера](docs/ARE_V1_AI_ENGINEER_PRODUCT_ARCHITECTURE.md). [План разработки по G](docs/ARE_V1_DEVELOPMENT_ROADMAP_G.md): G1 интеграция / G2 PS5 UDP+запись (18/18 аппаратных проверок) / **G3 REPLAY STUDIO** (текущий этап — ускорение, общее состояние, UX, графики, доказательные ссылки) / G4 общий LIVE+Replay аналитический движок / G5 LIVE ANALYTICS + RACE ANALYTICS с русским текстовым Q&A и финальная приёмка v1.0. Исторически голос относился к будущей v2.0; обновление 22.12.2026: односторонняя радиосвязь уже выпущена в 0.9.3, двусторонний голосовой диалог не реализован. Границы разделов зафиксированы, нельзя дублировать плеер, AI-инженера или аналитику в разных экранах.

**Первый технический шаг G3.1:** в CleanReplayTransport090 добавлены фоновые монотонные замеры раздельных фаз подготовки clean index, открытия SQLite, верификации событий и установки in-memory references; возвращается `load_timings_ms` (включая total). QA-экран при первом открытии показывает реальные секунды загрузки и фаз для измерения узких мест на Bahrain. Это **не ускорение и не кэш**, пока только подтверждённая диагностика. Исходный SQLite, производственный файл данных, signed v0.8.4, Launcher и main не изменяются. Regression tests покрывают целостность и корректную суммарную длительность этапов; точные результаты CI финального коммита ещё предстоит проверить.

---

## Решение владельца продукта: Replay Studio + единый AI-инженер (14.12.2026)

**Утверждена целевая архитектура ARE v1.0:** [полная спецификация](docs/ARE_V1_AI_ENGINEER_PRODUCT_ARCHITECTURE.md) · [tracking #88](https://github.com/OldDubcev/AI-Race-Engineer/issues/88). Главная цель — полезный русскоязычный **LIVE** гоночный инженер, доказательный послегоночный брифинг и ответы AI на вопросы о **конкретной выбранной гонке**. Целевая недублирующая навигация: **LIVE RACE** (онлайн-приборы), **LIVE ANALYTICS** (рекомендации во время езды), **REPLAY STUDIO** (единый управляемый просмотр записи/графиков/событий), **RACE ANALYTICS** (итоги, брифинг, русский диалог с инженером). Главное подтверждённое взаимодействие: **«Открыть связанные данные в Replay Studio»** из доказательного вывода инженера с точной привязкой к владельцу, записи и Flashback-clean игровому времени. Один Session/Telemetry/Analytics/AI Engine, отдельные представления и чёткое владение функциями; не дублировать плеер и анализ в разных разделах. **Обновление 22.12.2026:** голосовое радио уже в 0.9.3; обязательный текстовый Q&A по гонке остаётся целью v1.0, двусторонний голосовой ввод — отдельное будущее решение. Это утверждённый будущий дизайн, **не реализованные функции**. G3 остаётся открыт, действующие LIVE RACE и Обзор не удаляются, никакого изменения signed v0.8.4, main, Launcher или исходных архивов. Для реализации требуется отдельная согласованная поэтапная работа и тесты; текущий коммит содержит только документацию.

---

## G3-C11 Windows unit regression fix (14.12.2026)

Windows unit suite exposed a genuine path alias issue: `Path.resolve()` normalizes a short 8.3 Windows path `RUNNER~1` to `runneradmin`, while the signed `ProfileStore.data_root` preserves its original spelling. Passing the `resolved` absolute pathname into `register_recording` triggers `relative_to(self.data_root)` ValueError even when the file is in the correct verified owner directory. The opt-in G3 registrar now reconstructs an owner-local pathname from the **authoritative ProfileStore.recording_dir()** and chosen file basename, verifies that pathname resolves to the same already validated source and passes it unchanged into `register_recording`. This preserves existing v0.8.4 path/ledger behavior without editing signed ProfileStore or the user's source file. Also updated the pre-existing Tk browser test from 3 to 4 explicitly supported buttons (Overview, RAW, Clean, Import); prior failure was an outdated count, not a feature regression. Both issues were caught in exact-head Windows unit CI; previous `86e147a` is NOT PASS even though its frozen QA builder succeeded. New exact-head CI required.

---

## G3-C11 — explicit read-only owner registration for copied Bahrain SQLite (14.12.2026)

A user screenshot revealed a copied 875MiB Bahrain SQLite under `%LOCALAPPDATA%/AI Race Engineer G2 QA/AI Race Engineer/Data/profiles/<active_id>/recordings` but an empty Replay dropdown. This is **by design** of the original owner ledger (ProfileStore.sessions); filesystem presence alone is not proof of ownership and must not silently expose files. Added explicit **"Подключить существующий SQLite (G3 QA)"** to the Replay browser: user selects a SQLite *within the current QA profile's recordings folder*. Worker checks root and parent security (no symlinks), exact owner directory, explicit idle-writer predicate, SQLite `quick_check`/required tables and validated first+last F1 25/2026 packets, source file fingerprint, and still-active profile before calling the existing `ProfileStore.register_recording`. Only the isolated **QA registry** is modified by adding an ownership entry, not the source SQLite; no re-copy of ~875MiB and no signed v0.8.4 writes. The browser refreshes only on verified success; progress/error status is displayed, no synchronous SQLite scan in Tk callback. Added isolated synthetic happy path, idempotency, rejected writer/foreign path/profile, invalid database and symlink tests. This is a QA owner opt-in: it registers source whose completion event has not been independently proven, so Replay may still reject unsupported archives during clean indexing. The workflow CI + Windows user acceptance remain required. Do not copy data automatically or bypass source guard.

---

## G3-C10 — QA executable / GitHub Artifact naming aligned to current gate (14.12.2026)

Previous Windows QA build appeared to the user as **G2 QA** despite G3 work. This was an inherited label, not a feature-level mismatch. The current dev branch now builds the **`AI Race Engineer G3 QA.exe`** portable executable and uploads **`AI-Race-Engineer-v0.9-G3-QA-Windows-unsigned`**; workflow display title, unsigned EXE CLI description/error title, desktop QA banner and QA aut-recording badge also say **G3 QA**. The pre-existing `ci/g2_qa_app_090.py`, `ci/build_windows_g2_qa_090.py`, and workflow filename remain deliberately stable as internal infrastructure; same G2-completed-only recording tests and newer G3 Replay smoke still run. **Important compatibility:** existing QA data folder remains `%LOCALAPPDATA%\\AI Race Engineer G2 QA\\AI Race Engineer\\Data` so owners do not lose visibility of existing isolated QA profiles and sessions; this path is an internal legacy storage identifier, not the EXE product name. Production `%LOCALAPPDATA%\\AI Race Engineer\\Data`, Launcher, version 0.8.4 and `main` unchanged. The prior G2-branded artifacts remain historical and are not renamed retroactively; only a successfully built new artifact reflects G3. Automated Windows/Ubuntu and onedir package checks must pass before calling this accepted.

---

## G3-C9: real Windows Tk clean Replay navigation smoke (14.12.2026)

**New automated gate on the already-existing Windows G2 QA workflow**, not a new workflow: `tests/test_090_replay_tk_smoke.py` opens a **real Tk `ReplayPlayerPanel090(clean=True)`**, with a private temporary synthetic SQLite, verified owned-authorizer and a genuine discarded `FLBK` branch. Checks worker readiness, only retained COLL/SPTP event messages (OVTK from abandoned branch must not appear), 96-bin event-density model, event list selection → async game-time seek → verified replacement-branch gear, filtering and click-to-seek on the timeline, and explicit UI teardown. The workflow fails before packaging if this G3 test fails; no GitHub minutes spent by adding another parallel CI process. Test does **not** substitute for running an actual user-owned 875 MiB Bahrain archive inside the packaged Windows EXE or manual 100/125/150% DPI screenshot review. RAW archive/user Data/main/production v0.8.4 remain untouched. Existing Windows/Linux unit workflow also discovers the test (Tk is skipped when there is no display). G3 remains open.

---

## G3-C8 — bounded event-density timeline and truthful unified seek (14.12.2026)

Clean Replay now has a compact graphical event-density strip above the transport slider. The white playhead and a maximum 96 dynamic marker columns show game-time message density using approved ARE dark/accent palette. Warning classes COLL/PENA/SCAR/RTMT are yellow; other verified messages are cyan. The pure EventTimeline090 reduces at most 12,000 marker messages to at most 160 bins, and click-to-seek uses the verified game-time axis. Dynamic density is appropriately drawn at runtime; static Play/Pause controls remain original external PNG assets. All seek entry points (slider, list, strip) use one nonblocking request method which never falsely claims an accepted seek when the worker is busy. RAW diagnostic and LIVE RACE untouched. Synthetic 1,668-message density, bounded bin geometry, valid and invalid click-position tests added. These are counts of messages, NOT unique incidents. Premium DPI visual acceptance, exact Windows QA and user verification are outstanding; G3 remains open.

---

## G3-C7 — bounded event catalogue and click-to-seek in Clean Replay (14.12.2026)

Only in **Flashback-cleaned** Replay, the verified game-time event-message index now exposes a pure, bounded `CleanEventMarkers090.page(code,page,page_size)` (default 20, max 40 items). The existing ARE dark Replay panel displays up to 20 selectable event rows at once, offers filter by verified message code, previous/next pages and keyboard Return/double-click to navigate by **exact game time relative to the verified clean epoch origin**. It pauses the player before requesting async seek and never pretends navigation succeeded if its worker is busy. RAW diagnostic playback and existing Overview are unchanged. Authoritative source stays a tuple of at most 12,000 verified marker records, not 1,668 Tk objects; only one page of widgets renders. These are **reported event messages**, never deduced unique incidents or track intervals. Added synthetic tests for order, filter, empty matches, page bounds and invalid filter. Existing controls use approved ARE palette; final custom assets, dynamic highlighted timeline markers and Windows DPI owner acceptance remain open. No user SQLite/production app changes. Full CI exact head required before G3-C7 PASS.

---

## G3-C6: verified clean game-time race event messages (14.12.2026)

New `app/replay_events_090.py` projects **only retained RAW F1 Event packet-ID3 messages** through a compact, bounded game-time marker index. It reads event IDs by validated original SQLite row references via authorized `ReplayPacketCursor090.read_sequences` in 256-row chunks, using the existing G3 clean FLBK/restart chronology. The resulting `CleanEventMarkers090.recent` fetches at most three event messages within the 20 seconds preceding an explicit game-time playback/seek position. First UI integration displays code + clock near the telemetry cards; if no confirmed nearby messages exist, it says so. For the recognized codes COLL, OVTK, SPTP, PENA, RTMT, SCAR, CHQF, SEND, RCWN, descriptions are intentionally phrased **“сообщение ...”** rather than unique verified incidents, overtakes, stops or Safety Car interval boundaries. Raw header game-time zero inside a running session is omitted from clean markers (without changing original RAW); abandoned Flashback branches are excluded. Event payload fields, actor attribution, aggregate unique incident counts, VSC/SC durations, extra FLBK point markers and full premium event-timeline UX remain future validation work.

Four synthetic regression tests: cleared historical event branch, recorded zero-timed events omission, authorization revocation before marker read and repeated code semantics. Max 12,000 marker source messages per verified clean replay; reject overflow without silent truncation. No database or production 0.8.4 writes; G3 remains open, requires Windows QA and real Bahrain archive validation.

---

## G3-C5: repeated full-file SHA bottleneck for v0.8.4 Legacy files (14.12.2026)

Bahrain has 1,329,119 RAW packets (about 5,192 reader batches of 256), and its SQLite is 917,422,080 bytes. The old `ReplayAccessGuard.__call__` invoked `ProfileStore.owned_legacy` with full-file SHA-256 **for every authorized cursor batch**, potentially hashing ~4.76 TB in one read-only long-race index build. Now the 0.9 guard rechecks active profile, owner ledger row, active writer and file identity/size/mtime_ns/ctime_ns on every request but caches a successful **full SHA-256** while those fingerprint values and registered expected digest stay unchanged. Any ledger revocation or ordinary file mutation invalidates authorization immediately; the recorded file is never rewritten. Foreign synthetic ProfileStore mocks retain the original public `owned_legacy` fallback; no signed v0.8.4 ProfileStore file changed. Targeted regression added for repeated permission checks, immediate ledger revocation and mutated SHA mismatch. Note: this is an OS-metadata-based cache, not a cryptographic rehash on every query. G3 full Windows/Linux CI and actual owner acceptance remain required.

---

## G3-C5 full Bahrain epoch reset validated, rather than mislabeling a rewind (14.12.2026)

Full owner-provided 917,422,080-byte Bahrain SQLite contains a **genuine sustained game-clock restart** (RAW row 69,646, capture 248.813s, game time jumps from 161.138s to 0). The same session UID is reused. Two preceding event packets SCAR/PMDI also carry game-time 0; after those, telemetry continues with a persistent near-zero game clock for many seconds and then increases. This is NOT a verified FLBK and cannot be treated as a synthetic driver action.

`FlashbackCleaner090` now requires **128 consecutive, non-event, monotonic 0..3s game-clock packets** before accepting a new epoch. Until confirmed the earlier race is not discarded; a transient clock glitch fails closed. On confirmation, the previous game-time epoch is retired from the clean play timeline and counted as `discarded_previous_epoch` separately from FLBK-discarded refs. Limits at most 8 verified restarts per recording and reports unresolved restart if recording ends during verification. `CleanReplayTransport090` rejects unresolved epoch, exposes count of confirmed restarts alongside FLBK. Added focused synthetic positive/negative tests. No raw database writes, and the original event-bearing capture remains in RAW diagnostic mode.

A local read-only reference scan that split the empirically confirmed game-time epoch yielded **1,216,952 retained post-restart RAW refs, 15 FLBK, 44,900 packets removed by rollback/transition within all epochs**; maximum **3,177 retained packets/2 game seconds**, compact index ~24.37MiB, scan 11.2s, no unexpected backwards game-time jumps. These numbers are a separate preliminary local audit; the final-head Python module + CI must still be verified, and G3 remains open.

---

## G3-C5 full Bahrain RAW QA: long race and untimed events (14.12.2026)

Actual private 3-volume RAR5 (`import_c8074b1724eeb64e15bc83f1_0000.part1–3.rar`) was extracted successfully into a temporary local SQLite **917,422,080 bytes**; `PRAGMA quick_check=ok`, 1,329,119 original packets, 3,196 Replay snapshots, 15 observed `FLBK` events, 191,077 packet-ID16 Active Aero records, 1 `CHQF`, 1 `SEND` and 1 `RCWN`. Capture duration **3,457.633s (~57m38s)**, game clock reaches **2,941.701s (~49m02s)**; these measured values replace prior unverified “28 minutes” label. Source archive SHA-256 unchanged and no private recording uploaded to GitHub.

**Critical G3 defect #1:** the old `MAX_CLEAN_REFERENCES=500_000` rejected this valid full race (~1.2m retained refs) long before the finish. New compact typed-array-backed reference view (row ID `I`, capture/game time `d`, packet ID `B`) raises cap to 2,000,000 while using approximately 21 bytes per retained reference (plus Python array overallocation), and avoids duplicating game-time values into a million-object Python tuple in the clean playback transport. Preserve strict bounded decoding and per-owner checks. Larger sessions still fail explicitly rather than swapping/allocating without limit.

**Critical G3 defect #2:** a `SCAR` and `PMDI` event (original row IDs 69,644–69,645, capture t=248.703s) carry **sessionTime=0** despite the previous car telemetry being game t=161.138s, under the same session UID. Strict cleaner interpreted these clockless events as a fake rewind and rejected a valid race. Now such ID3 events are skipped from verified *game-time* references and counted `untimed_events`; untouched original RAW remains available to future event marker correlation. This deliberately does NOT invent an event game timestamp or mark SC/VSC timing as exact.

Synthetic tests added for clockless event suppression and compact indexed access, while all original G3 tests remain. **Full end-to-end clean player acceptance on the extracted Bahrain is still pending**; 2026 long race performance/memory and marker correlation must be checked on target Windows. G3 not closed and no stable release modified.

---

## G3 Windows GUI resource lifecycle regression prevention (14.12.2026)

A previous Windows unit run on `11c781a` exposed nondeterministic `PhotoImage.__del__` called off Tk's owner thread during a high-volume worker test (`RuntimeError: main thread is not in main loop`, `Tcl_AsyncDelete`). To keep the new G3 PNG assets safe, `ReplayPlayerPanel090.close` now explicitly tears down its native control images **on Tk's UI thread**, clears image references, and remains idempotent on destroyed UI widgets. The deterministic clean Replay tests also perform main-thread garbage collection before spinning up the background worker, so stale Tk objects from preceding visual tests are not finalized on the worker thread. This is a targeted lifecycle hardening, not proof that all legacy Tk leaks are fixed. Windows unit and packaged UX QA still mandatory; G3 remains open.

---

## G3 UI asset-first: original PNG Replay transport controls (14.12.2026)

The Replay dev panel now loads a **versioned external original PNG asset** `assets/replay/controls-atlas-48.png` (3x2 grid of 48px controls: Play, Pause, Previous, Next, Replay, Verified Time). Play/Pause is integrated as a real image-backed, keyboard-clickable Tk button with theme-aligned text and dark background, not a Canvas drawing. Cropping occurs once through native PhotoImage from packaged PNG; no runtime art generation or remote asset fetching. Existing owner/profile/RAW/clean navigation remains untouched. The other four icons are staged but not wired to controls. Added the asset to `ui.assets_090` lookup, which follows existing PyInstaller `--add-data assets` manifest. **Visual QA still required on actual Windows and DPI 100/125/150%; this is not visual PASS.** All source images are original; no font files bundled. G3 gate remains open; signed v0.8.4 unchanged.

---

## G3-C4 clean branch seam safety (14.12.2026)

Clean Replay does **not** treat the concatenation of original RAW branches after a Flashback as a genuine continuous telemetry stream. On a gap in retained original SQLite row-ID sequence, it resets the state accumulator and Aero transition tracker before ingesting the first replacement branch packet; consequently no false Corner↔Straight event or cross-branch stale metrics are fabricated. Added dedicated small-gap FLBK synthetic regression. Real private Interlagos 2026 read-only scan found 18 observed Aero edges in the cleaned stream, but real Windows pilot UX remains unaccepted. No schema writes or production changes.

---

## G3-C4 real PS5 Interlagos seek-density regression (14.12.2026)

Read-only scan of the real completed owner-provided F1 25 SQLite: 141,521 original RAW packets; two verified FLBK events; 139,596 retained clean packet refs; 1,923 references discarded from abandoned/transition history; **18 observed Active Aero Corner↔Straight changes in retained branch**. No unexpected game-clock rewinds; original file SHA-256 unchanged. Important real-world finding: maximum **2,454 retained packets within a 2-second game-time window** (early race), exceeding the old `CleanReplayTransport090._seek` strict 2,048-packet reconstruction ceiling. Fixed dev-only to read **the most recent 2,048 verified packets**, report `seek_partial=True` and leave any absent fields unknown instead of throwing a false archive failure. Added a 2,300-frame synthetic dense seek regression. This is a conservative bounded **QA** behavior, not a fully validated clean replay player or G3 PASS. Historical v0.8.4 files remain unchanged.

---

## G3-C4 game-time Flashback-clean Replay (QA preview; 14.12.2026)

A second opt-in `▶ Очищенный Replay (G3 QA)` action is offered in the existing active-profile-owned Replay browser, alongside `Открыть Replay` (legacy measured overview) and `Проиграть RAW` (diagnostic capture time). `CleanReplayTransport090` builds an owner/writer-guarded clean index asynchronously, selects ONLY retained original RAW packet IDs via bounded `ReplayPacketCursor090.read_sequences` (max 256 per SQL batch), and navigates by verified **game time**. Seek primes up to 2 game seconds of verified recent state (max 2048 packets), resets Active Aero event tracking to avoid bogus seek-induced mode switches, and never ingests discarded branches. Each worker tick decodes at most 1024 retained packets. No extra UDP sockets or SQLite writes. Clean and diagnostic modes are clearly labeled and independent. This is a technical G3 QA UI, not yet accepted custom-asset premium design. Final Windows/Linux CI, synthetic Flashback transport tests, real PS5 replay comparison and actual Windows/DPI visual acceptance remain required before G3 PASS. Signed v0.8.4 / main unchanged.

---

## G3-C3 — read-only game-time Flashback clean RAW reference index (14.12.2026)

**Dev-only Flashback groundwork, G3 not closed.** New `app/replay_flashback_090.py` implements a conservative event-sourced index of retained original RAW **row references**. On a verified `FLBK` ID3 event it reads the official game-time rewind target (payload offset 37), removes previously retained references with game time >= target, skips pre-rollback transition packets until time resumes near target, and keeps only the replacement branch. Consecutive Flashbacks are handled independently; unknown rewinds and invalid targets fail closed, unresolved endings are explicitly reported. Indexing uses the already validated `ReplayPacketCursor090` (SQLite mode=ro + owner/writer checks for each bounded 256-frame chunk), with caps on index size and event count. Historical signed `app/replay.py` and original SQLite are **never** modified. Synthetic test fixtures verify one/two Flashbacks, unresolved transitions, ambiguous rewinds, bounded limits and ownership.

**Important boundary:** this index is only a trustworthy candidate for **retained game-time chronology**. The current G3-B player still plays *original capture timeline*. Displaying a full Flashback-cleaned player, validated sector/lap correlation, analysis/export and real Windows QA is separately blocked; no downstream analytics may use the RAW player as an FLBK-clean race timeline. Audit against the real user-owned F1 25 archive in a local read-only environment before declaring clean-index parity. G3 issues: [#87](https://github.com/OldDubcev/AI-Race-Engineer/issues/87), [#86](https://github.com/OldDubcev/AI-Race-Engineer/issues/86).

---

## G3-C2 Active Aero in owned RAW Replay (14.12.2026)

The G3 player now displays the **actual** 2026 Corner/Straight aerodynamic mode and the independent available flag, sourced only from verified Car Telemetry 2 packet ID16, plus an observed transition when the player aero mode switches. The same validated `aero_telemetry_090` model can be reused by future LIVE analytics. Replay worker resets aero state on seek and FLBK and expires samples older than 3 capture seconds; the first post-seek sample is never an invented switch. A synthetic regression tests mode edges and seek clearing. **Caution:** original RAW capture-time order is not yet a Flashback-cleaned game timeline; live-display wiring and historical 2025 DRS remain future work. UI cards use the existing ARE dark palette; final custom graphics still await separate visual acceptance. No stable v0.8.4 files or user SQLite modified. G3 gate remains open until verified CI and manual Windows QA.

---

## G3/G4/v1.0: Active Aero 2026 / DRS 2025 (14.12.2026)

**User-approved telemetry requirement:** track *actual* enabling/disabling and mode transitions of Active Aero in the 2026 Season Pack, versus classic DRS for 2025-era sessions. [G3 #87](https://github.com/OldDubcev/AI-Race-Engineer/issues/87), [v1.0 LIVE engineer #86](https://github.com/OldDubcev/AI-Race-Engineer/issues/86), [Analytics #85](https://github.com/OldDubcev/AI-Race-Engineer/issues/85).

New isolated pure model `app/aero_telemetry_090.py` decodes player-car 2026 **Car Telemetry 2 packet ID 16** (269 bytes, 24 × 10-byte records): game-reported Corner/Straight mode, availability, activation distance, and **regulations2026Applicable** guard. No inference from mere presence of active aero zones or UDP format. `AeroTransitionTracker090` emits only measured Corner→Straight and Straight→Corner edges with capture offsets; resets on seek, UID/profile changes, dropped signal or untrusted long gaps. Source-generic model can be reused by LIVE engine and read-only G3 Replay without extra UDP or SQLite writes. It does **not** yet activate any LIVE/UI integration, persist derived events, decode 2025-format DRS or implement engineer recommendations; those require explicit design, real F1 25 QA and tests. Full RAW packet 16 is already archived by G2. 2025 DRS remains separate; never label a 2026-mode state as DRS.

Verified against published F1 25 2026 Season Pack official C++ struct (reproduced in external maintained spec mirrors), not guessed packet offsets: `CarTelemetry2Data` fields 0: mode, 1: available, 2–3: distance, 4–5: overtake flags, 6–7: overtake distance, 8: 2026 regulations applicable, 9: wrong way; header 29 bytes. EA September patch: Straight Mode and DRS activity depends on >90% throttle, so telemetry transitions must never be treated as player button presses without a separately verified button input source.

This is a dev-only G3 subfeature; don't mark G3 closed or publish v0.9.0. No signed v0.8.4 files changed. New synthetic tests and final CI required.

---

## G3-C1: authentic measured car metrics in RAW Replay (14.12.2026)

The Replay QA transport now reuses the validated F1 25 `LiveAccumulator090` and `project_live` within the single Replay worker, on a **virtual clock measured from original packet capture offsets**. Incoming original RAW packets drive speed, RPM, gear, lap, fuel, ERS, throttle and brake cards; only valid, fresh, explicitly decoded fields are shown. Seek revokes prior context and immediately clears car cards; session UID changes also reset the accumulator. UI uses accepted ARE palette and compact four-column panel arrangement, not a second application. Control artwork is still a technical prototype and requires approved original assets before G3 visual PASS. Raw timeline is NOT Flashback-cleaned yet, so racing analysis/trainer must never interpret it as clean race chronology. No changes to stable v0.8.4 files. G3-C Flashback and game-time verification remain blocking. Synthetic regression added to transport tests; final CI and actual Windows UX confirmation required.

---

## G3-B RAW lookahead / concurrency regression tests (14.12.2026)

`ReplayTransport090` retains **all future frames in a bounded batch buffer** when playback time bisects a SQLite packet batch. This avoids dropping packets or duplicate reads from re-seeking by timestamps with multiple packets at the same instant, and preserves deterministic streaming for future live analytics. Seek does not update virtual time when its worker is already busy. Added isolated synthetic tests for duplicate timestamps, incremental playback, seek and active-profile access revocation. G3-B still represents capture-offset RAW packet-ID transport, **not clean Flashback timeline or game-accurate lap UI**. No real user recordings are embedded in tests; no new DB schema and no stable 0.8.4 file modifications.

---

## G3-B first QA Replay transport screen (14.12.2026)

Dev-only G3-B includes a new integrated `▶ Проиграть RAW (G3 QA)` action under owned Replay library selection. It opens a Tk transport panel with play/pause, capture-timeline seek, selectable 0.5×/1×/2×/4× rate, position/duration, packet count and honest last observed packet ID. Single-thread executor owns all SQLite read-only cursor calls; Tk thread only polls futures. Existing `Открыть Replay` (clean measured overview) stays unchanged. Profile-scoped ReplayAccessGuard is applied on every underlying cursor operation; switching owner invalidates the screen. No second UDP socket, no raw DB write or migrations. **NOT game-lap replay or Flashback-cleaned** yet: packet ID preview only, time is recording/capture time and may differ from game clock. Full visual pilot telemetry, Flashback cleaning and markers belong to G3-C. Actual Windows/UI acceptance still pending; CI pass is required before distribution. See [G3 #87](https://github.com/OldDubcev/AI-Race-Engineer/issues/87).

---

## G3-A started: bounded read-only RAW Replay cursor (14.12.2026)

**G2 accepted; G3 IN PROGRESS, not G3 PASS.** [Tracking Issue #87](https://github.com/OldDubcev/AI-Race-Engineer/issues/87). The first G3 implementation slice adds `app/replay_stream_090.py`: a caller-authorized, SQLite `mode=ro` reader of the *original* Archive `packets(t,b)` bytes with lazy batches (<=512), strict F1 25 format validation and decompression bounds, seek by **capture offset** (not game/lap distance), and an independent deterministic pause/play/0.5×–4× virtual clock. Reader checks caller's authoritative active-profile/idle-writer predicate at open, seek and each read. No new UDP bind, no SQLite schema changes, no premature G3 UI or claim of Flashback-cleaned playback. Paired synthetic tests test seek, exact RAW, bounded memory, consent/ownership revocation, missing/corrupt archives, unchanged file contents, and clock. The previously accepted full-v0.8.4 `replay.py` / `race.py` / `version.json` remain untouched. The only approved user file test is read-only and local; **never commit real pilot archives or names.**

**Next:** G3-B Replay player transport UI based on this cursor, G3-C Flashback-cleaned game-time timeline, G3-D real Windows acceptance. v1.0 IN LIVE coaching (#86) takes priority in the architecture: offline packets can later be replayed as deterministic streaming inputs without requiring PS5 for every regression. GitHub CI must pass before any claims of working Windows EXE.

---

## v1.0 LIVE engineer: offline preferred, connected AI allowed (14.12.2026)

**User's explicit product decision:** The core v1.0 value is useful engineer analysis and coaching *during* a live F1 25/PS5 race, not only post-race Replay. Offline capability is **preferred, never a hard technical blocker**. If cloud AI materially improves intelligence, timeliness or usefulness, an internet-connected LIVE engineer is acceptable. No paid API was approved by this statement: require opt-in with price visibility, explicit maximum spend and privacy/data-sharing consent before any external requests. See [v1.0 product gate #86](https://github.com/OldDubcev/AI-Race-Engineer/issues/86).

**Research direction, not implemented:** one validated UDP ingress; bounded local measurement/event engine; non-blocking swappable reasoning adapter (deterministic local / optional local LLM / opt-in cloud LLM); high-priority safety/factual alerts remain as responsive as possible when network fails. Minimize remote payload to verified aggregates, enforce API deadlines/rate limits/cost limits, queue backpressure and no raw data uploads by default; measure user-perceived advice quality and latency using real captures played through a deterministic synthetic-time harness before choosing. G3 Replay and G4 analytics must reuse stream-ready models rather than creating a Replay-only pipeline. Internet dependency is allowed if disclosed and justified; false/canned advice is not.

This clarifies only the v1.0 target; **G2 accepted 18/18**, v0.9 scope, signed production 0.8.4 and Launcher remain unchanged.

---

## ✅ G2 hardware gate ACCEPTED — real PS5 / Windows 11 (14.12.2026)

**Owner acceptance on tested commit `42f9ce37bb6c7aea111382c8770a3b0665fbfc0f`: 18 PASS / 0 FAIL / 0 not tested.** Official completed technical gate: [Issue #84](https://github.com/OldDubcev/AI-Race-Engineer/issues/84#issuecomment-7680403476). The user tested actual F1 25 telemetry from PS5 on Windows 11. Passed: startup/idle, LIVE RACE and Overview, styling/navigation/bug report, UDP and peloton, lost/recovered signal, capture timer and success toast, auto-save, Replay listing, owner-scoped SQLite human-readable name, two persistently saved races after restart, isolation of stable 0.8.4, occupied UDP-port handling, profile-change protection, and incomplete-session rejection.

**Exact SHA CI green:** [G2 Windows frozen EXE #49161830622](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49161830622); [Windows/Linux unit #49161830616](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49161830616); [Windows Preview #49161830530](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49161830530). These checks covered the source at the tested SHA. The documentation-only follow-up commit is not a new feature build and does not erase the user's actual G2 test evidence.

**G2 accepted does NOT approve shipping v0.9.0.** G3 full Replay, G4 verified Analytics and v0.8.4 parity, and G5 signed release + Launcher/rollback remain release blockers. PR #81 remains draft and `main`, production 0.8.4 and Launcher remain untouched.

**Future Analytics user request:** include authentic throttle, brake, and **signed steering input** for overlays and evidence-grounded engineer coaching; throttle/brake already in FEAT-014 #45, steering now explicitly tracked in [Analytics #85](https://github.com/OldDubcev/AI-Race-Engineer/issues/85#issuecomment-7680406133). Do not report signed steering input as steering-wheel angle in degrees without calibration or additional validated source. No such analysis is implemented as part of G2.

---

## G2: human-readable completed recording filenames (13.12.2026)

**Naming proposal implemented in dev QA:** on successful completion only, staged uniquely named SQLite is closed and moved into the active profile's `recordings` folder as `<Session>_<Circuit>_<GameDriverSurname>_<DD.MM.YYYY>.sqlite`, e.g. `Race_Imola_Verstappen_13.12.2026.sqlite`, `Qualifying2_Imola_Leclerc_13.12.2026.sqlite`. Session and circuit are sourced from spec-validated F1 25/2026 Session packet, while game-controlled driver surname comes from verified Participants index in the LIVE snapshot. The human `ProfileStore.Identity.pilot_name` is *not* the F1 driver's name. If unknown, use `UnknownTrack` or `UnknownDriver`, never invent metadata. Filename characters sanitized for Windows. Same date/name collisions receive `_2`, `_3` etc, never overwrite a prior SQLite; registration still binds the path to the authoritative ProfileStore identity. Date is local capture-start calendar date, not UDP session clock or upload time. Legacy v0.8.4 archive and main/launcher remain unchanged. Unit tests verify naming and owner registration. Full CI/hardware acceptance pending.

---

## G2 QA CI WM_CLOSE correct window target (13.12.2026)

Recording success notifications create a non-modal Tk Toplevel; prior Windows smoke used the first visible top-level window and could accidentally close the notification, then time out waiting for the actual app (G2 QA run #49161049571). `.github/workflows/are-090-g2-qa.yml` now matches the running app window title `ARE v0.9.0-dev` before sending WM_CLOSE. This fixes the test harness target, **not an assertion that the G2 app itself previously froze**. Existing smoke still must verify clean shutdown and replay integrity. Only one job suite per final commit; no main release change.

---

## G2 completion policy for practice, qualifying, sprint qualifying (13.12.2026)

**Official protocol:** F1 25/2026 Session packet ID 1 provides `m_sessionType`, `m_sessionTimeLeft` and `m_sessionDuration`; Event ID 3 `SEND` means session ended, `CHQF` means checkered flag; packet ID 8 FinalClassification is defined for race, and `RCWN` means Race Winner. No official guarantee that SEND appears on every platform/run; do not infer completion from UDP silence or a new UID.

**Dev-only policy (conservative, awaiting hardware practice/qual acceptance):** Session type 1–14 (practice P1–P3, short practice, Q1–Q3, short/one-shot quali, sprint shootout variants) publishes its own SQLite/Replay entry only with same UID, validated Session type, >=1 Replay snapshot, Event SEND and EITHER a previously positive official session countdown reaching zero (`Session` bytes 38–41, duration >0), OR received CHQF. SEND alone is rejected (could mean premature exit); zero timer without observed prior positive is rejected; timer expiry alone is rejected. Q1/Q2/Q3 are independent sessions under separate validated UIDs; incomplete previous UID is discarded. One-shot quali with a non-running timer may be conservatively skipped pending verified packets rather than falsely saved. Race types 15–17 retain the existing `RCWN+FinalClassification` or `CHQF+SEND+FinalClassification` policy. Time Trial type 18 remains unsupported. A zero countdown is not asserted to prove completion without SEND.

**Tests:** `tests/test_090_completed_only.py` adds all 12 practice/qualifying/sprint-qual IDs with synthetic elapsed timer + SEND, rejects early SEND, zero-from-start, missing SEND, verifies checkered+SEND. No production v0.8.4/main/launcher modifications. This rule is a conservative application completion policy, not an EA promise of a specific emission sequence on PS5.

---

## G2: live recording timer + status + genuine PS5 race finalization (13.12.2026)

**User-approved UX:** In G2 QA, top bar now displays a recording indicator with HH:MM:SS elapsed on the active SQLite staging writer, `ОЖИДАНИЕ` before first packet, `ЗАПИСЬ СОХРАНЕНА` only after ProfileStore registration, and `ЗАПИСЬ НЕ СОХРАНЕНА` on discarded staging. A five-second nonmodal Tk notice appears on saved/discarded transitions. It never calls Tk from UDP thread; host polls UI on main Tk thread. There is no manual start/stop button. The timer is capture wall time, not track/game time.

**Hardware-derived completion:** The real PS5 uploaded race backup had 171,491 RAW packets and 480 snapshots including `RCWN`, no `CHQF` or `SEND` in the backup; shutdown diagnostics reported FinalClassification received later. `RCWN` means Race Winner, not practice/qualifying completion (EA F1 25 UDP specification); gate it strictly to Session type 15–17. The previous strict CHQF+SEND+classification rule remains supported. Additionally, for known race session and at least one Replay snapshot, **RCWN + validated packet ID 8 FinalClassification for the same nonzero UID** now permit completion, regardless of CHQF/SEND. Neither marker alone saves; practice/qualifying do not use RCWN. The new hardware-inspired synthetic regression tests simulate this path and verify refusal on insufficient terminal evidence. Actual PS5 acceptance is still PENDING; do not claim G2 PASS from tests alone.

**QA only;** no changes to signed v0.8.4/main/launcher. Critical acceptance: real hardware final saved Replay, identity-safe SQLite, no incomplete race false saves. Last stable artifact before this fix is NOT sufficient.

---

## G2 hardware follow-up: active pending diagnostics (13.12.2026)

**Second real PS5 race still fails to publish:** user observed 112 MB SQLite in `recordings/.pending` after completing a normal race, while `qa_recording_diagnostics.jsonl` was missing. This is a distinct confirmed QA diagnostic gap: the prior log was written only on completion/discard (including shutdown), not while an unfinished stage remained open. **Do not call this fixed or hardware PASS.**

**New dev-only diagnostic behavior:** `RecordingSink090._live_diagnostic` appends a small `result=pending` entry in the active pilot's `recordings/qa_recording_diagnostics.jsonl` on first validated packet, changes to terminal evidence flags (session type, CHQF, SEND, FinalClassification), and at most every 15 s during steady telemetry. Log contains neither user identity, game names, RAW bytes nor UID. Existing completed-only publication rules remain unchanged. The log does not require the QA application to close, and incomplete sessions remain unavailable in Replay. **The previous QA EXE cannot produce live diagnostics; rebuild and verify before another PS5 acceptance.**

**Data preservation:** until physical evidence is diagnosed, keep existing QA EXE running and copy both `.pending/*.sqlite` and corresponding `.sqlite-journal` (when present) to a separate disposable folder before closing. A normal shutdown of this *older* QA EXE deletes uncompleted staged SQLite; do not rename, move or edit active files. Forensics from copied SQLite can establish actual terminal event receipts without weakening completion integrity. Source test `tests/test_090_completed_only.py::test_pending_diagnostics_exist_during_active_capture`. No `main`, release or signed launcher changes.

---

## G2 PS5 hardware P0: completed race recording fix under QA (13.12.2026)

**Hardware evidence:** user PASS: LIVE RACE, Overview, navigation, profiles, feedback, real PS5 UDP/Peloton, loss/reconnect (12 checks); FAIL: completed normal race was not saved to Replay/SQLite and persisted across restart (4 checks); 3 remaining tests pending. **G2 BLOCKED, v0.9.0 NOT RELEASED.**

**Dev QA fix (NOT yet hardware validated):** completed-only staged SQLite no longer gets deleted as soon as SEND arrives without other completion evidence. The recorder now accepts validated CHQF/SEND/FinalClassification in any order for the same UID and only publishes a race when all required markers, valid session type and Replay snapshot are present. Incomplete recordings are still discarded on shutdown/new UID. A privacy-safe `qa_recording_diagnostics.jsonl` in the active pilot's `recordings` folder logs only terminal evidence flags, session type, snapshot count and result/reason (no raw UDP or identifiers). The `Папка QA-записей` button now opens the active pilot's `recordings` directory, not Data. A real PS5 event-sequence QA is still needed; this patch **does not claim the root cause is confirmed**. Tests: `tests/test_090_completed_only.py` and `tests/test_090_g2_qa_bundle.py`. No signed v0.8.4/main/launcher modifications.

---

## G2 QA — P0 ИСПРАВЛЕН: восстановлены LIVE RACE с болидом и отдельный Обзор (13.12.2026)

**ИСПОЛЬЗУЙ ТОЛЬКО ИСПРАВЛЕННУЮ СБОРКУ:** [скачать portable Windows EXE из Actions #49147516562](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49147516562/artifacts/16690352385). Предыдущие G2 QA ZIP (#49144707767, #49143821617 и старее) устарели и содержали критическую регрессию навигации. Сохранены утверждённые тёмные ttk-кнопки и автоматическая запись завершённой сессии.

**Как должен выглядеть интерфейс:** первый пункт **LIVE RACE** — настоящая схема болида/показатели скорости, передач, оборотов, топливо и четыре колеса; второй пункт **Обзор** — отдельные пять карточек аналитики из Replay (без A/B сравнения); затем Темп, Разбор гонки, Шины, Replay, Профиль, Пелотон. LIVE и Overview имеют **разные ключи** `live_race` и `overview`; обработчик Replay/фоновый worker может сбросить/обновить только `overview`, не подменяя онлайн-панель. Не должно быть отдельного Race Control внизу меню или вкладки «Сравнение кругов»; карточки «Сравнение кругов» и «Телеметрия (сравнение)» также не отображаются.

**Причина и предотвращение:** предыдущая ошибочная реализация использовала `overview` для двух экранов. Исправлен исходный registry, production G2 host и отдельный read-only Preview; `tests/test_090_live_race_navigation_regression.py` теперь проверяет на **реальном Windows Tk**, что первый экран — `RaceControl090` с загруженным PNG болида и десятью HUD-показателями; второй — `RaceDashboard090`; и `ReplayOverviewController.invalidate()` не может удалить LIVE RACE. Проверка обязательна для Windows G2 QA EXE в CI; нельзя публиковать не прошедшую её сборку. Подписанные файлы v0.8.4 / main / прежние пользовательские Data не трогали.

**Проверка исходного кода:** [Windows + Linux #49147516551](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49147516551) **SUCCESS — 513 tests OK на Windows, 513 на Linux (57 skipped)**. [Windows Preview #49147516542](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49147516542) SUCCESS; [реальный упакованный Windows G2 QA EXE #49147516562](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49147516562) **SUCCESS**: Windows Tk + одна UDP-сессия + автоматическое завершение + исходный SQLite/Replay + безопасное завершение. **Физическая PS5 остаётся не проверенной**. [Аппаратные тест-кейсы](docs/ARE_090_G2_QA_TEST_PLAN.md).

---

## G2 QA — P0 UI navigation regression: LIVE RACE and Обзор are separate (13.12.2026)

**BLOCKER найден пользователем по скриншотам:** предыдущая сборка [#49144707767](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49144707767) **НЕ ПОДХОДИТ** для аппаратной приёмки. При запросе «Race Control → LIVE RACE наверх, Обзор оставить следующим» исходная правка ошибочно зарегистрировала новый виджет болида в ключе `overview`; этот же ключ использовался оригинальным Replay analytics overview/worker, из-за чего при инициализации/сбросе Replay показывался `RaceDashboard090` вместо `RaceControl090`. Наличие белой панели и болида по старому скриншоту не было протестировано — существенная регрессия, CI не обнаруживал реальную последовательность навигации.

**Исправление:** отдельный ключ `live_race` / заголовок **LIVE RACE** — первый пункт и настоящий `LiveScreens090/RaceControl090` с болидом и проверенными показателями UDP. Ключ `overview` / **Обзор** остался отдельным вторым пунктом, содержит аналитическую сводку из Replay и используется `ReplayOverviewController`; `invalidate()/open()` больше не может снять LIVE-схему или заменить её аналитикой. Динамические разделы, в том числе Пелотон, сохраняют независимость. Отдельная навигация «Сравнение кругов» и *обе* прежние карточки «Сравнение кругов» и «Телеметрия (сравнение)» удалены из обзора (остались 5 карт); чистую библиотеку сравнения оставили без подключения в UI для будущего Analytics [#85](https://github.com/OldDubcev/AI-Race-Engineer/issues/85). Оформление кнопок/профилей (уже принято пользователем) не менялось.

**P0 предотвращение повторения:** `tests/test_090_live_race_navigation_regression.py` теперь запускается на настоящем Tk в Windows: проверяет расположение первых 2 пунктов, существование `RaceControl090.car_view`, 10 HUD-виджетов, настоящий отдельный `RaceDashboard090` в «Обзоре», и неразрушение LIVE после `ReplayOverviewController.invalidate()`. Тест включён не только в полный `unittest discover`, но и в обязательную Windows QA EXE workflow `.github/workflows/are-090-g2-qa.yml`. **Новый артефакт передавать только после зелёных Windows+Linux tests и успешной сборки с GUI/UDP/SQLite smoke.** Старый EXE не заменяет эти критерии; пользовательские Data/ и стабильная v0.8.4 не изменяются.

---

## G2 QA — ИТОГОВАЯ СБОРКА ПО ЗАМЕЧАНИЯМ (13.12.2026)

**СКАЧАТЬ АКТУАЛЬНУЮ (старые QA-архивы не использовать):** [AI Race Engineer 0.9 G2 QA Windows ZIP](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49144707767/artifacts/16688998135) — unsigned portable EXE, `GitHub Actions #49144707767` **SUCCESS**, доступен до 27.12.2026. **Автоматический и GUI регресс:** [Windows/Linux #49144707701](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49144707701) **511 тестов на Windows OK, 511 на Linux OK (55 skipped)**, [Windows Preview #49144707719](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49144707719) SUCCESS.

**Проверенные исправления:** original v0.8.4 profile chooser и engineer edit используют тёмные ttk-кнопки Primary/Ghost и `TCombobox`, в новом `ui/qa_theme_090.py` без изменения подписанного `ui/theme.py`; в меню **LIVE — первый пункт**, и **именно в нём отображается настоящий `LiveScreens090` RaceDashboard** (не добавляется дублирующий Race Control внизу); отдельные сравнение кругов и A/B карточка убраны, более точная аналитика зарезервирована в [issue #85](https://github.com/OldDubcev/AI-Race-Engineer/issues/85). В G2 QA нет ручных кнопок записи: original `replay.Archive` пишет невидимый `.pending` и публикует готовую запись пилота **только** после корректных событий окончания игровой практики/квалификации/гонки (CHQF, SEND, + FinalClassification для гонки). Неполная сессия не добавляется в Replay. Во время записи защищена смена профиля. Обновлённый Windows EXE прошёл реальное окно + synthetic UDP + сохранение после синтетических событий + SQLite integrity + нормальное закрытие. **Это не реальная PS5**, hardware gate G2 #84 остаётся открытым. [Пошаговые тест-кейсы и настройки PS5](docs/ARE_090_G2_QA_TEST_PLAN.md).

---

## G2 QA — исправления по пользовательским скриншотам (13.12.2026)

**Новая тестовая сборка [AI Race Engineer G2 QA Windows (GitHub Actions #49143821617)](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49143821617/artifacts/16688781292)** успешно собрана и проверена после замечаний по скриншотам. **Старая QA-сборка #49139731268 устарела; не использовать её для аппаратной приёмки.** ZIP unsigned, для запуска полностью распаковать и открыть `AI Race Engineer G2 QA.exe`; Python не нужен. Пользовательская v0.8.4 и её `%LOCALAPPDATA%/AI Race Engineer/Data` не затронуты.

**UX:**
- Стандартные Windows-кнопки в окне выбора пилота и формы инженера появились, потому что старый `ui.onboarding` использует ttk Primary/Ghost, а новая точка входа раньше не вызывала `configure_theme(root)`. G2 вызывает его до показа модальных окон через новый `ui.qa_theme_090.configure_qa_theme`: тёмные ttk-кнопки и Combobox. **Оригинальный `ui/theme.py` v0.8.4 восстановлен byte-for-byte:** его изменение сломало манифест подписанной стабильной версии (`test_version_labels`, updater CI), поэтому v0.9 QA стили изолированы в отдельном модуле. Манифест/хеши стабильной v0.8.4 и механизм подписанного обновления **не менялись**.
- `Race Control` в интерфейсе переименован в **LIVE** и теперь является **первым пунктом** навигации. Внутренний стабильный route-ID `overview` сохранён для совместимости с модулями. Убраны самостоятельный раздел `Сравнение кругов` и упрощённая карточка A/B из пользовательского UI. Модель сравнения не предлагается как готовая функция; полноценное сравнение будет спроектировано в аналитике на отдельном этапе.
- Заголовок тестовой оболочки теперь **G2 QA · НЕ РЕЛИЗ**, не «G1 ИНТЕГРАЦИЯ». Кнопка открытия папки QA получила стиль Ghost; **кнопки «Завершить запись» и «Возобновить LIVE» удалены**.

**Запись по окончании игровой сессии, без вмешательства пользователя:**
- Приём UDP и захват RAW + Replay snapshots стартуют автоматически. В G2 QA захват выполняется в оригинальном SQLite `replay.Archive`, но **во внутреннем подкаталоге `.pending`** выбранного QA-пилота. Этот файл не виден в опубликованной библиотеке Replay до подтверждённого завершения игры; не регистрируется преждевременно.
- Для финальной публикации требуется: известный тип игровой сессии **Practice/Qualifying/Race (1–17)**, проверенные Replay snapshots, **CHQF** и **SEND**, а для гонки дополнительно пакет **FinalClassification (ID 8)**. После проверки SQLite закрывается на UDP writer thread, атомарно перемещается в исходную папку профиля, а затем регистрируется в настоящем `ProfileStore`. Простая потеря Wi-Fi, закрытие окна, выход из незавершённой сессии или новый игровой UID **не считаются успешным завершением**; запись удаляется из временного каталога и не появляется в Replay. Time Trial не публикуется по этому критерию, пока отдельная семантика не спроектирована. Контекст приложения через явный `set_recording_probe` блокирует смену пилота при активной временной записи.
- Эта политика **строже реального кода v0.8.4**, который начинал `Archive.add` и `ProfileStore.register_recording` сразу при валидных пакетах, без ожидания завершения; требование пользователя к сохранению *только после успешной сессии* реализовано отдельно в G2 QA, не меняя оригинальную v0.8.4.

**Реальные проверки:** [Windows G2 QA frozen EXE build+smoke #49143821617](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49143821617) — **SUCCESS**, синтетический UDP → staged SQLite → синтетические игровые события завершения → опубликованная реальная запись, WM_CLOSE, `PRAGMA integrity_check`. [Аппаратные тест-кейсы и актуальная ссылка](docs/ARE_090_G2_QA_TEST_PLAN.md). **Физическая PS5 пока НЕ использовалась и завершение на реальных пакетах ещё не подтверждено** — это оставшийся gate G2 #84. Нельзя считать симуляцию доказательством реального игрового события и закрывать G2 без hardware QA.

---

## G2 QA — готова отдельная portable Windows-сборка для реальной PS5 (13.12.2026)

**ТЕСТОВЫЙ АРТЕФАКТ, НЕ РЕЛИЗ И НЕ ОБНОВЛЕНИЕ.** GitHub Actions [G2 QA Windows bundle #49139731268](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49139731268) собрал `AI Race Engineer G2 QA.exe` с оригинальным `ProfileStore`/`Archive`, новым Race Control и отдельными кнопками **«Завершить запись»**, **«Возобновить LIVE»**, **«Папка QA-записей»**. [Скачать ZIP артефакт 16686488029](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49139731268/artifacts/16686488029) (нужно войти в GitHub; хранение до 27.12.2026). ZIP нужно распаковать полностью: запуск EXE не требует Python, не меняет Launcher, не использует оригинальную `Data/`. Тестовые пилоты/архивы сохраняются в `%LOCALAPPDATA%\\AI Race Engineer G2 QA\\AI Race Engineer\\Data`. Первый запуск через стандартный профильный мастер v0.8.4. По умолчанию слушает `0.0.0.0:20777` для PS5 в той же LAN. Для синтетического теста `--loopback`; скрытый `--ci-smoke` допускается только при GitHub Actions.

**Проверка настоящего frozen EXE:** CI открыл не Preview, а **упакованный G2 QA EXE** в Windows, создал профиль и реестр в изолированном `LOCALAPPDATA`, отправил локальный синтетический F1 2026 UDP, завершил программу настоящим `WM_CLOSE` и прочитал сохранённую оригинальную SQLite: **144 RAW-пакета, 4 Replay snapshots, `PRAGMA integrity_check = ok`**, а прежняя Data не появилась. [Полный regression #49139731256](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49139731256) зелёный на Windows и Linux. Физическая PS5 **НЕ тестировалась**, для этого нужен локальный запуск.

**14 пошаговых тест-кейсов, инструкции настройки PS5, ожидаемые результаты и шаблон отчёта:** [docs/ARE_090_G2_QA_TEST_PLAN.md](docs/ARE_090_G2_QA_TEST_PLAN.md). Требуется hardware sign-off от пользователя, прежде чем закрыть G2; не трактовать успешный CI как аппаратную приёмку и не публиковать 0.9.0. Артефакт **unsigned**: не отключать Windows Security и загружать только из указанного GitHub Actions репозитория.

---

## G2 resilience gate — итог автоматической проверки (13.12.2026)

**G2 automatic/integration gate: PASS, hardware gate: PENDING.** На одной тестовой ветке (без изменения `main`/v0.8.4) проверены: LIVE → исходный `ProfileStore` → `Archive.add/Archive.snapshot` → оригинальный `replay.load(clean=False)`, все официальные RAW-типы 2026, сохранение события FLBK, один UDP-приёмник, восстановление после потери сигнала с очисткой устаревших показаний HUD, повторный запуск после занятого UDP-порта, принудительное изменение владельца посреди сессии, отказ регистрации SQLite и несколько последовательных циклов старта/остановки. Все данные тестов размещаются только во временных каталогах.

**Устранён критический дефект shutdown:** `G1IntegratedHost090.close()` больше не вызывает `ProductionContext090.close()` после ошибки ожидания UDP worker (раньше он ловил ошибку и продолжал закрывать SQLite с GUI-потока). Теперь teardown прекращается до Archive и допускает безопасную повторную попытку; Windows Tk regression это проверяет.

**Windows CI обнаружил две гонки нового теста**, которые воспроизводились только из-за порядка исполнения потоков: `sink.failure` был виден до `receiver._stop.set()` и до `LiveAccumulator090.invalidate()`. Тесты теперь ждут фактический конечный статус; промежуточные значения не трактуются как завершённый переход. Последняя проверка исходников: [Windows/Linux full unit #49138509034](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49138509034) — **SUCCESS: Windows 501 tests OK, Linux 501 tests OK (skipped=54)**; [Windows Preview #49138509159](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49138509159) — SUCCESS. Пропущенные Linux-тесты GUI проверены Windows-раннером, а не заменяют его.

**НЕ объявляем G2 hardware PASS:** честная проверка физического подключения Windows 11 ↔ PS5 ↔ F1 25/2026, длительного реального UDP-потока и дальнейшего воспроизведения подлинного архива отсутствует, поэтому G2 остаётся **PARTIAL / awaiting PS5 acceptance** в [issue #84](https://github.com/OldDubcev/AI-Race-Engineer/issues/84). QA-only запуск `app/entrypoint_090.py --g1-acceptance --data-root <QA>/AI Race Engineer/Data --g2-live --bind 0.0.0.0` уже реализован, но не публикуется как готовый пользовательский EXE. G3/G4/G5 и релиз по #82 по-прежнему заблокированы.

---

## G2 resilience acceptance tests — loopback, fault recovery and writer ownership (13.12.2026)

После интеграции G2 добавлен `tests/test_090_g2_resilience.py` с **реальными локальными UDP-сокетами** и оригинальными `ProfileStore` / `Archive` (в отдельных `TemporaryDirectory`): восстановление LIVE после паузы связи, отсутствие устаревших показаний HUD в статусе «СИГНАЛ ПОТЕРЯН», один владелец архива при возобновлении потока, безопасный отказ при занятом порте и повторный запуск после освобождения, остановка при внешнем изменении активного пилота и ошибке записи SQLite, серия последовательных start/stop без второго приёмника.

**Найдена и устранена критическая ошибка shutdown:** прежний `G1IntegratedHost090.close()` ловил исключение от `live.close()` (если UDP worker не завершился за timeout), но продолжал выполнять `ProductionContext090.close()` **на Tk-потоке**. Это могло попытаться закрыть SQLite-соединение ещё работающего UDP-потока. Теперь host прекращает teardown **до** Archive при ошибке join, оставляя ownership и файловое соединение нетронутыми и допускает повторную попытку завершения. Реальный Windows Tk regression `test_unjoined_udp_worker_never_triggers_cross_thread_archive_close` проверяет открытое SQLite после ошибки join и успешный повторный close.

**Критерии G2:** результаты последнего полного CI Windows/Linux и тесты восстановления должны быть зелёными; hardware-проверка PS5/Windows LAN и длительная реальная сессия требуют физической консоли и остаются отдельным, явно не подтверждённым критерием. Изолированная `ci/preview_live_090.py` не считается полноценным production EXE, пользовательские `Data/` не изменяются, `main`/v0.8.4 не трогаем. Текущий журнал: [G2 #84](https://github.com/OldDubcev/AI-Race-Engineer/issues/84).

---

## G2 — validated CI checkpoint (13.12.2026)

**G2 component integration validated; hardware gate pending.** Latest source code contains one `G1IntegratedHost090` + `ProductionLive090` with a single UDP worker, original profile-scoped SQLite `Archive.add/Archive.snapshot`, exact RAW schema validation for **17 official F1 25/2026 packet types**, protected Flashback/SCAR events and separate strictly decoded Live HUD. Profile owner is checked per packet, shutdown joins the UDP writer before SQLite close, GUI shows real LIVE/wait/loss/error source states. Synthetic loopback QA is explicitly **not** real PS5 proof.

**Final current tests:** [unit Windows/Linux #49137122995](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49137122995) **SUCCESS — 495 tests OK on Windows, 495 tests OK on Linux (53 skipped)**; [Windows isolated Preview #49137123000](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49137123000) **SUCCESS**. Two preceding failed red CI runs and fixes are documented below: asynchronous test shutdown (7 rather than 12 packets), incorrectly escaped FLBK header bytes. **G2 status: PARTIAL**, actual PS5/Windows LAN QA and longer session/recovery acceptance remain open [#84](https://github.com/OldDubcev/AI-Race-Engineer/issues/84). Full Replay player/Flashback, strategy, UI signoff, signed Launcher remain G3–G5/#82. The stable `v0.8.4`, `main`, release signatures and user Data/ are untouched.

---

### G2 RAW fidelity: весь протокол 2026 (13.12.2026)

Сверили [официальный формат EA F1 25: 2026 Season Pack UDP](https://forums.ea.com/blog/f1-games-game-info-hub-en/ea-sports%E2%84%A2-f1%C2%AE25-2026-season-pack-udp-specification/12187347) с [таблицей пакетов](https://github.com/rdgonzaga/f1-game-telemetry/blob/main/docs/udp-spec.md). Обнаружен новый риск функциональной регрессии: новый LIVE decoder распознаёт лишь 6 типов для Race Control, но архив v0.8.4 сохранял **полный поток**. G2 теперь отделяет `decode_packet` для безопасного HUD от `is_recordable_raw_packet`: все **17 официальных типов 2026 (ID 0–16)** пропускаются в оригинальный RAW SQLite **только** при точном размере, версии, UID и корректном F1 заголовке. Поддерживаются Motion, CarSetups, FinalClassification, SessionHistory, TyreSets, MotionEx, TimeTrial, LapPositions, CarTelemetry2, Events (FLBK/SCAR) и остальные ранее пропускаемые RAW. Неизвестные/повреждённые форматы отклоняются. Неизвестные UI-поля **не подменяются выдуманными**.

Второй CI [run #49136649536](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49136649536) выявил опечатку байтовой сигнатуры в новой проверке события FLBK (`b"\\\\xea\\\\x07"` вместо реального `b"\\xea\\x07"`), отчего новое тестовое событие отклонялось. Исправлено; тест FLBK теперь использует **45 байт** по официальному формату, добавлен regression test записи raw Motion (0) и CarTelemetry2 (16), не требующих декодирования в HUD. Актуальный CI после последнего изменения является обязательным gate; не считать проваленные предыдущие прогоны успехом. Остальные функции Replay/Flashback воспроизведения остаются G3, PS5-приёмка G2 ещё впереди.

---

### G2 integrity discovery — Flashback RAW events and UI source truth (13.12.2026)

После интеграции обнаружен **функциональный риск потери событий Replay**: новый `LiveAccumulator090` правильно игнорирует F1 event packet ID=3 для показателей HUD, но ранее тот же фильтр не позволял пропускать FLBK/SCAR в RAW архив, хотя оригинальный `replay.rewind()` зависит от FLBK для корректной очистки перемотки. Исправлено: `live_protocol_090.is_recordable_event_packet` строго проверяет F1 2026 заголовок, UID, индекс машины, допустимую длину и формат event; `LiveTelemetryService090` передаёт такие RAW события **только** в `RecordingSink090` (без выдуманных чисел HUD). Тот же оригинальный `Archive.add` сохраняет их в существующей базе, test `test_flashback_event_is_raw_archived_for_original_replay` проверяет фактические SQLite bytes; испорченные события отклоняются. Полный `replay.load(clean=True)` и последовательность Flashback входят в G3 gate.

Технический GUI-индикатор G2 теперь показывает фактические состояния `LIVE`, `ОЖИДАНИЕ UDP`, `СИГНАЛ ПОТЕРЯН`, `ОШИБКА LIVE / ЗАПИСИ` на основании настоящего `ProductionLive090`, а не постоянно зелёный статус после первоначального подключения. Проверка выполняется Tk-таймером, удаляемым при остановке и закрытии хоста. G1-only offline режим остаётся неизменным.

**Первый сквозной CI test failed — исправлено в тесте, повторная проверка:** [run #49136226403](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49136226403) показал одинаковую ошибку на Windows и Linux: тест прекращал UDP-поток, заметив первый зарегистрированный session, ещё до обработки второй группы пакетов (7 вместо ожидаемых 12). В `test_090_g2_live_recording` ожидание привязано к **проверенной скорости второй группы**, а не к факту существования записи. Окончательный PASS G2 требует зелёного актуального CI и проверки PS5; прежний провал не скрывается.

---

## G2 — единый LIVE + RAW/Replay запись через существующий Archive (13.12.2026)

**G2 INTEGRATION IN PROGRESS, не production release.** Принятый G1-хост `G1IntegratedHost090` получил явные `start_live(host, port)` и `stop_live()`. При старте в нём работает **ровно один** `ProductionLive090`, который связывает `LiveTelemetryService090` (один UDP-приёмник и `LiveAccumulator090`) с **оригинальными** `profiles.ProfileStore` + `replay.Archive`. Тот же проверенный LIVE snapshot рендерится новым Race Control/Peloton и, после достаточных speed/lap полей, сохраняется в ту же SQLite как `Archive.snapshot()` примерно 1 раз/сек, на том же UDP-потоке. Источники и модель не дублируются. Оригинальный Replay reader `replay.load(clean=False)` может открыть такие кадры; полная Flashback-проекция и операции Replay остаются G3.

**Исправлена защита владельца:** до этого `RecordingSink090` проверял `ProfileStore.active()` лишь при первичной регистрации сессии. Теперь делает это **на каждом пакете**, останавливая запись и UDP fail-closed при попытке изменить владельца уже зарегистрированной сессии. При нажатии «Сменить профиль» активный SQLite writer запрещает диалог; если приёмник включён, но RAW ещё не пишется, host сначала безопасно останавливает worker и закрывает writer до открытия вложенного Tk диалога. При закрытии приложения порядок: сначала LIVE widgets/timers, затем receiver/SQLite worker join, затем оригинальный ProfileStore context/Archive. Исходные данные не мигрируют.

**QA запуск по явному согласию и только с отдельной Data:** `python app/entrypoint_090.py --g1-acceptance --data-root "<QA>/AI Race Engineer/Data" --g2-live --bind 127.0.0.1 --port 20777`; локальную синтетику можно подавать через `python ci/simulate_f1_udp_090.py --simulate --seconds 10 --hz 10`. При использовании PS5 отдельный ручной LAN-test с `--bind 0.0.0.0` допустим только после закрытия установленной v0.8.4, но это **ещё не подтверждённая hardware-приёмка**. Без `--g2-live` G1 entrypoint остаётся полностью offline; обычный read-only Preview не трогает SQLite.

**Автотесты:** `tests/test_090_recording_sink.py` — отказ при подмене активного владельца уже после создания записи; `tests/test_090_g2_live_recording.py` — loopback synthetic UDP → подтверждённый ProfileStore session ledger → RAW/snapshots в SQLite → оригинальный `replay.load`, запрет второго приёмника; `tests/test_090_g1_integrated_host.py` — единый реальный Tk runtime, блокировка смены пилота во время LIVE и успешная смена после stop. Все тесты работают с `TemporaryDirectory`, установленная v0.8.4 не изменяется. **G2 PASS запрещён до подтверждения актуального CI, сценариев потери сигнала, Flashback и ручной Windows/PS5 QA.** Release blocker [#82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82).

---

## G1 технически завершён: единый Tk host + оригинальные сервисы v0.8.4 (13.12.2026)

**G1 HOST BOUNDARY — TECHNICAL PASS, release всё ещё BLOCKED.** В рабочей ветке создан `app/entrypoint_090.py`: единая точка входа для оригинального onboarding, `ProfileStore`, `Archive`, старого bug-report UI и `G1IntegratedHost090` с новой оболочкой. Сквозные Windows UI/CLI-тесты подтверждают переключение двух настоящих временных профилей, изменение имени/инженера, блокировку изменения владельца при активном SQLite-recorder, защиту Replay worker, вызов прежней формы ошибок, один Tk runtime и корректное закрытие. Вход в тестовую ветвь только по явным `--g1-acceptance --data-root <QA>/AI Race Engineer/Data`, пользовательская установленная `Data/` запрещена, legacy `storage` импортируется **после** перенаправления `LOCALAPPDATA`. QA режим **не включает UDP**, полноценную запись и Replay player: это G2/G3.

**Evidence:** [Windows/Linux CI #49135172740](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49135172740) — **488 тестов OK на каждой платформе**, Linux skipped=52; [Windows Preview #49135172758](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49135172758) — Success. `docs/ARE_090_ARCHITECTURE_PARITY_REVIEW.md` фиксирует границы результата. **Не тегировать и не публиковать 0.9.0, не заменять production v0.8.4:** original LIVE capture, full Replay, Strategy, launcher/update/rollback и окончательная visual acceptance остаются заблокированы #82 и gates G2–G5. Нет новой пользовательской EXE, никаких изменений в `main`.

---

## ARE 0.9.0 — G1 single-entrypoint acceptance (13.12.2026)

`app/entrypoint_090.py` теперь запускает **один** Tk host v0.9.0 с оригинальным `ProfileStore`, модальным onboarding v0.8.4 и `G1IntegratedHost090` (новая оболочка, профиль/инженер, баг-репорт, Replay browser). В отличие от прежнего `ci/g1_integration_090.py`, это готовая к развитию производственная **точка входа**, но **НЕ публичная production-сборка**: G1-проверка разрешена только при обоих флагах `--g1-acceptance --data-root <existing-QA-folder>/AI Race Engineer/Data`, проверяет отсутствие симлинков и отказывает в работе с установленной пользовательской `Data/`. Перед импортом существующих `profiles.py` и `storage.py` перенаправляет `LOCALAPPDATA` на родителя QA folder, предотвращая создание пользовательских папок и обособляя очередь `bug_reports`. G1 host **не открывает UDP 20777**: его подключение к настоящему production LIVE recorder остаётся G2.

`tests/test_090_g1_entrypoint.py` проверяет обязательные opt-in флаги, запрет установки к пользовательским данным, отсутствие побочных эффектов и запуск/закрытие реального единственного Tk host на Windows в изолированном subprocess. Дополнительно остаются `tests/test_090_g1_integrated_host.py`, `tests/test_090_g1_sandbox_isolation.py` и `tests/test_090_production_context.py`. **Гейт G1 можно признать PASS лишь после зелёного CI и подтверждённого Windows single-entrypoint QA, но это не означает выполнения G2/G3/G4/G5 или разрешения выпуска v0.9.0.** Ветка `main`, опубликованная v0.8.4 и пользовательская Data/ не изменяются.

---

### G1 sandbox isolation hotfix (13.12.2026)

В ходе аудита обнаружен **ранее неучтённый побочный эффект production v0.8.4**: `app/storage.py` выполняет `RECORDINGS.mkdir()` **во время импорта**, ещё до явного создания `ProfileStore`. Изначальная `ci/g1_integration_090.py --sandbox` импортировала ProfileStore на верхнем уровне и могла создать `Data/recordings` по реальному `LOCALAPPDATA`, несмотря на временную тестовую SQLite. Исправлено: все legacy-app импорты выполняются **только после** перенаправления процесса `LOCALAPPDATA` на `TemporaryDirectory`; туда же направлена оригинальная очередь bug_reports. Без `--sandbox` инструмент немедленно отказывает, не импортируя legacy modules и не создавая каталоги. Три регрессионных subprocess-теста `tests/test_090_g1_sandbox_isolation.py` проверяют отсутствие пользовательских побочных эффектов, реальный `storage.ROOT`, `registry.sqlite` и `bug_reports.data_folder()` в изолированной временной папке. **Примечание:** намеренно подтверждённая пользователем отправка баг-репорта через GitHub CLI в старом диалоге остаётся отдельной внешней операцией; автоматических отправок нет.

---

## ARE 0.9.0 — G1: единая реальная Tk оболочка + существующие сервисы, sandbox gate (13.12.2026)

**G1 PARTIAL — QA-интеграция реализована, production release НЕ готов.** Новый `app/g1_integrated_host_090.py::G1IntegratedHost090` впервые в одном реальном Tk-runtime объединяет `AppShell090`, оригинальный `profiles.ProfileStore`, `replay.Archive`, `ui.onboarding.choose_profile`, `ui.bug_report.show_report_dialog` и `OwnedReplayHost090` (чтение только записей своего профиля). Реальные действия заголовка подключаются через `ProductionContext090`; поток UDP **не запускается** и никакие вымышленные значения LIVE не показываются. Повторный запуск второго профиля не создаёт второй SQLite registry.

**Безопасный запуск G1 для QA (только разработчики):** `python ci/g1_integration_090.py --sandbox` создаёт два заведомо тестовых профиля в `tempfile.TemporaryDirectory`, открывает настоящие новые UI-кнопки и браузер Replay, после закрытия уничтожает тестовый Data/. Публичный EXE/Launcher, пользовательский `%LOCALAPPDATA%/AI Race Engineer/Data`, рабочие профили, сеть и `main` не затрагиваются. Без явного `--sandbox` скрипт отказывает в запуске. **Эта песочница не заменяет полнофункциональный продукт.**

**Исправления жизненного цикла:** Replay-контроллер инвалидируется **перед** запуском модального мастера профилей, т.к. `choose_profile` может сохранять новую активную личность внутри nested Tk event loop; после выбора используется повторная проверка владельца/записи. При редактировании имени пилота или инженера без смены UUID `ProductionContext090.identity` обновляется без перепривязки Archive. Закрытие G1 хоста очищает Tk таймеры, Replay worker, необслуживающий UDP service и оригинальный Archive. `tests/test_090_g1_integrated_host.py` проверяет это на реальном Windows Tk и временном ProfileStore/SQLite с заголовком и действующей формой баг-репорта.

**Оставшиеся release-blockers:** оригинальные production entrypoint `app/race.py`, запись LIVE и snapshots, полный Replay/Flashback, стратегия, signed Launcher, старые Data/ и визуальная приёмка пока не интегрированы в окончательную сборку; G1 нельзя пометить PASS до полного runtime и Windows-проверки. [G1 Issue #83](https://github.com/OldDubcev/AI-Race-Engineer/issues/83), [Parity #82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82).

---

### G2 Windows CI incident (13.12.2026) — исправлено, повторная проверка

Первый пакет G2 был **успешен на Linux и Preview**, но полный Windows CI [run #49132232215](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49132232215) выявил **1 ERROR из 476 тестов**: `test_real_loopback_worker_records_and_closes_sqlite_same_thread` завершался `PermissionError [WinError 32]` при удалении временного SQLite-файла. Причина — сам **тестовый инспектор** `with sqlite3.connect(path) as db` использовал transaction context manager, который делает commit/rollback, но **не закрывает соединение**. Windows удерживает дескриптор файла, пока объект жив. В тесте заменено на `with contextlib.closing(sqlite3.connect(path)) as db` с гарантированным закрытием до cleanup. Это не ошибка PS5/UDP и не свидетельство потери данных пользователя; тем не менее Windows gate не будет признан PASS до успешного повторного запуска. Preview успешен, опубликованные компоненты не менялись.

---

## ARE 0.9.0 — G2 в разработке: один UDP-поток, запись через старый Archive (13.12.2026)

**G2 PARTIAL, не production release.** Добавлен `app/recording_sink_090.py::RecordingSink090`: принимает только валидированные пакеты F1 25/2026, использует **оригинальные** `profiles.ProfileStore.register_recording` и `replay.Archive.add`, проверяет владельца при каждой новой записи, не дублирует строки сессий, запрещает запись из разных потоков, останавливает поток на ошибке регистрации. `app/production_live_090.py::ProductionLive090` объединяет данный recorder с **одним** `LiveTelemetryService090` (второго UDP-сокета нет). Сборка `ci/preview_live_090.py` остаётся read-only — callback записи не подключается.

**Критический потоковый дефект найден ДО релиза и исправлен:** SQLite соединение Archive создаётся в UDP-потоке и не может штатно закрываться основным Tk-потоком. Теперь UDP-сервис вызывает `on_receiver_stopped` в собственном `finally`, закрывает/commit SQLite **на том же worker-потоке**, затем host делает `join`; `RecordingSink090.close` отклоняет небезопасное закрытие из другого потока. При невозможности остановить UDP worker запись НЕ закрывается конкурирующим Tk-потоком. `LiveTelemetryService090` при ошибке recorder сбрасывает сохранённый in-memory snapshot и останавливает пакетный поток. `tests/test_090_recording_sink.py`, `tests/test_090_recording_receiver.py`, `tests/test_090_production_live.py` включают тест **реального UDP loopback → исходный Archive → SQLite сессия → закрытие из потока-писателя** с временным отдельным `Data/`.

**Пока не готово:** G1 full production entrypoint, Session snapshots/полный Replay pipeline, интеграция стратегии, стабильная навигация, package+Launcher. Нельзя считать G2 PASS только по синтетике и unit-тестам; ещё нужна настоящая PS5 гонка и Windows e2e. Релизная защита `ci/guard_090_release.py` продолжает блокировать 0.9.0 до полного G1–G5/P01–P16 и явного согласования пользователем. Production v0.8.4 и пользовательские данные не менялись.

---

## ARE 0.9.0 — stability pass: ownership race, scoped preview CI (13.12.2026)

Пакет стабилизации G1 без выпуска нового пользовательского EXE. После успешного полного набора **458 тестов на Windows и 458 на Linux** в GitHub Actions #49129487540 был обнаружен дополнительный сценарий реентерабельности: callback сброса Replay/LIVE/аналитики при смене профиля может открыть SQLite recorder уже **после** первой проверки `Archive.db`. `ProductionContext090` теперь перепроверяет `is_recording()` после каждого callback и **никогда не закрывает возникшую активную запись**; состояние fail-closed, host требует безопасного восстановления. Новый тест `test_reset_callbacks_cannot_silently_close_new_recorder` проверяет все три точки с настоящим временным архивом. Это защита оригинальных профилей v0.8.4, не второе хранилище.

Чтобы ускорить разработку, `.github/workflows/are-090-preview.yml` теперь реагирует лишь на файлы, влияющие на графический/UDP Preview, а не на любые изменения в `app/`, `ci/` или production-тестах. Полный кроссплатформенный unit workflow остаётся обязательным для production-кода, а тяжёлый PyInstaller Preview не будет запускаться на каждое изменение координатора профилей. Зелёный Preview остаётся **не** признаком готовности production v0.9.0.

**G1 PARTIAL, G2–G5 BLOCKED:** пока нет полного production-host с LIVE-записью, оригинальным Replay/Feedback и проверками Launcher, релиз остаётся заблокированным. Данные и стабильная v0.8.4 не изменяются. Источники: [#82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82), [#83](https://github.com/OldDubcev/AI-Race-Engineer/issues/83), [архитектурная матрица](docs/ARE_090_ARCHITECTURE_PARITY_REVIEW.md).

---

## ARE 0.9.0 — fail-closed защита production-релиза (13.12.2026)

Чтобы никогда больше не принять успешный технический Preview за готовое приложение, в `ci/build_release.py` добавлен **обязательный pre-sign check** `ci/guard_090_release.py`: при попытке подписать любой `0.9.x` он блокирует сборку, пока не представлен `docs/ARE_090_RELEASE_ACCEPTANCE.json` для точной версии со всеми шестью подтверждёнными G1–G5/P01–P16 gate, проверяемыми ссылками на доказательства и отдельным явным согласием пользователя. Также проверяет наличие исходных production-модулей в signed manifest. **Файла acceptance сейчас намеренно нет: v0.9.0 не готова.** Тесты `tests/test_090_release_safety.py` проверяют отрицательные сценарии и отсутствие влияния на версию v0.8.4. Это дополнительный предохранитель, **не замена** проверки качества и достоверности доказательств человеком.

Остаются открыты [#82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82) и [#83](https://github.com/OldDubcev/AI-Race-Engineer/issues/83): production host ещё не интегрирован полностью, а изолированный Windows Preview не считается end-to-end доказательством работы v0.9.0. Стабильная v0.8.4 не затронута.

---

## ARE 0.9.0 — G1: реальные ProfileStore/Archive и fail-closed смена профиля (13.12.2026)

**Следующий этап разработки:** `app/production_context_090.py::ProductionContext090` объединяет существующие модули v0.8.4 `ProfileStore` и `Archive` без новой базы и без второго UDP-приёмника. Выбранный пилот сверяется с persistent registry, recorder ownership проверяется по настоящему `Archive.db`, при смене выполняются обязательные callback-сбросы Replay/LIVE/аналитики, idle Archive закрывается и пересоздаётся для нового профиля. При ошибке сброса контекст помечается небезопасным для повторного использования. Изолированный Preview по-прежнему не подключает пользовательскую Data/.

**Обнаружен/исправлен дополнительный race condition:** модальный мастер выбора профиля обрабатывает события Tk и может начать запись после предварительной проверки. `LegacyActionsPort090` повторно проверяет запись и актуальный `store.active()` после возвращения диалога, безопасно откатывает выбор или блокирует несогласованное состояние. Добавлены интеграционные тесты на временном настоящем SQLite и настоящем `Archive.add()`, на отключённые callbacks и обратный вызов оригинальной формы баг-репорта.

**G1 PARTIAL — не release:** модуль ещё должен быть включён в полноценный production-host и пройти пользовательские сценарии recording/replay/launcher. Следить за статусом в [Issue #83](https://github.com/OldDubcev/AI-Race-Engineer/issues/83), [матрице P01–P16](docs/ARE_090_ARCHITECTURE_PARITY_REVIEW.md). Никаких изменений `main`, текущей v0.8.4, реальной Data/ или отправки пользователю нового EXE.

---

## ARE 0.9.0 — реструктуризация архитектуры и PR / полная функциональная преемственность (13.12.2026)

**Важный продуктовый принцип:** v0.9.0 является развитием production v0.8.4, а не новым приложением, не новым ProfileStore, не отдельным UDP-просмотрщиком. Инвентаризация реального тега `v0.8.4`, `app/race.py`, ProfileStore, Replay/Archive, Strategy, Feedback и Launcher с обязательными проверками описана в [архитектурной матрице P01–P16](docs/ARE_090_ARCHITECTURE_PARITY_REVIEW.md). [Issue #82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82) — P0 release blocker до полной производственной интеграции и приёмки.

**PR housekeeping:** проведена ревизия 25 открытых PR и ancestry-проверка. **18 доказанно включённых в наследуемую ветку stacked-черновиков закрыты как ARCHIVED, без merge и без удаления веток или коммитов**. Остаются 7 PR, сгруппированные в [реестре PR](docs/ARE_090_PR_PORTFOLIO.md). Канонические gate: [#67](https://github.com/OldDubcev/AI-Race-Engineer/pull/67) — draft production integration → main, **заблокирован**; [#81](https://github.com/OldDubcev/AI-Race-Engineer/pull/81) — текущая изолированная dev UI/LIVE ветка, **не весь продукт**. Не считать изолированный Preview релизом, не публиковать 0.9.0 до восстановленной функциональности.

**Первый реальный интеграционный код:** `AppShell090.install_production_actions()` — действия профиля и баг-репорта только при предоставлении живых callbacks; `ui/legacy_actions_port_090.py` повторно использует **существующие** `choose_profile`, `show_report_dialog` и переданный production ProfileStore, с запретом смены во время записи и rollback active preference при ошибке host context-reset. Присутствуют новые тесты ports/toolbar. **Это PARTIAL G1, не полная интеграция:** полноценный production host со всеми Replay/recording/strategy/launcher обязан быть внедрён и проверен отдельно. Пользователь продолжает тестировать текущую EXE; **новую EXE пока не предоставлять**. Опубликованная v0.8.4 и пользовательская Data/ не затронуты.

---

## ARE v0.9.0 — mandatory v0.8.4 feature-parity gate (13.12.2026)

**Найден функциональный пробел между техническим 0.9 Preview и production 0.8.4:** верхние действия **«Сменить профиль»** и **«Сообщить об ошибке»** отсутствуют в текущем новом shell; ссылка «Профиль» сама по себе не доказывает работающего переключения пользователей. Отдельный `ci/preview_live_090.py` намеренно не подключает ProfileStore, сохранение сессий или Replay — он нужен только для изолированных UI/UDP-тестов и не является всей v0.9.0. Полноценный релиз без функциональной совместимости с v0.8.4 **запрещён**.

**Обязательные работы:** [Issue #82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82) — аудит всех функций v0.8.4 (профили и их переключение, отправка ошибки, UDP LIVE, запись, Replay, аналитика, сохранение данных, лаунчер/обновление), рабочие кнопки и интеграция с production-сервисами, тесты миграции и Windows-приёмка. Пользователь продолжает собирать замечания к действующему Preview, **новую EXE-сборку пока не отправлять**; параллельно учитывать UI-дефекты несбалансированных метрик Race Control и регресс дизайна пелотона. Не путать успешные 434 теста изолированного Preview с проверкой полного приложения.

---

## ARE 0.9.0 — drag-resize responsive car/HUD, phase 2 (13.12.2026)

**User feedback:** Windows Preview window drag is much smoother and closes without errors, but during fast resize the central car/HUD remained at the old scale/position because full Pillow resampling was intentionally deferred for 140 ms. The user requests artwork that follows resizing continuously.

**Development implementation:** `app/ui/car_schematic_090.py` now coalesces expensive image re-renders into two stages: a fast, throttled (45 ms) bilinear/quantized-dimension preview during a resize storm, followed by one 150 ms settled LANCZOS redraw. Car/HUD transparency bounds are normalized **once when loading**, preventing off-center art/empty transparent margins from shifting a visual off the center of the Canvas. Real telemetry is retained during the resize; it stays explicitly real/unknown or simulator-labeled. All Tk operations remain on the main event loop; no background image threads are spawned. Timers are canceled on destroy. New regression tests cover preview timer coalescing, sharp redraw, and alpha asset alignment.

**Acceptance not yet complete:** require a fresh successful Windows Preview Actions run, then manually check rapid 100/125/150%-DPI resize, wheel hotspots and telemetry on user's actual Windows PC; do not claim measured FPS. Current stable v0.8.4 / launcher unchanged.

---

## ARE 0.9.0 — устранение ошибки при закрытии Windows Preview (13.12.2026)

**Подтверждённый пользовательский дефект:** при закрытии окна Windows Preview возникало `_tkinter.TclError: can't invoke "winfo" command: application has been destroyed` в `ci/preview_live_090.py`. Причина: обработчик `WM_DELETE_WINDOW` уже уничтожил Tk, после чего `finally` обращался к `root.winfo_exists()`.

**Исправление в рабочей ветке:** единый идемпотентный `shutdown()` закрывает host/service и Tk ровно один раз; проверка `winfo_exists` после уничтожения окна исключена. Добавлены unit-тесты штатного WM-закрытия и завершения `mainloop`; Windows Preview CI теперь отправляет настоящую команду Win32 `WM_CLOSE` запущенному frozen EXE и проверяет код завершения 0, дополнительно к тесту запуска без параметров и симуляции UDP. **Старый Preview EXE не обновляется автоматически**. Обновлённую сборку необходимо получить из нового успешного GitHub Actions run и проверить на Windows 11 вручную. Стабильная v0.8.4 не изменена.

---

## ARE 0.9.0 — BUG: severe Windows window-resize stutter (13.12.2026)

**User-reported performance blocker:** live dragging/resizing the Windows window stutters heavily when the Race Control screen is visible. Root cause identified in `app/ui/car_schematic_090.py`: each Tk `<Configure>` immediately invoked `_draw()`, which could run two `PIL.Image.resize(..., LANCZOS)` + `ImageTk.PhotoImage` conversions per pixel of drag; simultaneous live UDP telemetry `render()` calls could force more redraws.

**Development fix:** defer and coalesce resize redraws using a cancellable 140-ms settling timer, retain the latest telemetry while resizing, paint it on the next settled draw, cancel the pending timer on widget destruction. Resize updates no longer execute expensive image operations synchronously for each mouse movement. Added Tk regression tests for rapid resize bursts, latest telemetry retention, focus and destroy cleanup. **Visual/performance acceptance still required on the user's Windows laptop** after a new successful GitHub Windows Preview build; no benchmark or FPS claim made. [PR #81](https://github.com/OldDubcev/AI-Race-Engineer/pull/81).

---

## ARE 0.9.0 — Windows Preview double-click startup fix (13.12.2026)

**Known defect fixed in development branch:** the first packaged Windows Preview exited silently when double-clicked because `ci/preview_live_090.py` incorrectly required `--listen` even for opening the GUI. A frozen `--windowed` app hides argparse errors from the user. **Fixed:** launching `AI Race Engineer 0.9 Preview.exe` with no arguments now opens the real dashboard with a visible `ПРОСМОТР · UDP отключён` status and must not bind UDP port 20777. Users who intentionally start a telemetry receiver still use `--listen`; simulation still requires `--listen --simulation --bind 127.0.0.1`. No silent fake LIVE data. The dedicated Windows Preview CI now smoke-tests a no-argument frozen GUI launch in addition to the prior synthetic UDP smoke. Added a unit regression verifying no UDP source start in preview mode.

**Old artifact caveat:** the previously downloaded unsigned EXE (GitHub Actions run 49119964506) still has the bug; user must download the *new* successful Windows Preview artifact after CI validates this commit. No production release is touched.

---

## ARE 0.9.0 — verified PNGs committed; isolated Windows Preview CI (13.12.2026)

**PNG upload complete:** original `assets/race_control/car-top.png` and `assets/race_control/hud-radar.png` are now committed to `feature/are-090-race-control-peloton-fidelity` in commit `a9ae6f7` (user's authorized Git push, independently confirmed by the GitHub API). SHA-256 integrity remains enforced by `ci/ui_assets_manifest_090.py` during packaging; source checkout now includes both layers. Previous documentation paragraphs describing the PNG upload as pending are historical snapshots, **superseded by this entry**.

**Windows visual packaging CI:** new `.github/workflows/are-090-preview.yml` runs for draft PRs as a dedicated 0.9-only Windows job, without unnecessarily rebuilding the production 0.8.4/launcher. It validates approved image hashes and targeted tests, packages the actual 0.9 PyInstaller EXE, verifies both PNGs in onedir, runs frozen CLI `--help`, starts the frozen GUI with explicitly labeled loopback-only simulation, sends synthetic F1 25 UDP data, checks the process stays alive, and confirms that no profile database was created. Successful jobs upload a **seven-day unsigned Preview** artifact for Windows visual QA. A completed green CI is **required before** advancing. This is not a production release: no updater, signed bundle, or normal Windows/DPI manual acceptance is claimed.

**Tracking:** [PR #81](https://github.com/OldDubcev/AI-Race-Engineer/pull/81), [Issue #80](https://github.com/OldDubcev/AI-Race-Engineer/issues/80). Existing stable releases remain unchanged.

---

## ARE 0.9.0 — original PNG binary upload gate (13.12.2026)

**Verified original artifacts:** `ARE_090_visual_assets.zip` contains `assets/race_control/car-top.png` (800×1200, SHA-256 `04cefedeef3781acebf963d65e0c74f032b47ac20fd7ad3661b12d61dc8c7d2a`) and `assets/race_control/hud-radar.png` (1024×1024, SHA-256 `812ba92bbeadf3e7968cc3da2298d81d75d25c60eb8fefc1a39072441c0e4469`). They have been locally inspected, but **the two actual binary PNG blobs have NOT been added to GitHub**. Text-only GitHub connector cannot directly read/upload these local binary bytes. Do not describe them as committed.

A safe one-command git upload script was added at `ci/upload_approved_png_090.ps1`. On a Windows PC with Git authorization, supply the original archive:

```powershell
.\ci\upload_approved_png_090.ps1 -Archive "C:\Path\To\ARE_090_visual_assets.zip"
```

It checks exact SHA-256, clones only `feature/are-090-race-control-peloton-fidelity`, adds only the two approved PNGs and pushes to that same feature branch; **not main**. Until the binary upload is successful, `ci/build_windows_preview_090.py` correctly fails its strict visual asset gate. Previous CI run reported one Windows UI selection test failure; the renderer now replaces hit-region dictionaries atomically to avoid mutating collections during redraw. Re-run the Windows suite before calling the fix accepted.

---

## ARE 0.9.0 — reproducible visual assets & isolated Windows preview (13.12.2026)

Графический слой Race Control теперь поддерживает **две независимые прозрачные PNG-текстуры**: реалистичный болид сверху и HUD, с кэшированием масштаба и живыми интерактивными данными поверх изображения. Для подготовки файлов из утверждённого ZIP добавлен `ci/install_race_visual_assets_090.py`, который проверяет SHA-256, формат RGBA, разрешение и запрещает подмену существующих файлов. `ci/build_windows_preview_090.py` изолирован от production-пакетировщика 0.8.4 и требует наличия обеих графических текстур до запуска Windows/PyInstaller сборки. Тесты проверяют безопасную установку и предсказуемое поведение при отсутствии графики.

**Важно:** PNG-файлы пока **не внесены в GitHub**, исходный ZIP находится в материалах проекта. Графика должна быть установлена на рабочей копии по [инструкции](docs/ARE_090_VISUAL_ASSET_INSTALL.md). До включения бинарных ресурсов в репозиторий и проверки реального EXE этот этап **не считается завершённым**. Работа ведётся в [PR #81](https://github.com/OldDubcev/AI-Race-Engineer/pull/81); опубликованная 0.8.4 и Launcher не затронуты. Полная проверка на Windows 11 и подтверждение пользователя остаются обязательными для v0.9.0.

---

## ARE 0.9.0 — Race Control car visual pass 2 (13.12.2026)

**Work-in-progress in branch `feature/are-090-race-control-peloton-fidelity`; not released or merged.** The car-first layout now includes native, clickable tire callouts with quantitative wear bars, synchronized active-wheel highlighting and a real four-wheel values table alongside speed/ERS/fuel/lap instruments. The visualization accepts an **optional external `assets/race_control/car-top.png` RGBA PNG**; if this file is not packaged, the existing vector car remains visible, with identical live callouts. PNG is resized only when geometry changes (cached Tk PhotoImage, no repeated per-frame decode). The corresponding visual asset bundle was prepared separately for integration, but **the PNG has not yet been committed to this branch**, so checking out GitHub alone currently uses the vector fallback.

Data provenance remains verified F1 25 UDP (or explicitly labeled loopback synthetic QA); source loss clears readouts. Regression tests cover tyre packet mapping, focus interaction and table update. **Do not claim final screenshot match, finished Windows EXE, or user acceptance until the actual PNG is bundled and visually checked.** [Release blocker #80](https://github.com/OldDubcev/AI-Race-Engineer/issues/80).

---

## ARE 0.9.0 — Race Control / Пелотон, инженерный этап разработки (13.12.2026)

**Branch:** `feature/are-090-race-control-peloton-fidelity` (based on synthetic UDP branch). User-approved photoreal mockup remains the **final target**; **current implementation is an interim native Tk vector car visualization**, not yet the approved photoreal image asset. **Not a release.**

- Race Control: replaced uniform 15-card data grid with a car-centric two-column layout, ten telemetry instruments and a scalable car diagram showing individual wheel wear/surface/core temperatures, compound and age. Four-wheel source mapping honors F1 protocol order **RL, RR, FL, FR** and displays **FL, FR, RL, RR** correctly; unavailable measurements show dashes.
- Peloton: dark theme, keyboard/mouse single selection, data summary of selected driver, canonical stable `car_index`, incremental row updating/reordering without rebuilding the entire table every tick, selection reset on session change or source loss.
- UDP synthetic QA: two leading drivers exchange positions every 20 seconds to exercise real reordering; simulation remains loopback-only, finite, explicitly labeled and never accesses user recordings.
- New regression coverage: `tests/test_090_peloton_fidelity.py`, `tests/test_090_car_visual.py`.
- **Still required before release:** package the generated photoreal ARE car + separate transparent HUD/illustration assets, integrate responsive callouts matching approved mockup (current fallback schematic is less realistic), visually validate Windows DPI/EXE, verify full suite and live PS5 packet stream, merge to release-candidate branch and obtain user acceptance. Passing earlier 411 tests is **not** a substitute for re-running CI on this branch.
- Tracking: [#80](https://github.com/OldDubcev/AI-Race-Engineer/issues/80). Existing production ARE 0.8.4 / Launcher remains untouched.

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


**Новый визуальный деморежим только для локального сравнения с макетом:** `.\\.venv\\Scripts\\python.exe ci\\preview_dashboard_090.py --demo` показывает искусственно сгенерированные времена 56 кругов и явно маркирует их **ДЕМО**. Без флага остаются честные пустые карточки. Деморежим существует только в dev-preview, не подключён к установленной ARE, реальным записям, ProfileStore и Launcher. Не использовать эти цифры для вывода о работе игры.

## ARE 0.9.0 — VISUAL-FIX-02, второй проход по утверждённому макету

Создан отдельный слой визуальной точности поверх [FEAT-012 PR #63](https://github.com/OldDubcev/AI-Race-Engineer/pull/63), подробнее в [документе визуальных и совместимых критериев](docs/ARE_090_VISUAL_FIDELITY_PASS2.md). Шапка и нейтральная status capsule, единые векторные иконки меню, уточнённые 7 карточек с тремя рядами и заголовками, честные placeholder states без выдуманной телеметрии, измеренные оси графика и сохранённые разрывы кругов. GUI код изолирован от `race.py`, ProfileStore, Launcher; контракты `register_screen`, `unregister_screen`, `set_source_status` и Replay presentation сохранены. **Исправлена обратная совместимость** с прежним footer-only host/stub. Новые локальные GUI-регрессии в `tests/test_visual_fidelity_090.py`. Изменения не merged, нет CI PASS до восстановления квоты; нужна Windows визуальная приёмка по новому скриншоту.

---

**Windows visual preview (opt-in, does not read pilot data):** from repo root run `.\\.venv\\Scripts\\python.exe ci\\preview_dashboard_090.py`. Seven approved nav sections, ARE vector logo/window icon and seven real dashboard cards; until owned Replay loads, values/other lines remain explicitly unavailable. Verify actual screenshots before claiming mockup fidelity. Test `.\\.venv\\Scripts\\python.exe -m unittest discover -s tests -p test_approved_dashboard_090.py -v`; full local regression suite separately. Frozen EXE titlebar/taskbar/Explorer branding must be tested separately.\n\n## FEAT-012 — Визуальный эталон пользователя реализован в отдельном Tk-скелете (12.12.2026)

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

## ARE 0.9.0 — безопасный Replay worker и защита от смены профиля

Следующий stacked draft срез поверх PR #58. `app/ui/replay_overview_worker.py` содержит **единственный фоновой worker** (не более одной активной загрузки) для `replay.load(clean=True)` + измеренного `build_overview`. До чтения запись обязана пройти **предоставленный host-ом thread-safe validator доступа** (ownership, выбранный profile ID, разрешённая директория, отсутствие активной записи, отсутствие symlink); непройденная проверка исключает чтение. Worker **никогда не вызывает Tk**, а в UI возвращает только нейтральные ошибки без раскрытия локальных путей.

`app/ui/replay_overview_controller.py` доставляет результат через `shell.after` на Tk main thread. При смене профиля или записи `invalidate()` отбрасывает устаревшие результаты, отменяет pending UI callbacks и **удаляет `overview` factory вместе с уже показанными данными предыдущего пилота** через новый `AppShell090.unregister_screen`. При закрытии `shutdown(wait=False)`, не блокирует UI. Добавлено 15 тестов `test_replay_overview_worker_090.py` и `test_replay_overview_controller_090.py`.

**Границы:** всё ещё opt-in, основной `app/race.py` не переключён; host-привязка `validate_access` к ProfileStore и текущему источнику Replay пока не подключена; actual Windows GUI, DPI, F1 25 LIVE/Replay и end-to-end защиту папок следует проверять отдельно. Существующий ARE 0.8.4 / Launcher 1.8.1 не изменяются. **Фактически CI blocked:** runs #49014077297 (PR #58) и #49014714126 (PR #59) завершались до старта steps, проверка unit/EXE на новых срезах НЕ подтверждена. Исправления при самопроверке: немедленная очистка графика при выборе другой записи, ограниченная очередь результата (maxsize=1), устранён race в тесте Future.done(). Никаких PASS до исполнения проверок.

---

## ARE 0.9.0 — первый достоверный график темпа в модульном AppShell

Stacked draft PR поверх PR #57; **не релиз и не включение в действующий ARE 0.8.4**.

- `app/ui/overview_presentation_090.py`: чистый ограниченный presenter, читает только измеренные точки из `build_overview`, форматирует время `m:ss.mmm`, строит координаты графика с **разрывами на пропущенных кругах**. Нет фиктивных значений; максимум 300 кругов, некорректные входы отклоняются, лучший круг сверяется с измеренными временами.
- `app/ui/overview_screen_090.py`: опциональная Tk-панель «Обзор» с плоскими navy/graphite карточками, адаптивным Canvas графика, разницей двух кругов только при измеренном `delta_b_minus_a_ms`. `register_replay_overview(shell, model)` разрешает подключение только при подтверждённой Replay-аналитике.
- `tests/test_overview_renderer_090.py`: проверки нормализации, отсутствия выдуманных данных, пропусков, ограничения памяти, невалидных чисел, отсутствия Tk root на импорте, честной ошибки.
- **Реальные данные пока не загружаются прямо из Tk**: родительский компонент обязан предоставить `build_overview(load(path, clean=True))` через существующий async worker и выполнить ownership guard до чтения. Это разделение специально не позволяет блокировать Tk или обходить профили.
- НЕ реализованы ещё: рендер в основном `app/race.py`, интерактивный выбор двух кругов, защита от смены профиля во время worker, полные графики throttle/brake/speed и реальные Windows/PS5 визуальные тесты. Не объявлять FEAT-012/014/015 закрытыми.


---

## ARE 0.9.0 — первый исполняемый каркас AppShell (без включения в production)

Ветка `feature/are-090-appshell-skeleton` основана на проверенной интеграционной ветке [PR #56](https://github.com/OldDubcev/AI-Race-Engineer/pull/56). Добавлен `app/ui/app_shell_090.py`: **реальный опциональный Tk Frame**, упрощённый ARE header, постоянное боковое меню, область содержимого, версия и источник, самостоятельные экраны через `register_screen(section, factory)`, responsive правила. Добавлены пункты «Пелотон» и «Диагностика» в реестр навигации. Пять headless тестов `tests/test_app_shell_skeleton_090.py` проверяют контракт расширения, ввод/безопасность и импорты.

**Важно:** это каркас, а не работающая сборка нового UI: `app/race.py` не переключён на него, реальные графики/карточки и фирменный векторный ARE логотип ещё не подключены. Режимы LIVE/Replay не включаются фиктивно. DPI 100–150%, доступность/клавиатура и реальные Windows скриншоты до приёмки обязательны; `app/version.json` не меняется.

---

## ARE 0.9.0 — интеграционная проверка аналитики, аудита и UI-фундамента

**Проверка интеграции:** `app/ui/overview_model.py` теперь соединяет измеренные `completed_laps` / `pace_trend` / `compare_two_laps` с декларативным реестром панелей. Карточка сравнения включается **только при двух завершённых кругах** (доработка контракта, обнаруженная при интеграции), и не показываются неизвестные сессии, шины или данные. Новые `tests/test_integrated_foundation_090.py` проверяют совместимость, Flashback, отсутствие мутаций, реестр панелей и изолированный benchmark. Полная визуальная интеграция Tk пока не сделана.



**Разработка: интеграционная тестовая ветка `integration/are-090-foundation`, без merge в main и без релиза.** Составлены технические срезы [FEAT-015 #52](https://github.com/OldDubcev/AI-Race-Engineer/pull/52) (темп), [FEAT-014 #53](https://github.com/OldDubcev/AI-Race-Engineer/pull/53) (2 круга), [FEAT-011 #54](https://github.com/OldDubcev/AI-Race-Engineer/pull/54) (архитектурный baseline) и [FEAT-012 #55](https://github.com/OldDubcev/AI-Race-Engineer/pull/55) (модульный минималистичный дизайн-контракт). Изменения из #54/#55 перенесены в интеграционную ветку как независимые файлы (не git merge этих PR); конфликты документации согласованы вручную.

См. [AS-IS аудит](docs/ARCHITECTURE_AUDIT_ARE_090_PHASE1.md), [модульный UI-контракт](docs/ARE_090_MODULAR_UI_CONTRACT.md), [план ARE 0.9.0](docs/RELEASE_PLAN_ARE_V090.md). Объединённые тесты `tests/test_integrated_foundation_090.py` проверяют совместное использование измеренных кругов, рассчитанного тренда, сравнения и capability-реестра. Дизайн v2 (minimal / flat / без glow) утверждён как направление, однако настоящий GUI AppShell пока **не внедрён**. Продукция 0.8.4 / Launcher 1.8.1 остаётся неизменной.

---

## ARE 0.9.0 — второй независимый срез FEAT-014 (без UI)

Ветка `feature/are-090-lap-comparison-core` основана на `feature/are-090-lap-pace-core` (stacked development). Новый модуль `app/lap_comparison.py` сравнивает **два различных подтверждённых завершённых круга одной очищенной Replay-записи** и возвращает точную разницу времён, более быстрый круг либо ничью. Проверки в `tests/test_lap_comparison_090.py` (8 тестов).

Исторические записи сейчас **не дают подтверждённой непрерывной координаты пройденной дистанции**, поэтому новое ядро **не строит** дистанционно выровненные графики скорости/газа/тормоза/ERS и явно отмечает `alignment=lap_time_only`. Сравнение между записями и несовместимыми контекстами также не разрешено этим API. Нет изменения SQLite, AppShell, установленных версий, Launcher и пользовательской папки данных. FEAT-014 **не завершена**, макеты до UI-реализации требуют утверждения.

---

## ARE 0.9.0 — разработка началась (отдельная ветка, без релиза)

Первый технический срез по [FEAT-015 #46](https://github.com/OldDubcev/AI-Race-Engineer/issues/46): **`app/lap_analytics.py`** — детерминированное вычисление времён полностью завершённых кругов и статистики темпа из **очищенных Replay снимков**, без записи в SQLite и без UI-интеграции. Подготовка точек графика: `pace_trend` возвращает время круга, отклонение от лучшего и скользящий средний темп; пропущенные круги разрывают усреднение. Unit tests: `tests/test_lap_analytics_090.py` (13 тестов). Обрабатываются пропуски кругов, невалидные времена, отменённые Flashback круги и возврат таймлайна. **Это не готовый график, не завершение FEAT-015 и не выпущенная ARE 0.9.0.** Ветка/PR: `feature/are-090-lap-pace-core`.

Архитектурные ограничения: значения `lastlap` принимаются только на последовательной границе кругов; нельзя считать пит-стопы и in/out laps исключёнными без подтверждённых маркеров. Пока не внесены изменения в `app/version.json`, Launcher, упакованные signed bundles или пользовательские данные.

---

## GitHub Issues — ревизия 12 декабря 2026

Из 25 проверенных открытых задач **закрыто 5 по подтверждённым основаниям**, остаются открытыми **20**: три принятые функции ARE 0.8.4 (FEAT-003, FEAT-006, FEAT-009), одна отменённая пользователем функция (FEAT-005 → FEAT-013) и один тестовый REPORT #42. Частично реализованные и не прошедшие пользовательскую приёмку задачи остались открытыми. [Подробный аудит с обоснованием по каждому типу Issue](docs/ISSUE_AUDIT_2026-12-12.md). Никаких изменений кода приложения или Launcher при ревизии нет.

---

## NEXT PLANNED RELEASE — AI Race Engineer (ARE) 0.9.0

**Scope approved by user on 12 December 2026; planning only. No implementation started, no ARE 0.9.0 release published.**

The following **six features** are approved: [FEAT-012 #41](https://github.com/OldDubcev/AI-Race-Engineer/issues/41) full redesign and prominent Precision Monogram; [FEAT-014 #45](https://github.com/OldDubcev/AI-Race-Engineer/issues/45) compare two verified laps; [FEAT-015 #46](https://github.com/OldDubcev/AI-Race-Engineer/issues/46) lap pace and consistency; [FEAT-016 #47](https://github.com/OldDubcev/AI-Race-Engineer/issues/47) post-race debrief; [FEAT-017 #48](https://github.com/OldDubcev/AI-Race-Engineer/issues/48) tyre temperatures and wear; [FEAT-018 #49](https://github.com/OldDubcev/AI-Race-Engineer/issues/49) verified current session card. **NEW-05 interactive Replay event timeline and NEW-06 driver-results history are explicitly postponed**, as are local AI, voice and full Setup Laboratory.

**Planning documents:** [ARE 0.9.0 release tracker #50](https://github.com/OldDubcev/AI-Race-Engineer/issues/50) · [Approved release plan](docs/RELEASE_PLAN_ARE_V090.md) · [ROADMAP](ROADMAP.md). Architecture review [FEAT-011 #34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34) and safely removing Replay bookmark UI [FEAT-013 #44](https://github.com/OldDubcev/AI-Race-Engineer/issues/44) precede or accompany development, with existing Replay SQLite, profile data and ZIP compatibility preserved. Before UI implementation, user must approve side-by-side visual mockups.

**Обязательные накопленные исправления для ARE 0.9.0:** [BUG-012 #14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14) — всплывающие консольные окна; [BUG-016 #43](https://github.com/OldDubcev/AI-Race-Engineer/issues/43) — неконтекстное сообщение при отправке отчёта; [BUG-017 #37](https://github.com/OldDubcev/AI-Race-Engineer/issues/37) — иконки и Windows metadata; [BUG-018 #51](https://github.com/OldDubcev/AI-Race-Engineer/issues/51) — ярлык нового Launcher; видимый бренд в GUI FEAT-010 #30 / FEAT-012 #41; предотвращение возврата ошибки подписанной миграции Launcher BUG #39. Отдельно запланировано убрать закладки Replay FEAT-013 #44 без удаления данных. Каждую исправленную ошибку дополнительно подтвердить реальной Windows-приёмкой; release scope [здесь](docs/RELEASE_PLAN_ARE_V090.md). Binary EXE self-update FEAT-001 остаётся вне scope, если отдельно не согласован.

**Current production state (unchanged):** project delivery `2026.12.12.1`, **ARE 0.8.4**, **AI Race Launcher EXE 1.8.1**. User acceptance of ARE 0.8.4 recorded [23 PASS / 5 FAIL / 15 N/A](docs/ACCEPTANCE_V08_QOL_IDENTITY.md); previous lower-page acceptance descriptions are historical.

---

## HOTFIX — проектная поставка 2026.12.12.1 (Launcher 1.8.1)

**Три независимые версии:** поставка проекта `2026.12.12.1`, основное приложение **AI Race Engineer (ARE) 0.8.4** (не изменено), **AI Race Launcher 1.8.1** (новый Windows EXE).

- Исправление [BUG #39](https://github.com/OldDubcev/AI-Race-Engineer/issues/39): при запуске нового Launcher из новой папки установленный менеджер 1.7 не должен блокировать обновление; после согласия пользователя Launcher выполняет Ed25519-проверенную транзакционную миграцию к подписанному ARE v0.8.4, сохраняя Data и возможность отката.
- [BUG #37](https://github.com/OldDubcev/AI-Race-Engineer/issues/37): в бинарнике Windows указывается FileVersion 1.8.1.0, корректное описание **AI Race Launcher**; README в ZIP теперь различает версию лаунчера и приложения.
- **Важное ограничение:** подписанная UI-часть менеджера из v0.8.4 может отображать v1.8.0, хотя версия *бинарника Launcher* — v1.8.1. Не путать эти версии. Самообновление Launcher EXE (FEAT-001) пока не реализовано.
- Старый релиз ARE v0.8.4 не изменён. Сохраните старую папку лаунчера и резервную копию профиля; распакуйте новый Launcher 1.8.1 в отдельную папку.
- [Полное руководство по hotfix](docs/release-notes/delivery-2026.12.12.1.md). Реальная Windows/PS5 приёмка пока не подтверждена.

---

## AI Race Engineer v0.8.4 — ARE Quality of Life & Identity

**Published production release:** v0.8.4 with frozen Launcher v1.8.0. Linux/Windows CI and frozen Windows app/Launcher smoke passed. Real user acceptance on Windows 11 / PS5 is **not yet performed**. Last user-accepted version: **v0.8.3**.

- **Selected ARE Precision Monogram (Option B)** original vector branding, multi-size Windows icons for Race Control and Launcher, restrained visual polish with familiar tabs.
- Replay manual bookmarks with ZIP profile portability (v3 only when bookmarks exist), last completed lap facts, passive UDP quality indicator and session/circuit metadata when verified.
- Feedback: Snipping Tool image Ctrl+V with preview/local queue/private opt-in delivery, strict compact opt-in diagnostics (no SQLite or raw telemetry), and hidden gh.exe console windows.
- **Important upgrade instruction:** frozen **Launcher v1.8.0** is required; old 1.7.0 binary does **not** self-update. Download and unpack the full new Launcher Windows ZIP from the private GitHub v0.8.4 Release into a NEW folder. Existing Data stays in %LOCALAPPDATA%. Signed manager/app updates require explicit consent. Preserve v0.8.3 and backup your profile first.
- Frozen Launcher binary self-update (FEAT-001) remains an open separate feature; do not claim this capability in v0.8.4.
- Follow [release notes](docs/release-notes/v0.8.4.md), [release tracker #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31), and [Windows acceptance](docs/ACCEPTANCE_V08_QOL_IDENTITY.md). CI is not a substitute for real user PASS.

**Windows EXE metadata follow-up (post-v0.8.4):** The released Launcher 1.8.0 EXE does not populate File Description, File Version, Product Name or copyright in Windows Explorer properties. A proposed next-build fix adds native VERSIONINFO to Launcher and Race Control, with Windows CI assertions. This does **not** change the published v0.8.4 assets, the signing model or user data. The ARE icon is already requested from PyInstaller; Explorer's Python-looking icon needs a rebuilt-EXE check before attributing it to icon cache or packaging.

---

## CURRENT STATUS — 12 December 2026

**Latest published signed release: v0.8.4. Latest user-accepted release: v0.8.3 (v0.8.4 acceptance still UNTESTED).** Main Windows PC was accepted: v0.8.1 16/16, follow-up v0.8.1/v0.8.2 8/8 and v0.8.3 BUG-014 4/4. The feature-batched v0.8.4 release is **published**; real Windows/PS5 user acceptance is still pending.

User-approved new features FEAT-005…010: Replay bookmarks, last completed lap summary, UDP health, library cards, restrained UI polish, original logo/Windows icons. Open carried work: BUG-012 and FEAT-001/003/004. Every feature and defect is tracked through a GitHub Issue; [release tracker #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31) connects them. [Release plan](docs/RELEASE_PLAN_V08_QOL_IDENTITY.md), [combined Windows QA](docs/ACCEPTANCE_V08_QOL_IDENTITY.md), [branding brief](docs/BRAND_IDENTITY_BRIEF.md), [issue rules](docs/ISSUE_TRACKING_POLICY.md).

**Note:** older sections of README below include historical release-candidate statuses and are preserved as development history; they do not supersede this current summary. No routine single-defect release tags.

---
## v0.8.3 (published, user acceptance 4/4 PASS) — BUG-014 Ctrl+A Select All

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
- **Historical v1.0 vision (pre-G1–G5):** local race engineer with personal memory, Russian voice, weekend support, strategy and coaching. Superseded as a release-status statement by the [current G roadmap](docs/ARE_V1_DEVELOPMENT_ROADMAP_G.md); one-way Russian radio shipped in 0.9.3. Scope and cost of additional features require separate owner decisions.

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


### 0.9.0: отдельный упаковщик кандидата (не релиз)

Добавлен `ci/build_windows_candidate_090.py`: **только неподписанная Windows onedir-сборка**, отдельная от G3 QA и от стабильной 0.8.4. Пока `app/version.json` содержит 0.8.4, сборка намеренно блокируется до подготовки проверенного 0.9.x-манифеста. Упаковщик не публикует релизы, не устанавливает обновления и не изменяет Launcher. Нужны CI, Windows smoke и отдельное разрешение на выпуск.


### Черновой манифест 0.9.0 (без выпуска)

`python ci/stage_candidate_manifest_090.py` формирует **неподписанный** `out/windows-090-candidate/candidate-version.json`, проверяя SHA-256 исходных файлов 0.8.4 и добавляя контрольные суммы новых модулей. `app/version.json` 0.8.4 не изменяется. Windows-упаковщик теперь формирует отдельную копию `candidate-metadata/version.json` и включает её в неподписанный onedir EXE вместо старого `app/version.json`. Это **не** изменяет подписанные исходники 0.8.4. До Windows frozen smoke, проверки Launcher и отдельного утверждения релиз заблокирован.


Для отдельной проверки настоящего неподписанного EXE предусмотрен workflow `.github/workflows/are-090-candidate-smoke.yml`: Windows PyInstaller onedir + `--healthcheck` с таймаутом 40 секунд и проверкой отсутствия записи в пользовательские Data. Это не проверка LIVE-потока или полноценной установки Launcher; релиз остаётся заблокирован.

Дополнительно frozen smoke запускает `--probe-imports`: проверяет импорт Tkinter, Pillow, протокола LIVE и записи гонки без открытия окна, UDP-сокета или создания каталогов Data. Полноценный UI smoke и испытание записи гонки остаются отдельными воротами качества.

Третий уровень frozen smoke (`--probe-ui`) создаёт скрытый Tk-корень, монтирует AppShell090, проверяет наличие отдельных LIVE RACE и Overview и уничтожает окно. Он не открывает профили, не запускает UDP и не подтверждает функциональную готовность гонки.

Четвёртый уровень frozen smoke (`--probe-profiles`) создаёт реестр ProfileStore исключительно в изолированном Data кандидата 0.9.0 и проверяет отсутствие записи в старый Data 0.8.4. Тест не создаёт пользовательский профиль и не запускает модальное окно выбора.

Пятый уровень frozen smoke (`--probe-startup-imports`) проверяет реальные импорты окна выбора профиля и интегрированного хоста после перенаправления LOCALAPPDATA в отдельную область 0.9; запуск UI/UDP при этом не производится.

Шестой уровень frozen smoke (`--probe-host`) создаёт только тестовый профиль в изолированной области кандидата, монтирует настоящий G1IntegratedHost090 с LIVE RACE без UDP, проверяет начальное состояние и закрывает все ресурсы. Проверка не заменяет ручной PS5 QA.

Для проверки LIVE без PS5 добавлены интеграционные тесты UDP loopback (`tests/test_090_udp_loopback_integration.py`): локальный отправитель генерирует структурно корректный пакет телеметрии F1 25 2026, проверяются отбрасывание повреждённых пакетов, реальный приём, скорость на LIVE, эксклюзивное владение приёмником и безопасный перезапуск. Синтетические пакеты используются только в CI-тестах, не подменяют реальную телеметрию в пользовательском интерфейсе.

Интеграционный тест `tests/test_090_simulated_race_recording.py` моделирует окончание гонки F1 25 без PS5: сессия Race, LIVE snapshot, SEND, CHQF и Final Classification. Он проверяет, что незавершённая запись остаётся в `.pending`, а только подтверждённый финиш переносит SQLite в профильную библиотеку Replay и регистрирует владельца. Это тестовый сценарий, не замена QA на реальной консоли.

Интеграционный тест `tests/test_090_simulated_race_recording.py` без PS5 проверяет запись синтетических F1 25 пакетов в реальный SQLite Archive: событие SEND не публикует незавершённую гонку, только совокупность SEND, CHQF и FinalClassification переносит файл из `.pending` в библиотеку профиля, где он читается Replay. На Windows тест явно закрывает SQLite readers перед удалением временного каталога.


### ARE 0.9 · UDP → Replay Studio integration QA (unreleased)

`tests/test_090_udp_to_replay_studio_integration.py` exercises a localhost F1 25 UDP race without a PS5: the single `ProductionLive090` receiver writes a profile-owned `.pending` SQLite, verifies a LIVE telemetry snapshot and the CHQF/SEND/FinalClassification terminal evidence, promotes the completed archive into the profile Replay library, then opens it through the real `ReplayAccessGuard` and `CleanReplayTransport090` background worker and seeks in game time. It checks profile ownership and SQLite snapshots; it does not claim to validate Tk rendering or real-console terminal-event fidelity. Production v0.8.4 remains unchanged.


### ARE 0.9 Windows candidate: manual QA package (not a release)

After the **ARE 0.9 Candidate Frozen Smoke** workflow succeeds, download its
`AI-Race-Engineer-0.9.0-Windows-Candidate-Unsigned` artifact from the GitHub
Actions run, extract the entire ZIP into a separate directory, and run
`AI Race Engineer 0.9 Candidate.exe` inside the extracted folder. Keep the
`_internal` directory beside the EXE; this is a portable PyInstaller
**onedir** build, **not an installer**, and is **unsigned**. Do not overwrite
the installed v0.8.4 app or point the Launcher at this executable. Windows
may warn about an unsigned binary; only run a package downloaded from the
expected repository Actions run.

The candidate stores its own profiles and recordings under
`%LOCALAPPDATA%\\AI Race Engineer 0.9\\AI Race Engineer\\Data`, separately
from v0.8.4. No automatic migration occurs. The frozen smoke verifies
startup, imports, UI navigation, isolated profiles, and offline host
initialization. It **does not** prove a real F1 25 race emits the terminal
packets needed to publish a recording from `.pending`; that remains a
manual release-blocking QA case. Test LIVE RACE, complete a race through the
results screen, verify a completed Replay recording, and reopen it. Do not
publish v0.9.0 until that real-console check passes.


### ARE 0.9 Launcher source-update integration (unreleased, 2026-12-15)

The existing signed `app.areupdate` delivery path installs source modules,
not the tested standalone Candidate EXE. Candidate-only Launcher changes now
select `production_bootstrap_090.py` as the entrypoint for 0.9.x source
installations in both `client/manager.py` and `client/update_worker.py`;
0.8.x continues using `race.py`. This is a **partial integration**, not a
release: the signed 0.9 manifest, frozen Launcher `--run-version` behavior,
data isolation, installation/rollback on Windows, and feedback/profile
acceptance remain unverified. The fail-closed signing guard remains active.
See `docs/ARE_090_LAUNCHER_RELEASE_COMPATIBILITY.md` and the real PS5
acceptance record. No 0.9 tag or public release has been created.

The 0.9 frozen Launcher host dispatch now has a regression test (`tests/test_090_launcher_host_versioned_entry.py`) exercising a verified versioned source entrypoint and sibling module imports. This does not replace signed-package installation and rollback acceptance.

The disposable 0.9 Launcher source-install/rollback regression (`tests/test_090_launcher_install_rollback.py`) verifies versioned staging, entrypoint integrity, one-time rollback to 0.8.4, and byte-preservation of race data. It uses an already-verified-file test double; it does **not** prove real release signing, GitHub download, or an installed Windows Launcher end-to-end update.

The signed-update test (`tests/test_090_signed_update_rollback.py`) builds a **test-key Ed25519-signed** v2 source bundle, validates its signature and hashes with the real verifier, stages it using the updater and rolls back in a disposable directory, checking preserved user data. This is not a production-key signature, full 0.9 source manifest, installed Launcher GUI acceptance, or public release.

For release engineering, `ci/stage_release_manifest_090.py` now inventories all allowed app source modules and assets, checks the unmodified 0.8.4 hashes and v2 bundle limits, and writes only a **review-only** 0.9 manifest under `out/release-090-review/`. It does not modify `app/version.json`, bypass `ci/guard_090_release.py`, sign, or publish a release. See `tests/test_090_release_source_inventory.py`.

Launcher compatibility fix: when the frozen Launcher runs the signed 0.9 source bootstrap, version metadata is read from the verified `versions/<key>` directory rather than the Launcher's unrelated PyInstaller `_MEIPASS`. The standalone frozen candidate continues to use `_MEIPASS`. Regression: `tests/test_090_bootstrap_launcher_root.py`.

The Ed25519 test-key signed 0.9 update regression now packages the **actual** review-inventoried 0.9 application modules rather than a stub bootstrap. It verifies the real signed v2 bundle, stages it with the production updater, executes the installed bootstrap `--healthcheck`, rolls back, and checks preservation of existing recordings. Production signing, frozen Launcher GUI startup and Windows install acceptance remain separate release requirements.

Frozen Launcher packaging now explicitly collects the 0.9 production source application's dynamic imports (host, LIVE, recording, Replay UI and Pillow/Tk adapter). PyInstaller cannot infer modules introduced later by a signed source update. `tests/test_090_launcher_frozen_imports.py` guards this list; a rebuilt Launcher and real Windows end-to-end acceptance are still required before production release.
