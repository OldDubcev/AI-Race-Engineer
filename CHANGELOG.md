## v0.8.4 — active development branch (NOT RELEASED)

User-approved visual concept: **Option B — Precision Monogram, ARE**. Original source design is brand/are-monogram.svg. A pure-Python Windows ICO/PNG generator is in ci/generate_brand_assets.py and both frozen builders are configured to embed the icon. No claim of verified Windows Explorer appearance yet.

**New in draft branch, not user accepted:**
- FEAT-005 Replay bookmarks: sidecar-based create, seek, delete with no original SQLite edits. Profile ZIP portability and rename UI pending.
- FEAT-006 factual last completed lap: observed lap time and compound only; no invented fuel/wear/ERS. Precomputed Replay prefix index; incremental LIVE.
- FEAT-007 passive UDP freshness/rate from current validated packets; replay override.
- FEAT-008 selected-recording details: file date, frames, current recorded lap. Session type/circuit explicitly unknown until source metadata is confirmed.
- FEAT-009 gentle graphite/icy-blue theme, ARE title on existing Race Control shell.
- BUG-012 hidden GitHub CLI child console fix and initial FEAT-004 allowlisted diagnostic preview continue in this branch.

**Unresolved shipping gates:** FEAT-003 screenshot clipboard+private upload, FEAT-004 event diagnostics, FEAT-005 transfer, FEAT-001 frozen launcher binary upgrade or explicitly approved manual transition, Windows LIVE/Replay acceptance and signed release CI. Latest public-for-user private GitHub tag remains v0.8.3. Branch and draft PR are NOT a release.

