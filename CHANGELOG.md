# Changelog — published releases

## ARE 0.9.4 — published 26.12.2026

- SETUP LAB Foundation: 20 settings, setup identity and session-local numbering, standard/sprint weekend context, Parc Fermé, history and value comparison. Smooth rendering and minutes:seconds display; no internal IDs or observation counts in the comparison picker. [Full notes](docs/release-notes/v0.9.4.md).
- Owner QA-01–10 PASS; signed install/rollback and publication [PASS](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/51950340356). Launcher 2.0.1 and approved Ruslan Voice Engine 1.0.0 unchanged. Recommendations and A/B are planned for 0.9.5.

## ARE 0.9.3 — published 22.12.2026

- Intelligent LIVE radio, Ruslan 1.0.0 offline TTS component, contextual ERS tactics, rewind detection and stale-message expiry, completed-session radio journal. [Full notes](docs/release-notes/v0.9.3.md).
- Launcher 2.0.1 unchanged; signed install/rollback and publication passed, real-race voice feedback pending.

## ARE 0.9.2 — published 21.12.2026

- LIVE ANALYTICS first release. [Full notes](docs/release-notes/v0.9.2.md).

## ARE 0.9.1 — published

- Replay stability and verified event/participant fixes, data-root and profile improvements. [Full notes](docs/release-notes/v0.9.1.md).

## Launcher 2.0.1 / 2.0.0 — published

- [2.0.1 notes](docs/release-notes/launcher-v2.0.1.md) · [2.0.0 notes](docs/release-notes/launcher-v2.0.0.md).

---

## Historical development entries

These entries preserve candidate and QA history; older status labels are snapshots, not the current release state.

## ARE 0.9.1 — unreleased

