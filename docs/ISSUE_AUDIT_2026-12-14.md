# Ревизия GitHub Issues — 14 декабря 2026

**Репозиторий:** `OldDubcev/AI-Race-Engineer`  
**Источник:** все 45 реальных GitHub Issues (включая закрытые) + `docs/BUG_REGISTER.md`, `docs/ISSUE_TRACKING_POLICY.md`, код QA/mainline и последние Windows/Linux/G3 CI. PR не считаем Issues в реестре.  
**Результат:** **45 всего; 30 открытых; 15 закрытых**. 2 новых подтверждённых баг-репорта созданы (#89/#90); 4 устаревшие задачи закрыты с комментариями о причине (#31/#47/#60/#85). Все 45 получили новую постоянную классификацию в заголовке; идентификаторы GitHub и старые исторические коды сохранены.

## Правила идентификации

- **NARE-####** — новая функция/улучшение/архитектурная задача.
- **BUGARE-####** — ошибка приложения, Launcher, QA или релизная регрессия.
- **TRACKARE-####** — выпуск, milestone-координация, исторические релизные трекеры.
- **QAARE-####** — тестовое обращение, не являющееся дефектом.

Четыре цифры — **существующий номер GitHub Issue**, с нулями слева. Это исключает коллизии и необходимость отдельного счётчика; к примеру, Issue #39 становится BUGARE-0039. Старые `BUG-001…018`, `FEAT-001…018` и `CI-001` сохраняются как **исторические алиасы**, не используются для новых Issues и не переиздаются. Intake `REPORT-...` — отдельная квитанция, не уникальный BUGARE: после создания GitHub Issue номер даёт окончательный код, предварительно требуется триаж.

**Важно:** опубликованное исправление и зелёный CI **не равны подтверждению пользователем**. `Частично` нельзя автоматически закрывать; у каждого релизного блокера должны быть явные критерии.

## Все открытые задачи (30)

| Issue | Приоритет | Статус на дату аудита | Что реально установлено / чего не хватает | Gate / связи |
|---|---|---|---|---|
| [#90](https://github.com/OldDubcev/AI-Race-Engineer/issues/90) | P1 | Подтверждён | Bahrain ~28с; G3.1 измеряет фазы, ускорения/кэша пока нет | G3; #87 |
| [#89](https://github.com/OldDubcev/AI-Race-Engineer/issues/89) | P0 | Подтверждён | При навигации уничтожается экран/transport; требуется host-owned Session Engine | G3; #87, #88 |
| [#88](https://github.com/OldDubcev/AI-Race-Engineer/issues/88) | P0 | Спецификация принята | Единый AI инженер, Q&A и доказательный deep-link; реализация G3–G5 впереди | G3–G5 |
| [#87](https://github.com/OldDubcev/AI-Race-Engineer/issues/87) | P0 | Частично, 8/8 базовой приёмки | Play/seek/Flashback/события/Aero работают, UX, скорость, сохранение контекста — нет | G3 |
| [#86](https://github.com/OldDubcev/AI-Race-Engineer/issues/86) | P0 | Запланировано | LIVE AI рекомендаций и диалога в production v1.0 пока нет | G4–G5 |
| [#83](https://github.com/OldDubcev/AI-Race-Engineer/issues/83) | P0 | Частично | Рабочий QA host, профили/отчёты; весь production parity gate ещё не принят | G3/G5; #82 |
| [#82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82) | P0 | Открытый релизный блокер | Полное соответствие v0.8.4 не подтверждено одним выпускным тестом | v0.9/G5 |
| [#80](https://github.com/OldDubcev/AI-Race-Engineer/issues/80) | P0 | Частично | LIVE экран с болидом/пелотоном есть в dev; все визуальные/PS5/DPI требования не приняты | v0.9; #74 |
| [#74](https://github.com/OldDubcev/AI-Race-Engineer/issues/74) | P0 | Частично восстановлено | G2 18/18 PS5 PASS, но вся legacy LIVE/Engineer parity не закрыта | v0.9/G5; #82 |
| [#70](https://github.com/OldDubcev/AI-Race-Engineer/issues/70) | P2 | Сообщено пользователем | Проблема копирования текста в баг-репорте; причины и Windows-приёмка отсутствуют | v1.0 support |
| [#69](https://github.com/OldDubcev/AI-Race-Engineer/issues/69) | P1 | Сообщено пользователем | Ctrl+V скриншота реализован ранее, но отправка вложения отдельно не прошла пользовательскую проверку | v1.0 support; #15 |
| [#68](https://github.com/OldDubcev/AI-Race-Engineer/issues/68) | P2 | Частично подтверждено исходником | В onboarding есть default «Владимир» для первого профиля; повторяемость на остальных требует проверки | v1.0 profiles |
| [#51](https://github.com/OldDubcev/AI-Race-Engineer/issues/51) | P1 | Пользовательская приёмка FAIL | Старый/неправильный ярлык после ручного обновления Launcher, root cause не подтверждён | v1.0 installer; #37 |
| [#50](https://github.com/OldDubcev/AI-Race-Engineer/issues/50) | P0 | Действующий трекер | v0.9 релизные блокеры и накопленные изменения; обновить содержательный scope после #88 | v0.9 release |
| [#49](https://github.com/OldDubcev/AI-Race-Engineer/issues/49) | P1 | Частично | Карточки/источники есть, подтверждённый тип/трасса/болид во всех режимах не прошли QA | G3/G4 |
| [#48](https://github.com/OldDubcev/AI-Race-Engineer/issues/48) | P1 | Запланировано | Полная динамика четырёх шин/стинтов и интерпретация не реализованы | G4–G5 |
| [#46](https://github.com/OldDubcev/AI-Race-Engineer/issues/46) | P1 | Частично | График 28 кругов в Обзоре был принят как базовый; полный анализ стабильности/stints ещё не готов | G4/RACE ANALYTICS |
| [#45](https://github.com/OldDubcev/AI-Race-Engineer/issues/45) | P2 | Частично/дизайн изменён | Простое A/B измеренных кругов существовало, профессиональное сравнение каналов/секторов не готово | G4; #88 |
| [#44](https://github.com/OldDubcev/AI-Race-Engineer/issues/44) | P1 | Запланировано | Удалить bookmark UI новых версий, сохранив ZIP v3/sidecars и legacy SQLite | v0.9 parity |
| [#43](https://github.com/OldDubcev/AI-Race-Engineer/issues/43) | P2 | Сообщено пользователем | Неподходящий текст при отправке отчёта, правка не подтверждена | v1.0 support |
| [#41](https://github.com/OldDubcev/AI-Race-Engineer/issues/41) | P1 | Частично | Новый тёмный ARE shell/ассеты есть; Replay Studio редизайн и финальный DPI ещё не готовы | G3/UI; #30 |
| [#39](https://github.com/OldDubcev/AI-Race-Engineer/issues/39) | P0 | Код исправления есть, не принято | _repair_legacy_manager() реализован, но сценарий fresh EXE поверх старой установки требует Windows QA | v1.0 launcher |
| [#37](https://github.com/OldDubcev/AI-Race-Engineer/issues/37) | P1 | Частично | VERSIONINFO улучшен, иконка/Explorer и ярлык не прошли визуальную приёмку | v1.0 packaging; #51 |
| [#34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34) | P1 | Аудит начат, программа открыта | Частичная ревизия архитектуры есть; полноценный аудит всех сервисов/Launcher ещё не завершён | v1.0 reliability |
| [#30](https://github.com/OldDubcev/AI-Race-Engineer/issues/30) | P1 | Частично | Фирменная идентичность ARE выбрана/видна, окончательные вектор/ICO/launcher QA не завершены | v1.0 UI; #37 |
| [#28](https://github.com/OldDubcev/AI-Race-Engineer/issues/28) | P2 | Выпущено частично, QA не завершён | Метаданные Replay есть в v0.8.4; полноценные карточки с проверенным контекстом впереди | G3 library |
| [#27](https://github.com/OldDubcev/AI-Race-Engineer/issues/27) | P1 | Выпущено, QA не завершён | UDP freshness/health в v0.8.4 присутствует; disconnect/recovery PS5 ещё проверить | v1.0 LIVE |
| [#23](https://github.com/OldDubcev/AI-Race-Engineer/issues/23) | P2 | Частично, неблокирующее улучшение | Launcher manager обновляется, автообновление самого замороженного EXE отсутствует; безопасный ручной путь допустим до v1.0 | после v1.0 или отдельный релиз |
| [#19](https://github.com/OldDubcev/AI-Race-Engineer/issues/19) | P1 | Частично | Локальный feedback + ограниченная диагностика есть; полный privacy/100 KiB и UX pipeline проверить | v1.0 support |
| [#14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14) | P1 | Выпущенный фикс не помог | CREATE_NO_WINDOW в коде есть, но пользователь видел всплывающие консоли после v0.8.4 | v1.0 launcher |

### Критические P0 до v1.0

- **#89**: Replay теряет playback, индекс и состояние при переключении экранов — нужен host-owned Session Engine.
- **#74/#82/#83/#80**: восстановить и принять v0.8.4 → v0.9 реальный production parity, не подменять LIVE RACE «Обзором». G2 имеет 18/18 PASS, но цельные release-criteria ещё не приняты.
- **#39**: проверенный signed upgrade старого manager через Windows Launcher из existing installation, не только присутствие `_repair_legacy_manager` в source.
- **#87**: закончить Replay Studio как единый продукт и все UX/performance/permission G3-gates.
- **#86/#88**: v1.0 **не считается завершённой без полезного LIVE инженера и русского RACE ANALYTICS Q&A с evidence links**. Это продуктовые P0, не дефекты.
- **#50**: Release tracker остаётся единой координационной вехой v0.9; не закрывать лишь из-за CI.

### Баги, которые нужно проверить и устранить до v1.0

| Код | Симптом | Evidence | Решение/приёмка |
|---|---|---|---|
| BUGARE-0089 | Replay сбрасывается при переходе | Наблюдал пользователь на Bahrain, подтверждён screen-owned lifecycle | Исправить и принять G3 |
| BUGARE-0090 | Долгая повторная подготовка ~28с | Пользователь, код полных пересканирований, G3.1 timings | Профиль + безопасный кэш |
| BUGARE-0074 | Нет полного LIVE паритета прежней системы | Исторические экраны + неполные release gates | Закрыть полноценным физическим QA |
| BUGARE-0082 | Неполная функциональная идентичность v0.8.4 | Исходный parity audit | Release blocker |
| BUGARE-0039 | Launcher открывает старый manager | Repro в issue, исправляющий код частичный | Windows installed-state upgrade test |
| BUGARE-0014 | Всплывает консоль при проверке обновлений | v0.8.4 user FAIL после CREATE_NO_WINDOW | Изолировать источник console, подтвердить на Windows |
| BUGARE-0037 | Иконка/метаданные EXE не соответствуют бренду | VersionInfo частично поправлен, Explorer F04 FAIL | Проверить EXE, taskbar, ярлык |
| BUGARE-0051 | Ярлык ведёт на неверный Launcher | G05 FAIL | Проверить target, working dir, ICO |
| BUGARE-0069 | Отправка скриншота в Report не сработала | Реальный REPORT после реализации Ctrl+V | Проверить этап сохранения, consent, private upload и квитанцию |
| BUGARE-0070 | Нельзя скопировать текст из Report | Реальный REPORT; конкретное состояние формы выяснить | Проверить Ctrl+C, выделение после сохранения, контекстное меню |
| BUGARE-0068 | «Владимир» подставляется инженеру | В `app/ui/onboarding.py` найден default на **первом профиле**; жалоба обо всех профилях ещё не воспроизведена | Убрать нежелательный default только после UX выбора, подтвердить повторное создание |
| BUGARE-0043 | Неподходящее сообщение при отправке отчёта | REPORT-скриншот, источник строки в коде пока не локализован | Контекстная формулировка без ложных обещаний |

**P0 и P1** обязательны до v1.0; **P2** (имя, копирование и текст отчёта) также включены в release-acceptance, потому что это быстрые и видимые UX-дефекты, но не должны мешать работе над LIVE/Replay core. Если критичность изменится, корректировать в Issue с основанием, а не терять.

## Закрытые задачи (15) — не перепутать с «всё сделано»

| Issue | Подтверждённый статус | Почему закрыто / куда перешло |
|---|---|---|
| [#85](https://github.com/OldDubcev/AI-Race-Engineer/issues/85) | Завершено как UX-решение | Упрощённое самостоятельное A/B удалено; полноценное сравнение #45 НЕ готово |
| [#84](https://github.com/OldDubcev/AI-Race-Engineer/issues/84) | Выполнено и принято | G2 18/18 реальная PS5; закрыто ранее |
| [#60](https://github.com/OldDubcev/AI-Race-Engineer/issues/60) | Исторический инцидент завершён | Новейшие GitHub runners работают; первопричина провайдерского сбоя неизвестна |
| [#47](https://github.com/OldDubcev/AI-Race-Engineer/issues/47) | Заменено новой архитектурой | Идея брифинга сохранена в #88 и G5; не выполнена автоматически |
| [#42](https://github.com/OldDubcev/AI-Race-Engineer/issues/42) | QA/test, не дефект | Тестовый Bug Report закрыт ранее |
| [#35](https://github.com/OldDubcev/AI-Race-Engineer/issues/35) | Исправлено, CI подтверждён | Timeout/Pillow frozen launcher, v0.8.4 green |
| [#31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31) | Архивный трекер | v0.8.x выпущен; открытые функции перенесены в отдельные Issues и #50 |
| [#29](https://github.com/OldDubcev/AI-Race-Engineer/issues/29) | Исторически закрыто | Прежняя UI polish задача закрыта; полное развитие дизайна #41 |
| [#26](https://github.com/OldDubcev/AI-Race-Engineer/issues/26) | Исторически закрыто | Функция последнего законченного круга; новых acceptance утверждений не добавляем |
| [#25](https://github.com/OldDubcev/AI-Race-Engineer/issues/25) | Исторически закрыто | Закладки существовали в 0.8.4; их безопасное удаление из v0.9 в #44 |
| [#24](https://github.com/OldDubcev/AI-Race-Engineer/issues/24) | Исправлено/реализовано ранее | Интерактивная форма report и сохранение квитанций; отдельные #69/#70 ещё открыты |
| [#20](https://github.com/OldDubcev/AI-Race-Engineer/issues/20) | Исправлено, принято | Ctrl+A подтверждено 4/4 на Windows в v0.8.3 |
| [#17](https://github.com/OldDubcev/AI-Race-Engineer/issues/17) | QA/test, не дефект | Тест доставки формы и недублирования REPORT |
| [#16](https://github.com/OldDubcev/AI-Race-Engineer/issues/16) | Исправлено, принято | Ctrl+V текстовых полей подтверждено на Windows в v0.8.2 |
| [#15](https://github.com/OldDubcev/AI-Race-Engineer/issues/15) | Реализовано, но end-to-end не универсален | Скриншот через Ctrl+V в форме; реальный сбой отправки в #69 |

### Разбор устаревших и дублирующих направлений

- **#31** старый релизный tracker v0.8.x закрыт как исторический; не закрыты его потомки, актуальный релизный tracker #50.
- **#85** утверждённое удаление отдельной примитивной A/B-вкладки выполнено; полноценный lap comparison — **#45** и согласованная аналитика **#88**.
- **#47** прежний отдельный offline Post-race Debrief заменён **RACE ANALYTICS** в #88/G5, включая русские Q&A и выводы. Из прежнего acceptance сохранить проверку финиша/обрыва, шин/темпа и отсутствие ложной причинности; реализация ещё впереди.
- **#60** инцидент «runner_id=0, Actions не стартуют» больше не актуален для последних run 49321543870/49321543804/49321543908 (all successful), однако **первопричина не выяснена**; новый инцидент оформить новым BUGARE при повторении.
- **#25** закладки были реализованы, но пользователь отказался от этой функции в будущей версии. **#44** ещё открыт: удалить UI безопасно, сохранив импорт старых ZIP/sidecars.
- **#15** screenshot Ctrl+V реализован ранее, но **#69** — независимый новый дефект *доставки* вложения; он не исправляется закрытием #15.
- **#45 и #46** содержат полезную частичную функциональность (A/B-круги, график темпа); **не закрывать**, пока аналитика не соответствует новым профессиональным требованиям.

## Исторический BUG-реестр

См. [BUG_REGISTER.md](BUG_REGISTER.md). Старые BUG-003…011 в истории отмечены как исправленные в выпусках 0.4.3–0.7.4; BUG-013/014 подтверждены пользователем после 0.8.2/0.8.3; BUG-015 исправлен и проверен CI 0.8.4. BUG-001/002 не имеют подтверждённых описаний — **исторически зарезервированы, не выдумывать причины**. BUG-012, 016, 017, 018 исторически открыты и теперь сопоставлены с BUGARE-0014, BUGARE-0043, BUGARE-0037, BUGARE-0051. Отчёты #68–70 сохраняют свои REPORT квитанции и получили BUGARE-коды по номеру Issue.

## Проверенная реализация против ожиданий

Из исходников:
- `app/ui/onboarding.py` содержит `'Владимир' if not profiles else ''` (частичное подтверждение BUGARE-0068).
- `client/update_center.py` вызывает `CREATE_NO_WINDOW`, но user FAIL не опровергает; BUGARE-0014 остаётся открыт.
- `client/launcher_host.py` содержит `_repair_legacy_manager()`, но Windows end-to-end acceptance BUGARE-0039 не отмечено.
- `client/manager.py` создаёт Desktop .lnk; target/icon после ручного upgrade не проверены (BUGARE-0051).
- `app/ui/bug_report.py` поддерживает clipboard screenshot, но пользовательский REPORT BUGARE-0069 содержит провал последующей отправки.
- `app/ui/owned_replay_host_090.py`/ `replay_player_090.py` привязывают worker к экрану, что согласуется с BUGARE-0089.
- `app/ui/replay_clean_transport_090.py` полным вызовом `build_clean_index_090` на каждый open объясняет путь BUGARE-0090; добавленная диагностика — не исправление производительности.
- `docs/ARE_V1_AI_ENGINEER_PRODUCT_ARCHITECTURE.md` и [#88](https://github.com/OldDubcev/AI-Race-Engineer/issues/88) — новые обязательные границы UI, Q&A и evidence links. G3 не закрыт из-за UX и производительности.

## Процесс, чтобы баги и идеи больше не терялись

1. Новая идея → Issue `NARE-<issueNumber>` с user value, owner раздела, исключениями, G-stage, DoD и ссылкой на архитектуру.
2. Новый REPORT → `REPORT-...` остаётся локальной квитанцией, после GitHub issue triage назначить `BUGARE-<issueNumber>`; test report — `QAARE-<issueNumber>`. Нельзя выдавать одинаковый «следующий BUG-019» двум устройствам.
3. Issue может быть `Backlog / Уточнение / В работе / Code PASS / CI PASS / User PASS / Закрыто / Superseded`. Если уже выпущено, но есть Windows FAIL — Issue остаётся открыт.
4. Закрывать после связанного PR/коммита, автоматических тестов, реальной пользовательской проверки **там, где она необходима**. Закрывать superseded только с явной ссылкой на новый источник требований.
5. Работа над кодом остаётся в dev; signed 0.8.4 и Launcher нетронуты до авторизованного релиза. Лишних Actions из изменения заголовков Issue не запускается.
6. При планировании каждого G и релиза ревизовать открытые Issues и проверки невыполненных `P0/P1`. При изменении разработки/выпуска обновить README и tracking issue; не оставлять незамеченными несогласованные изменения области работ.

**Ограничение аудита:** статус «пользователь подтвердил» только там, где он уже зафиксирован; нельзя из CI-успеха сделать вывод о проверке конкретных багов Launcher или отправке скриншотов. Этот документ — evidence-based ревизия зарегистрированных задач, не утверждение, что вся v1.0 реализация готова.