Tracking: [release Issue #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31), [WIP PR #22](https://github.com/OldDubcev/AI-Race-Engineer/pull/22), [CI review PR #32](https://github.com/OldDubcev/AI-Race-Engineer/pull/32). The design mockups do not authorize voice, strategy predictor or re-layout.

---

## Next grouped v0.8.x release — development candidate, NOT RELEASED

- BUG-012: prevent gh.exe console flashes during Windows update checks and report submission via explicit process creation flags. UI check already reports update state.
- FEAT-004 phase 1: strictly allowlisted, size-bounded diagnostic context preview; user can uncheck inclusion before local save and confirmed private Issue submission. No database scans or raw telemetry.
- Tests for Windows hidden child console, allowlisted diagnostics, no opt-in behavior and report persistence. FEAT-003 screenshots and complete diagnostic event logger remain in progress.
- Release only with meaningful new functionality and a combined QA checklist, not one trivial BUG per version. Current branch deliberately not merged to main or signed-released.

## v0.8.3 — BUG-014 Ctrl+A selection hotfix (released; user acceptance pending)

- BUG-014: Ctrl+A selects all existing text in all report fields, with both Russian and English keyboard layouts. Right-click “Выделить всё” shares the same behavior; disabled fields remain protected.
- Previously accepted BUG-013 Ctrl+V/Shift+Insert and saved REPORT queue are unchanged. Added headless Entry/Text behavioral regression tests.
- Windows acceptance baseline retained: v0.8.1 cumulative 16/16, follow-up 8/8 PASS. No checked item failed; remaining base scope not silently assumed completed.
- BUG-012 still open; FEAT-003 screenshot paste and FEAT-004 lightweight diagnostics still planned.

## v0.8.1 acceptance update — 11/16 (documentation, no new binary)

- Main Windows PC: user completed **11 PASS, 0 FAIL, 5 untested**. Local REPORT receipt, queue after restart, explicit consent, private GitHub Issue and duplicate prevention now confirmed. [Issue #17](https://github.com/OldDubcev/AI-Race-Engineer/issues/17) closed as a test; no BUG-NNN assigned.
- FEAT-004 ([Issue #19](https://github.com/OldDubcev/AI-Race-Engineer/issues/19)): proposed opt-in diagnostic bundle with preview, safe-size log excerpts, Replay/UDP context, redaction and individual authorization for personal UUID/SQLite/raw telemetry. **Not implemented**.
- BUG-012 still open, BUG-013 patch v0.8.2 pending physical Windows validation. Earlier PASS results retained.

## v0.8.2 — BUG-013 clipboard text paste hotfix (candidate; not released)

- BUG-013: текст из буфера обмена Windows вставляется в три текстовых поля формы баг-репорта через Ctrl+V независимо от английской/русской раскладки; добавлены Shift+Insert и контекстное меню «Вставить».
- Замена выделенного фрагмента, сохранение многострочного текста и запрет изменений после сохранения отчёта. Пустой буфер не вызывает ошибки.
- FEAT-003 — вставка изображений из «Ножниц» по Ctrl+V — **отдельная ещё не реализованная функция**. Этот патч исправляет только вставку обычного текста.
- BUG-012 (мигающее консольное окно GitHub CLI) остаётся открытым. Ранее принятые v0.8.1 (7 PASS, 9 не проверено) не пересматриваются; Windows-приёмка BUG-013 впереди.

## v0.8.1 — Windows main-PC acceptance addendum (no new software release)

- User confirmed first Launcher + Race Control start on main PC, imported personal profile with matching title, pilot, engineer, UUID and recordings; Replay and offline launch work. Detailed checklist **7/16 PASS, 9 not tested, 0 failed**.
- **BUG-012** ([Issue #14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14)): transient GitHub CLI console windows appear during automatic Launcher update checks. Open, **not fixed**; visible nonblocking update state and suppressing child console are acceptance requirements.
- **FEAT-003** ([Issue #15](https://github.com/OldDubcev/AI-Race-Engineer/issues/15)): optional screenshot attachment with preview and explicit consent; pending secure design, not available in v0.8.1.
- Previously accepted v0.7.3 11/11 and v0.7.4 6/6 remain unchanged. Single-version history on new PC is expected; history/rollback not tested.

## v0.8.1 Launcher v1.7.0 — signed source and Windows Launcher released; user acceptance pending

- Implemented independent Windows frozen Launcher.exe with embedded Python runtime and signed-release bootstrap; starts saved archived versions through verified source folders. Existing launcher manager.py and update_worker.py are refreshed through Ed25519-signed source bundles, independently displayed as Launcher v1.7.0.
- On startup checks GitHub releases asynchronously. No auto-install without confirmation and no required network for installed local profiles/replays.
- Main Race Control «Сообщить об ошибке»: offline REPORT receipt queue, retry of pending reports, opt-in private GitHub Issues, no automatic telemetry or SQLite attachment. Official BUG-NNN assigned centrally at triage.
- Host binary itself remains a fixed bootstrap until separately signed binary-runtime updater is implemented during 0.8.x. Private GitHub requires one-time GH CLI authentication.
- Windows frozen launcher smoke, archived app runner and signed manager healthchecks added to CI. Real main-PC acceptance still pending. Candidate remains unreleased until QA gates.

## v0.8.1 — Launcher/BUG pipeline foundation (released, Windows acceptance pending)

- FEAT-001: existing Version Manager branded as Launcher and checks signed updates asynchronously on start (approval remains required); offline check errors do not block access to local sessions and old versions.
- FEAT-002: «Сообщить об ошибке» in Race Control: local REPORT receipts, user-confirmed private GitHub Issues submission, with no automatic personal attachments, plus tests.
- BUG-007–011 registered retroactively from real v0.7.x Windows acceptance; historical BUG-003–006 preserved, BUG-001/002 not fabricated.
- Frozen standalone launcher, historical frozen runner, updater for launcher binary and cross-PC migration acceptance **not yet completed**. Keep candidate unmerged until these safety gates.

## v0.8.0 — Race Control & Windows portable EXE (released; user acceptance pending)

- Race Control dashboard: visible LIVE UDP / Replay source and refreshed main telemetry header, without altering calculations or recording ownership.
- Windows PyInstaller onedir GUI EXE without Python/BAT/CMD; CI healthcheck before UI initialization; separate portable ZIP and SHA-256 release attachments.
- Existing signed Version Manager bundle remains unchanged. EXE has no Authenticode signature, installer, desktop shortcut or EXE auto-update yet.
- User acceptance required on the main Windows PC with profile ZIP transfer; no existing pilot recordings embedded in EXE.
- v0.7.4 accepted 6/6; 760 MB export in 30 sec. v0.7.3 accepted 11/11.

## v0.7.4 — Replay export selection and responsive archive completion (signed release published; Windows user acceptance pending)

- Кнопка «Экспорт выбранной гонки ZIP» работает с выбранным в Replay файлом без предварительного «Смотреть гонку»; выключается, если выбор отсутствует. Проверка владельца Legacy сохранена.
- Открытие окна управления профилями ставит Replay на паузу, чтобы анализ и отрисовка не конкурировали с тяжёлым экспортом.
- ZIP-экспорт Replay теперь атомарный: сначала временный файл, затем замена назначения; ошибки не оставляют полуготовый архив.
- Сжатие больших SQLite в личном ZIP и ZIP Replay идёт порциями по 8 МиБ с реальными промежуточными показаниями в МиБ (без фиктивных процентов).
- SQLite online backup обрабатывается порциями с ограничением времени 120 секунд; при бесконечной конкуренции с активной записью экспорт выдаёт предупреждение, исходники не перезаписываются.
- Формат are-profile-v2, владение гонками, UUID, AI-память и настройки инженера не изменились; v0.7.3 прошла пользовательские 11/11, проверка v0.7.4 ещё требуется.

## v0.7.3 — Profile title & unified Replay loading (signed release published)

- Название профиля отдельно от имени пилота: например, профиль «TOP F1 Career», пилот «Никита», инженер «Владимир». UUID и владение гонками не меняются.
- Новая опциональная таблица `profile_titles` с откатобезопасным ON DELETE CASCADE; для существующих профилей название по умолчанию совпадает с именем пилота до ручного редактирования.
- Новый формат экспорта `are-profile-v2` включает независимое название профиля; импорт поддерживает также `are-profile-v1` из предыдущих версий.
- Копии получают уникальные **названия профилей**, оставляя имя человека неизменным.
- Загрузка «Смотреть гонку», экспорт отдельного Replay ZIP, импорт и экспорт Legacy используют общий отзывчивый диалог выполнения с честными этапами без фиктивного процента. Прямые Tk-вызовы из рабочих потоков отсутствуют.
- Экспорт содержит известные записи и настройки текущего профиля. **История инженерных советов, долговременная память и накопленное обучение пока не реализованы и не включаются в архив**.
- GitHub Actions Windows/Linux и проверка подписанного пакета прошли; реальная приёмка на ноутбуке ещё не выполнена.

## v0.7.2 — Transfer UX, identity clarity (signed release published)

- Экспорт и импорт SQLite ZIP выполняются в рабочем потоке, окно Tkinter остаётся отзывчивым; отображаются реальные этапы работы (копирование, SHA-256, упаковка/распаковка), индикатор неопределённой длительности не обещает фиктивный процент.
- Уровень сжатия ZIP изменён с 4 на 1 для потенциального ускорения сжатия; компромисс — возможное увеличение размера ZIP. Реальную скорость на 700 МБ пользовательской записи ещё нужно измерить.
- Новые копии автоматически получают уникальные имена «Никита (копия)», «Никита (копия 2)» и отдельные UUID. Ранее созданные профили не переименовываются автоматически.
- В гараже отображаются даты создания, последнего изменения, импорта и короткий UUID; для копии сохраняется дата создания исходного профиля. Старые записи получают корректные значения по умолчанию.
- Пилота и инженера теперь можно переименовать атомарно, без изменения UUID и без переписывания записей.
- Метаданные добавлены отдельной таблицей в SQLite schema 1; восстановление удалённого профиля сохраняет их. Совместимость со старыми ZIP сохранена, личная телеметрия не загружается в GitHub.
- Регрессионные тесты на Windows и Linux прошли, подписанный GitHub Release опубликован. Реальная пользовательская Windows-приёмка ещё не завершена.

# Changelog — AI Race Engineer

## v0.7.1 — Profile transfer controls (candidate; not released)

- В окне «Ваш гараж / Профили» рядом размещены «Экспорт выбранного профиля ZIP» и «Импорт профиля ZIP»; экспорт действует на явно выбранного пилота.
- Из Replay убраны дублирующие кнопки переноса полного профиля. Управление закреплением Legacy и отдельными архивами Legacy остаётся там же.
- Формат ZIP, UUID-политики, SQLite, UDP и расчёты стратегии не менялись.
- Статус: реализация в рабочей ветке; Windows-приёмка и подписанный релиз ещё не выполнены.

## v0.7.0 — Profile Data & Migration

- **Legacy ownership**: пользователь явно закрепляет Бахрейн/Антонелли и другие старые SQLite за выбранным `profile_id`; пути и байты файлов не меняются. Запись можно открепить.
- **Личный Replay**: собственные записи и назначенные Legacy отображаются вместе. Непривязанные открываются по требованию; чужие назначенные файлы закрыты для выбранного профиля.
- **Восстановление**: удалённый профиль резервирует свои Legacy-записи; восстановление возвращает те же UUID, инженера и ссылки на файлы. Устаревший v0.6.1 не сможет восстановить новый tombstone формата 2.
- **Перенос между компьютерами**: ZIP с настроенным инженером, историей, снимками SQLite через online backup и SHA-256; проверка целостности и строгих имён. Импорт в новый профиль с прежним UUID, в новую копию или объединением строго того же UUID.
- Не перезаписываем существующие SQLite, импортируем во временную папку с откатом при обычной ошибке; при сбое питания допускаются неиндексированные файлы, без удаления старых данных.
- Подпись пакета обновления Ed25519 v2 и общий `data_schema=1` сохранены. В ZIP профиля **нет шифрования и криптографической подписи**.
- Существующие стратегии, UDP, вычисления и Flashback не изменены. Game Context/Setup Lab/LLM/Voice и редизайн внутренних LIVE-панелей остаются в Roadmap.


## v0.6.1 — Profile Management & UX
- Пилота можно удалить из активного списка только после ручного ввода **точного имени** в отдельном предупреждающем окне.
- Удаление обратимо: остаются UUID пилота/инженера, параметры, ссылки на сессии и все исходные SQLite. Есть UI «Восстановить удалённые».
- Инженер, который сейчас используется открытым окном гонки, защищён от удаления до следующего запуска.
- Выбор «Спокойный / Живой / Эмоциональный» теперь сопровождается ясным описанием и примером будущей реплики. Это ПОКА preview, не голосовой/AI-движок.
- Профильная SQLite user_version=1, общий data_schema=1, стратегии/UDP/Legacy/подписанный обновлятор не меняются.
- Полный экспорт профиля и перенос Legacy остаются v0.7.0.


## v0.6.0 — Profile Identity & Design Foundation
- Личные офлайн-профили и инженеры: UUID отдельно от отображаемых имён, стиль/язык, независимые настройки, новый мастер первого запуска.
- Новые гонки записываются только в профиль выбранного человека, владельца нельзя менять в процессе записи; сессии регистрируются в отдельном SQLite-реестре.
- Replay показывает личные записи и старые «НЕ ПРИВЯЗАНО» в отдельных понятных категориях; Бахрейн и Антонелли не назначены автоматически и исходные SQLite не меняются.
- Динамическое имя инженера в рекомендациях вместо хардкода «Владимир».
- Единый премиальный тёмный визуальный каркас с панелью профиля/инженера и общими стилями. Содержимое LIVE, пелотона, аналитики и Replay будет переработано на следующих этапах.
- Стратегия и UDP-протокол прежние. Регламент/карьера/R&D, память/голос, экспорт/импорт целого профиля пока не реализованы.
- Протокол подписи обновлений v2, минимальный Version Manager 1.6, data_schema=1. Никаких деструктивных миграций старых записей.


## v0.5.2 — Update Compatibility Bridge
- Обновление от v0.5.1 выпускается в прежнем подписанном формате v1 и принимается установленным Version Manager 1.5.1.
- Новый Version Manager 1.6 проверяет подписанные пакеты v1 и v2. V2 позволяет доставлять дополнительные Python/UI-модули и ограниченные статические ресурсы с контрольными суммами, проверкой имён, структуры ZIP и минимальной версии менеджера.
- Установщик и менеджер умеют хранить вложенные пути модульных файлов; все версии сохраняются для отката.
- Изменение схемы данных запрещено до появления отдельной проверенной миграции.
- **Профили, пользовательская память, обновлённый UI и новый декодер здесь не реализованы.** Данные телеметрии не меняются.


## v0.5.1 — Participant Name Persistence
- BUG-005: исправлена потеря имён в пелотоне после сходов. Пакеты Participants могут содержать меньше записей, чем в начале гонки; ранее известные индексы сохраняются для LIVE.
- В Replay на каждой сохранённой точке восстанавливается справочник имён по оставшимся после Flashback кадрам; перемотка не приводит к исчезновению пилотов.
- Исправление универсальное: никакого жёстко заданного VERSTAPPEN или индекса 21, история гонок не меняется.
- Регрессия на оригинальном Бахрейне: 2 889 чистых кадров; имена полные на 17-м, 27-м круге и в финале. Добавлено семь синтетических тестов.
- BUG-006: Replay и библиотека записей явно закрывают SQLite-соединения, предотвращая блокировку файлов на Windows.
- Схема пользовательских данных, Strategy Intelligence и менеджер версий не изменены.


## v0.5.0 — Strategy Intelligence: confidence & clean laps
- Полные круги разделены для расчёта расхода топлива и износа шин текущего комплекта; смена на тот же состав распознаётся по возрасту и падению износа.
- Отбрасываются некорректные интервалы, пропуски кругов, зафиксированные нейтрализации и отменённая Flashback-история.
- Топливный прогноз учитывает пройденную часть круга; после подтверждённого пересечения финиша показывает фактический остаток, без ошибочного дополнительного круга.
- Прозрачная оценка достоверности, осторожные текстовые рекомендации Владимира и явная пометка, что 60% износа — условный ориентир, **не окно пит-стопа**.
- Регрессионный прогон локальных записей: Антонелли 388 чистых кадров; Бахрейн 2889 чистых кадров; 13 синтетических тестов. Исходные записи на GitHub не загружены.
- Известные ограничения: модель пит-стопов и потери времени, полноценная классификация SC/VSC, голос и память ещё не реализованы.


## v0.4.3 — Windows Updater Recovery
- BUG-003: метаданные версий всегда декодируются как UTF-8, независимо от системной кодировки Windows.
- BUG-004: отменяется запланированный callback Tkinter перед закрытием менеджера и запуска установщика.
- Version Manager 1.5.1; регрессионные тесты на Windows и Linux.
- Изменения стратегии и пользовательской телеметрии отсутствуют.
- Для обновления с v0.4.1 (менеджер 1.5) при возникновении charmap требуется однократный запуск с PYTHONUTF8=1.

## v0.4.2 — Version Label Fix
- Исправлена ошибка отображения версии в заголовке окна и шапке Race Control.
- Теперь номер считывается из `version.json`, а не прописывается вручную.
- В Version Manager все новые версии отображаются в формате `v0.4.2`.
- Телеметрия, Replay и стратегии не изменены; запись пользователя не затрагивается.

Данные основаны на ранее согласованных выпусках; не являются подтверждением публикации релизов GitHub.

## v0.4.0 — Race Replay & Strategy Evolution
- Кнопка просмотра Replay в одно действие, общая панель на вкладках, пауза, перемотка и скорости.
- Упрощённое отображение исторических сборок в Version Manager 1.3.
- Коррекция исключения кругов из расчёта расхода топлива при смене шин.
- Пользовательская приёмка Windows 11: **7/7 пунктов**.
- Известные ограничения: интерактивная шкала событий, полноценные карточки гонок, Pit Window, полный SC/VSC-анализ и полная проверка Бахрейна не завершены.

## v0.3.3 — Acceptance Build 4 (отображаемый номер)
- Version Manager 1.2: release history и паспорт обновления.
- Дополнительная фильтрация данных для Strategy Intelligence.
- Пользовательская приёмка: **5/5**.

## v0.3.2 — Acceptance Build 3 (отображаемый номер)
- Version Manager 1.1, диагностика, журнал операций, восстановление ярлыка.
- Исправление восстановления имени пилота из истории записи.
- Пользовательская приёмка: **8/8**.

## v0.3.1 — Acceptance Build 2 (отображаемый номер)
- Тестовое обновление системы установки и отката.

## v0.3.0 — Acceptance Build 1 (отображаемый номер)
- Ранний Strategy Intelligence, библиотека и Replay.

> Идентификаторы Acceptance Build сохранены отдельно от отображаемых SemVer. Историю следует уточнять по исходным артефактам, а не переименовывать файлы задним числом.