- Replay Studio labels OVTK entries as overtake messages. On the Bahrain recording, 938 of 990 messages had a nearby position reversal in LapData, and the winner and both retirements matched the final classification.
- The unsigned Windows QA build can be built with version 0.9.1 and keeps its test profiles and recordings in a dedicated local directory.
- Replay Studio lists pit stops corroborated by the F1 2026 LapData counter, pit status and stop timer in a race. A dedicated journal filter supports seeking to the first verified packet for each stop. A counter jump across discarded Flashback history does not create a marker.
- Replay Studio deduplicates messages using the session, overall frame, game time, event code and code-specific UDP payload. Unused bytes in the event packet no longer create extra journal entries. Different frames and different event payloads remain distinct.
- Regression tests cover repeated overtakes and chequered flags, distinct participants and frames, and preservation of speed-trap diagnostic messages. Windows acceptance with the real Bahrain recording remains open in [#93](https://github.com/OldDubcev/AI-Race-Engineer/issues/93).

---

## Launcher 2.0 — development candidate (NOT RELEASED)

- Fixed-width centred window with automatic height adjustment for the tools drawer. Manual resizing and maximisation are disabled.

- Single native window header, panoramic PNG, high-resolution logo and complete status icons. The layout caps scaling and keeps all eight tools collapsed by default.
- Unified app + binary version-check control with independent nonblocking statuses, desktop launch and secondary diagnostic/archive tools.
- Signed manager remains untouched: existing app installation and Ed25519 binary update mechanisms are reused. No live user Data, profile or recordings changes.
- Local frozen UI probe passed. Owner visual review, signed app recheck, production release and real 1.8.4→2.0 updater acceptance are pending.

---
## Launcher 1.8.4 — published 17 December 2026

- Fix the **actual 1.8.3 packaging error**: PyInstaller `--add-data <file>;bootstrap/launcher-183.json` created a nested folder rather than the expected runtime file. Frozen 1.8.3 identity lookup failed, disabling host UI decoration and Launcher self-update checks while EXE FileVersion was correct.
- Embed `launcher-184.json` at exact frozen `_MEIPASS/bootstrap/launcher-184.json` and require a real Windows frozen EXE identity and Tk widget probe before signing a new immutable v1.8.4 release. Never modify 1.8.3 Release or signed ARE v0.9.0.
- User must extract the full new Windows ZIP once: the 1.8.3 self-updater was not activated. Unit tests reproduce the missing-identity failure and verify the new UI logic.

---

## Launcher 1.8.3 — published 16 December 2026

- **Official immutable release:** [launcher-v1.8.3](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v1.8.3) with full Windows onedir ZIP, SHA-256 and Ed25519-signed `launcher-release.json`. GitHub Actions frozen build, actual signed ARE 0.9.0 compatibility, signature and release publisher gates all PASS.
- Frozen host checks public GitHub Launcher releases at startup and provides a **manual “Проверить обновления Launcher” button** on the existing manager screen, without modifying signed ARE manager.py on disk.
- Display Launcher EXE v1.8.3 instead of historical manager source v1.8.0, remove version suffix from window title.
- Retain current and most recent previous **managed** launcher runtime only; prune older signed/healthchecked folders after main window launches. Preserve external/manual installs and user Data; retry locked cleanup next time.
- 1.8.2 → 1.8.3 requires one initial manual full ZIP extraction. Never overwrite previously published 1.8.2 or signed ARE v0.9.0.
- Real customer Windows acceptance of new manual update control and future 1.8.3→2.0 in-place/self-update still pending. Full 2.0 redesign tracked separately in #127.

---

## Planned 0.9.1 Launcher maintenance — native EXE version label (BUGARE-0125; unreleased)

- Removed the Launcher number from the window title; keeps the stable title `AI Race Engineer — Launcher`.
- Launcher subtitle now reads the **running frozen Windows EXE** numeric VERSIONINFO. Signed manager source version `1.8.0` remains intact for bootstrap/legacy compatibility and is no longer misrepresented as binary version.
- Explicit development / unknown-version labels replace stale or guessed numbers if no native EXE version resource is available. App version remains independently derived from active installation.
- Added mocked Windows version-resource and UI-contract tests. Existing Launcher 1.8.2 binary, Ed25519 signing, update protocol and user Data were not changed. CI and real Windows acceptance remain required before release and issue closure.

---

## Planned Launcher maintenance — hidden child processes (#14; unreleased)

- Child subprocesses for version launch, independent updater, manager healthcheck and GUI relaunch now suppress Windows console flashes with CREATE_NO_WINDOW; on other platforms process flags remain zero.
- Existing gh.exe and PowerShell protections remain; real source of historical intermittent startup flash has not yet been confirmed on an installed Launcher. [QA scope](docs/ARE_091_LAUNCHER_CONSOLE_WORKERS.md).
- No existing Launcher 1.8.2 EXE, signed app version or user Data was modified.

---

## Planned Launcher maintenance — same-version signed legacy manager repair (#39; unreleased)

- Fixed existing frozen Launcher host legacy repair attempting `v0.8.4` app update even when installed app was already 0.8.4 or newer (normal updater correctly rejects same-version or downgrade).
- Signed same-version manager-only repair now leaves app key, user Data and recordings unchanged, with exclusive lock, backups, rollback on healthcheck failure and strict Ed25519 verification.
- Tests cover signed fixture, bad signature, rollback, old-app upgrade and new-app no-downgrade. See [details](docs/ARE_091_LAUNCHER_LEGACY_REPAIR.md).
- No published Launcher binary or ARE 0.9.1 release.

---


## Planned Launcher maintenance for ARE 0.9.1 — BUGARE #14/#37/#39/#51 (unreleased)

- Improved **desktop shortcut repair**: current frozen launcher EXE target, explicit Windows `.lnk` icon resource, working directory, saved-target verification and hidden PowerShell process (CREATE_NO_WINDOW). Does not silently rewrite existing shortcuts or touch profiles.
- Verified existing gh update subprocess already passes CREATE_NO_WINDOW; this patch does **not** claim to solve all startup console flashes without Windows process tracing. Existing frozen EXE branding already passes VERSIONINFO/icon builder arguments, but real Explorer acceptance is pending.
- Legacy manager v1.7 upgrade currently has opt-in signed repair and tests; real old-install Windows upgrade/rollback acceptance still pending. [Audit](docs/ARE_091_LAUNCHER_BUG_AUDIT_20261216.md).
- **Not a Launcher release or an app 0.9.1 release.** A changed frozen Launcher must be versioned separately; do not replace installed Launcher 1.8.2 files in place.

---

## Planned 0.9.1 — unified LOCALAPPDATA storage (#120; not released)

- Fixed clean-install app bootstrap creating `%LOCALAPPDATA%/AI Race Engineer 0.9/AI Race Engineer/Data` separately from the launcher's canonical `%LOCALAPPDATA%/AI Race Engineer` root. Fresh installations now use the launcher's `Data` sibling directory without changing Launcher 1.8.2.
- Existing populated legacy 0.9.0 Data (registry/recordings/recovery artifacts) remains at its original path and continues to be selected. No automatic migration, deletion, copying or merging between possibly different profile registries; no user SQLite modification.
- Added regression coverage for clean install, existing legacy data, competing roots, recovery artifacts and symlink rejection. [Dependency and acceptance contract](docs/ARE_091_LOCALAPPDATA_ROOT.md).
- **Application release and real Windows acceptance remain pending.**

---

## Planned 0.9.1 — Replay Studio burst-seek integrity (#118; unreleased)

- Fixed race where a completed but **unconsumed** Replay worker Future could be overwritten by a rapid seek/tick before the UI polled the prior result. A pending owner verification could then misinterpret the new position model as a revoked recording.
- Both Flashback-clean and RAW internal transports now serialize work until the prior Future is actually consumed. Busy seeks do not mutate the clock; owner/source verification stays fail-closed.
- Added synthetic temporary-SQLite regression for completed heartbeat + rapid seeks, stable session, unchanged recording SHA and real authorization revocation.
- **No release publication or real Bahrain user acceptance yet.**

---

## Planned v0.9.1 — BUGARE-0068 engineer name (not released)

- Removed automatic `Владимир` default in **versioned `ui/onboarding_091.py`**, routed production startup/profile switching through it; preserved historical **signed 0.8.4 `ui/onboarding.py` SHA** unchanged. Existing profiles keep their explicitly saved engineer name on edit.
- Added regression coverage for first and subsequent pilot creation, existing engineer preservation and ProfileStore blank-name validation. Existing user profiles, UUIDs, recordings and SQLite remain unchanged.
- Re-triaged open and migrated BUGARE issues against current code; [audit & version ownership](docs/ARE_091_BUG_TRIAGE_20261216.md). Launcher issues require separate frozen Launcher acceptance; #93 remains P0.
- No version bump, production release, upgrade/migration, or manual Windows approval in this PR.

---


## Planned v0.9.1 — removal of accidental mockup sidebar sections (not released)

- Removed default navigation routes `pace` («Темп»), `debrief` («Разбор гонки»), `tyres` («Шины») and orphaned `debrief` panel reference; no placeholders or replacement AI screens.
- Preserved LIVE RACE, «Обзор» and its cards, dynamically registered «Пелотон», REPLAY STUDIO, profiles, shared tyre telemetry and signed legacy assets.
- Added regression coverage for route absence and preserved navigation, with dependency review in [docs/ARE_091_REMOVE_MOCKUP_SECTIONS.md](docs/ARE_091_REMOVE_MOCKUP_SECTIONS.md) and [#114](https://github.com/OldDubcev/AI-Race-Engineer/issues/114).
- This is **source preparation for a future 0.9.1 release**: no version bump, signed update, Windows user acceptance or Launcher publication in this PR.

---

## 15.12.2026 — Architecture Foundation Freeze (docs/process, no binary release)

- Зафиксированы разрешение начать G4/G5, границы четырёх целевых разделов и один источник Telemetry/Session/Analytics/AI Engineer; создан [документ](docs/ARCHITECTURE_FOUNDATION_FREEZE_20261215.md).
- Документирован реестр архитектурных рисков с приоритетами и отдельными задачами: #34, #87, #88, #90, #91, #92, #93, #102. Не объявлять их закрытыми по одному документу.
- Основание: squash-merged PR #109/#110 (CI) и #111 (synthetic REPLAY STUDIO baseline), CI main #703 PASS. Договорённости о подписании, личных записях и Launcher 1.8.2 не менялись.
- **Это не версия приложения, не новая сборка и не доказательство производительности или приёмки v1.0.**

---



## v0.8.4 — ARE Quality of Life & Identity (grouped feature release)

- FEAT-005: Replay bookmarks create/rename/seek/delete, safe sidecar storage and compatible v3 ZIP export/import only for bookmarks.
- FEAT-006: verified last completed lap time and tyre compound, indexed LIVE/Replay navigation, no guessed fuel/ERS.
- FEAT-007: passive UDP LIVE / WAITING / LOST / REPLAY with bounded packet freshness/rate.
- FEAT-008: session/circuit metadata from documented 2026 UDP packet if available; unknown for missing/unsupported, bounded legacy lookups.
- FEAT-009/010: subtle premium graphite/icy-blue ARE Precision Monogram with original SVG and Windows multi-size embedded ICO.
- BUG-012: suppress flashing gh.exe child windows when checking updates and sending bug reports.
- FEAT-003: user-controlled screenshot paste from Windows clipboard, preview/offline REPORT persistence/private authenticated GitHub branch upload, no hidden transmission.
- FEAT-004: bounded allowlisted event diagnostic snapshot, preview, opt-out and explicit user consent, without SQLite/raw game data.
- **Compatibility:** bundled runtime needs new Launcher v1.8.0, manually unpack full ZIP once; self-update of frozen Launcher binary FEAT-001 remains open. Stable v0.8.3 stays available for rollback.
- Linux+Windows integration and EXE smoke; real Windows/PS5 user acceptance still pending after installed build. Never mark untested checks PASS.

---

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
