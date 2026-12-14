# G3.3 — REPLAY STUDIO: утверждённый UX/UI-контракт (v2)

**Статус:** УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ ПРОДУКТА, 14.12.2026. **К реализации; НЕ означает готовность/приёмку кода.** Источник: обсуждение и скриншоты реального G3.3 QA против прежнего продуктового эскиза. Этот документ — обязательная точка сверки при изменении UI, навигации и G3.3 acceptance. Связанные: [G-roadmap](ARE_V1_DEVELOPMENT_ROADMAP_G.md), [#87 G3](https://github.com/OldDubcev/AI-Race-Engineer/issues/87), [#88 архитектура](https://github.com/OldDubcev/AI-Race-Engineer/issues/88).

## 0. Принцип и граница решения

**REPLAY STUDIO — САМОСТОЯТЕЛЬНЫЙ раздел главной навигации, а не дочерний экран старого Replay.** Он имеет свою библиотеку завершённых записей и просмотр выбранной гонки. История гонки **после Rewind / Flashback cleanup является единственной канонической записью для пользователя**. Не показывать RAW/clean как выбор двух «версий» гонки: пользователь видит **одну** запись и один плеер.

**Существующее G3.3 QA на commit d317220 не прошло UX-приёмку владельца.** Ошибки — неправильная навигационная иерархия; RAW-действие в публичном UI; черновой вид графиков и системных combobox; 84 страницы сообщений; отдельная чрезмерно крупная карточка Active Aero. Формальная успешность unit/EXE не означает UX PASS. **Не просить новую пользовательскую QA-приёмку старой компоновки.**

## 1. Информационная архитектура и пользовательский путь — G3.3A (обязательный фундамент)

1. В левой панели должен быть **один верхнеуровневый пункт «REPLAY STUDIO» вместо старого «Replay»**. Не создавать два пункта с дублирующими обязанностями. LIVE RACE, Обзор, Темп, Разбор гонки, Шины, Профиль, Пелотон не удаляются и не переименовываются случайно.
2. При входе открывается **«REPLAY STUDIO / Мои гонки»** — библиотека завершённых записей текущего профиля. Выбор гонки и единственное основное действие **«Открыть в Replay Studio»**; желательны доступные подтверждённые атрибуты (дата/трасса/время/длительность/круги — только из источника), без сырого технического имени как единственного интерфейса. При отсутствии метаданных — честное «не определено».
3. **«Проиграть RAW» и «Очищенный Replay (G3 QA)» убрать из пользовательского UI.** Открытие записи **всегда** использует Flashback-clean индекс по проверенному существующему pipeline. Сырой RAW-файл/поток не удалять: он остаётся источником импорта, расследования и воспроизводимой диагностики во внутренних dev/QA инструментах (не как публичная кнопка/страница).
4. Подключение существующего SQLite — отдельное аккуратное вторичное действие библиотеки с прежней проверкой владельца, read-only и защиты против открытой записи; не делать RAW режимом просмотра.
5. Схема переходов: `REPLAY STUDIO / Библиотека` → `REPLAY STUDIO / Гонка` → `К списку` возвращает в **ту же библиотеку**, закрывает сеанс и при новом открытии начинает с 00:00 (при наличии постоянного индекса — CACHE HIT). Навигация в другие разделы и обратно восстанавливает позицию в паузе (SESSION RESUME) согласно принятому G3.2.
6. Роутинг, имена экранов и ownership остаются модульными. Один host-owned Session Engine, один verified clean index, один transport/worker, одно состояние playhead. Не переносить Replay внутрь «Обзора», не создавать параллельный player.

**G3.3B implementation note (15.12.2026):** на кодовом `b26e003` пройдены Windows/Linux full unit 611, Windows packaged QA и Visual Preview. Добавлена легенда категорий хронологии с повторной CI-проверкой после следующего коммита. До реальной пользовательской приёмки G3.3A/B остаются OPEN. Dev-код нового `Replay Studio` layout, grouped journal и Aero presenter внесён; до зелёного CI, frozen QA и пользовательских снимков Bahrain ни один UX/DoD gate не отмечать закрытым. Второй публичной progress bar нет, внутренний Scale сохранён ради compatibility тестов. Категории/поиск/подгрузка деталей позволяют открыть исходное подтверждённое сообщение, не называя его уникальным событием. Доступность Active Aero независима от состояния режима.

**G3.3A implementation note (15.12.2026):** видимый раздел переименован в REPLAY STUDIO, библиотека и clean-only открытие реализованы в dev; внутренний ключ маршрута `replay` временно сохранён для G3.2, не создавая второго пользовательского раздела. RAW-декодер и controller остались диагностическими. Отдельные `run-name` трёх GitHub Actions внесены вместе с G3.3A, без отдельной косметической сборки. **Технические CI/QA и реальный owner sign-off пока не пройдены; G3.3A OPEN.**

**G3.3A acceptance:** левое меню, библиотека и открытие очищенной гонки работают из единственного раздела; пользователь **не видит** ни RAW, ни clean-выбор; nav/back/resume, права профиля и производительность G3.1/G3.2 без регрессий. Windows GUI tests + packaged QA; реальная приёмка владельца до перехода к финальной визуальной приёмке.

## 2. Продуктовый интерфейс просмотра — G3.3B

Эталон визуального направления — ранее показанный владельцу **дружелюбный эскиз ARE Race Replay Studio** (не скриншот готового кода). Рабочий UI должен быть аккуратным продуктовым интерфейсом, а не набором техничных Tk-демов. Утверждены содержание и компоновка, не «придуманные» значения графиков. Точное пиксельное оформление допускает итерации по QA и доступным дизайнерским компонентам.

**Предпочтительная вертикальная структура:**

1. Заголовок `REPLAY STUDIO` + понятное название выбранной гонки и только подтверждённые метаданные.
2. Верхняя рабочая зона: **«Телеметрия автомобиля»** (основная широкая карточка) + **«Автомобиль»** (компактная карточка справа). Чистая сетка, отступы, типографика, легенда, профессиональная система цветов, читабельные единицы.
3. **«Хронология гонки»** — единый главный плеер и общая ось: события по игровой шкале, курсор, прогресс, начало/конец, play/pause, seek, скорость и текущее/полное время. Не плодить два конкурирующих timeline/seekbar.
4. **«Журнал гонки»** — смысловые группы, фильтры и быстрый переход ко времени, без сырой пагинации на 84 страницы.

**Графики:** скорость (км/ч), газ (%) и тормоз (%) по одному игровому времени; курсор и время едины с плеером и событиями; переход нажатием на график. Только реально доступные подтверждённые пакеты и реальные значения. Разрывать линии на недостатке данных, Flashback-стыках и невозможной хронологии. Не интерполировать отсутствующие данные и не выдавать демонстрационный эскиз за гонку Bahrain. Уровень UX: понятные подписи осей, лаконичная легенда и деликатная сетка, качественный hover/selection и читаемые кнопки без системного ощущения «Windows 7».

**Хронология и управление:** визуальные маркеры категорий (например, обгоны, пит-стопы, инциденты/штрафы) **только когда события этой категории подтверждены**; при плотности событий — агрегация и раскрытие, а не свалка из тысяч одинаковых линий. Доступны выбранная категория, отметка текущего момента и легенда. Имеет значение игровое время после Flashback, не capture time.

**Журнал:** не показывать `1 668 сообщений • стр. 1/84` как основное пользовательское представление. Показать категории и короткую хронологию ключевых событий; похожие/повторяющиеся технические сообщения группировать с числом наблюдений, не выдавая число сообщений за число уникальных обгонов. Быстрые фильтры, переход к точному времени, раскрытие детали по требованию; сохранён доступ к полной доказательной истории через поиск/виртуализированную ленту, без потери данных. `Нет подтверждённых событий` лучше ложных выводов.

**Адаптивность:** широкое окно — содержательные колонки, узкое/125–150% DPI — последовательные карточки со скроллом; не обрезать важные элементы/кнопки. Навигация с клавиатуры, различимые focus/hover/disabled и контраст. Фирменные UI-компоненты должны использовать существующую дизайн-систему; не вводить вторую независимую стилистику.

## 3. Active Aero — окончательное UX-уточнение владельца

**Не создавать большую самостоятельную карточку «ACTIVE AERO / 2026»** внизу рядом с журналом. Active Aero — **компактный показатель в карточке «Автомобиль»** рядом со скоростью/передачей/оборотами/топливом/ERS (если эти показатели достоверны и доступны). Визуальный размер соответствует одному показателю. Минимальный формат:

| Состояние | Подпись | Когда показывать |
|---|---|---|
| **ON** | **STRAIGHT MODE** | По телеметрии **достоверно подтверждён** Straight Mode |
| **OFF** | **CORNER MODE** | По телеметрии **достоверно подтверждён** Corner Mode |
| **—** | **Нет достоверных данных** | Когда однозначное состояние режима не подтверждено |

**Строгое правило:** отсутствие пакетов или неизвестность состояния **НЕ превращаются в OFF**. Статус режима и **доступность передачи данных Active Aero** — две разные характеристики. Отдельно показывать маленький вторичный индикатор доступности при наличии проверенного признака поддерживаемого/действительно передаваемого поля; не выводить «недоступно», «отключено», ON или OFF лишь из отсутствия наблюдений. Если по F1 25/формату нельзя независимо установить доступность — отображать «Доступность: не определена», без догадок.

**Приёмка Active Aero:** три теста на ON/OFF/«—» и независимый тест отсутствующих данных, гарантии нет ложного OFF, подтверждённый mapping из декодера, компактность на 100/125/150% DPI. Старый большой блок исчезает. Не подменять отсутствие наблюдений искусственной историей переключений.

## 4. Очередность, качество и границы G3

- **G3.3A сначала**: отдельный верхнеуровневый раздел, единая библиотека и clean-only публичный путь. **Без этого G3.3B не принимать.**
- **G3.3B затем**: продуктовые графики/компоновка, главный player/timeline, сгруппированный журнал, компактный Active Aero и доступность данных. Результат оценивать по снимкам реального Windows приложения, не только мокапам.
- **G3.4**: дальнейшая проверка и русская семантика гонки, уникальные события против числа сообщений, расширенные подтверждённые статусы. Не блокировать исправление уже утверждённой композиции G3.3.
- **G3.5**: evidence deep links из Race Analytics позже; не делать AI-анализ внутри Studio.
- **G3.6**: полный Windows/PS5 QA, профиль, changed/archive writer, CPU/RAM, Flashback, воспроизведение и отсутствие регрессий. G3.1 (CACHE HIT ~0,9с) и G3.2 (SESSION RESUME/отдельный новый сеанс) не ломать.

**Definition of Done:** [ ] G3.3A навигация/библиотека/clean-only; [ ] G3.3B утверждённые карточки и синхронные графики; [ ] единый player/timeline; [ ] читаемый журнал без 84-страничной пагинации; [ ] Active Aero в «Автомобиль», ON/OFF/«—» и availability отдельно; [ ] Windows/Linux CI + настоящий Windows EXE; [ ] реальная приёмка владельца на Bahrain; [ ] README/roadmap/Issues актуальны. До этого **G3.3 НЕ ACCEPTED**. Главный `main`, подписанная v0.8.4 и Launcher не изменяются этим решением.


## 5. G3.3C — утверждённые уточнения по реальной Bahrain QA (15.12.2026)

**Кодовый срез:** новые режимы ленты, паспорт из подтверждённых UDP пакетов, чистый плеер и компактный Aero. User PASS пока не выставлен.

1. **Отдельная навигация**: в шапке «← К списку записей». Play/Pause, скорость и время — только в едином плеере; таймлайн без массовых event spikes/«звуковой волны», он показывает прогресс и курсор по корректному игровому времени.
2. **«Последние 40» по умолчанию**: не больше 40 сообщений с game-time <= текущего чистого игрового времени, сверху старые, снизу новые, равные timestamps отсортированы по сохранённой source sequence. Seek назад сразу исключает будущие события. Список обновляется только при изменении eligible window, а не каждый GUI tick; при прокрутке рукой не автопрыгает. Кнопка «К текущим событиям» восстанавливает следование.
3. **«Только важные»**: сначала фильтровать PENA, COLL, SPTP, SCAR, RTMT и лишь затем выбрать последние 40. Никаких домыслов о deleted-lap / сходах / SC при отсутствии соответствующего декодированного Event. Похожие OVTK — сообщения, а не уникальные обгоны. Полная исходная история доступна вторичным поиском; игрок не получает 84-страничный список по умолчанию.
4. **ACTIVE AERO**: выделенный более заметный заголовок и тонкий разделитель внутри карточки автомобиля; прежний mapping ON=Straight, OFF=Corner, «—»=нет данных, доступность отдельно, ложного OFF нет.
5. **Паспорт гонки** вверху: тип сессии, трасса, пилот, команда, но только из тех же retained Session #1 и Participants #4 (EA F1 25 2026), session UID, player index и проверяемые source-sequence ref. Пустое/неизвестное/конфликтное значение → «Не определено». Никакого угадывания по имени файла или профиля. Переход на другие разделы сохраняет snapshot; новая запись заменяет весь контекст. Использовать эту модель позже в G4/G5, не добавляя AI внутри G3.
6. **Приёмка**: 0/1/39/40/41 событий и фильтр important-before-limit; равные времена, seek backward, lost Flashback history; метаданные missing/unknown/changed UID/player/team, сохранение при resume; реальный Windows Tk, Windows/Linux unit, packaged QA + скриншоты Bahrain на 100/125/150% DPI. Старый код с зелёным CI **не доказывает пользовательскую приёмку нового UX**.

Техническая база: [EA 2026 Season Pack UDP Specification](https://forums.ea.com/blog/f1-games-game-info-hub-en/ea-sports%E2%84%A2-f1%C2%AE25-2026-season-pack-udp-specification/12187347). Детали решения также закреплены в issue #87. Документацию изменили **в одном функциональном коммите с G3.3C**, не выделяли косметический коммит для Actions.


## 6. P0 semantic correctness gate after G3.3C Bahrain QA (15.12.2026)

**15/16 PASS по UI, но owner отклонил semantic acceptance.** [BUGARE #93](https://github.com/OldDubcev/AI-Race-Engineer/issues/93) — блокер #87/G3.3: `SPTP` официально означает **Speed Trap Triggered**, НЕ `Pit-stop`; исходный G3.3C ошибочно показывал pit stop и считал SPTP важным. В первой безопасной поправке исправлены label/категория/фильтр и связанные тесты. До полного выпуска необходимо декодировать EventDataDetails (vehicle indices, penalty, collision, overtake и др.), получить достоверное сопоставление участников и сессии, сделать проверяемую нормализацию/дедупликацию по packet payload/source sequence/Flashback, реализовать настоящие pit stop events только из подтверждённых state transitions, выяснить причину отсутствия пилота/команды на исходной Bahrain. Никаких AI recommendations и заявлений об уникальных инцидентах по raw Event packet counts. Подтверждение на реальном архиве и user sign-off обязательны. `main`, v0.8.4 и Launcher не изменены.


## BUGARE #93 — этап 1: проверяемые подробности EventData (15.12.2026)

**G3.3C USER FAIL / G3 OPEN:** после Bahrain QA исправлена ошибка `SPTP` = speed trap (коммит 9c765b0). Текущий dev-этап дополняет обработчик **EventDataDetails** из официальной EA 2026 Season Pack UDP spec: typed `OVTK` (кто кого), `COLL` (два участника и severity), `PENA` (виновник, второй участник, код штрафа, нарушение, круг), `SPTP` (автомобиль и измеренная скорость), `RTMT` (автомобиль и причина), `SCAR` (тип и событие), `RCWN` (победитель). Недопустимые payload/индексы не превращаются в гоночные факты. Подтверждённые имена сопоставляются с `Participants #4`, проверенным UID и источниками выбранного CLEAN архива. **При отсутствии имён показывается именно UDP-индекс машины**, а не выдуманный гоночный номер/фамилия.

**Защита от ложных повторов:** для dedup используется только совпадающая проверенная пара `session UID + overallFrameIdentifier + game time + code + event payload`. Похожие сообщения в разных кадрах не удаляются, поскольку могут быть разными событиями. Без прямой проверки Bahrain нельзя заявлять, что все дубляжи устранены. Полная исходная SQLite сохраняется без изменения; чтение идёт в существующем owned Replay worker, а UI потребляет уже подготовленные данные.

**Диагностика паспорта:** отображаем причину неизвестного участника: отсутствуют Participants #4 в сохранённой CLEAN-истории; несовпадает UID/player index; конфликтуют имена; отсутствует/неизвестен team ID. Количество sample-пакетов и существующие source refs доступны в bounded context; сами значения не угадываются по профилю или имени файла. Пока не изучен реальный Bahrain, нельзя уверенно определить конкретную причину.

**Остаётся P0:** полноценные пит-стопы из подтверждённых `LapData m_pitStatus`/`m_numPitStops`, проверка неоднозначных повторов, точная классификация штрафов по официальным enum, проверка имен и деталей на исходном Bahrain, новые приёмочные QA скриншоты. **Этот этап не закрывает #93 и не является полной пользовательской приёмкой.** Main, v0.8.4 и Launcher не меняются.



## BUGARE #93, #92 — этап 2: смысл штрафов и изоляция Tk CI (15.12.2026)

**G3.3C всё ещё USER FAIL / G3 OPEN.** По подтверждённой структуре EA 2026 EventDataDetails расшифровка `PENA` различает предупреждения, временные штрафы и подтверждённые аннулирования круга (коды penaltyType 10–15), известные infringementType переводятся в конкретные нарушения, неизвестные коды остаются номерами вместо выдуманного содержания. Имя пилота / team из отсутствующих Participants не восстанавливается искусственно. Остаётся не реализован verified детектор **настоящего посещения боксов** по `LapData m_pitStatus/m_numPitStops`; `SPTP` = speed trap.

**Windows Tcl QA:** общий набор стандартного `unittest discover` дважды завершился `Tcl_AsyncDelete` при начале фонового live-worker теста, после предыдущих GUI-тестов. Это риск межтестового освобождения старого Tk-интерпретатора не в UI-потоке. Для Windows добавлен `ci/run_windows_unit_isolated.py`: тот же полный набор файлов `tests/test_*.py` выполняется с real Tk **в отдельном Python-процессе на модуль**, после завершения каждого Tcl-интерпретатор уничтожается вместе с процессом; отказ любого теста, авария, timeout и исчезновение значительной доли набора являются красным CI. Linux продолжает обычный запуск. Это не заменяет тестирование настоящей сборки и не является оправданием для скрытия конкретных провалов.

Требуются успешные Windows/Linux workflow, frozen Windows QA, затем реальный Bahrain: участники, команды, осмысленные штрафы, уникальность событий/пакетов, производительность. `main`, v0.8.4 и Launcher не изменены.



## BUGARE #93 — безопасная пользовательская диагностика недостающих участников

В dev QA `REPLAY STUDIO` введена кнопка **«Скопировать QA»** в верхней шапке; по явному нажатию пользователя копирует в буфер небольшой JSON технической диагностики. Никаких raw UDP, путей файлов, UID сессии, имён участников, команд, названий профилей или иных персональных данных в JSON не входит. Включены только тип сессии/трасса, индекс управляемой машины, причина отсутствия Participants, число проверенных снимков/имён и количество событий по кодам, а также **не более 30** первых типизированных событий с относительным временем, UDP-индексами машин и sequence ID. Это позволяет отличить отсутствие `Participants #4` от противоречий в метаданных исходного Bahrain и проверить повторяемость сигналов, не пересылая ~875 МиБ SQLite. Работает на готовом in-memory worker snapshot, **не открывает SQLite/не делает новых файлов и не отправляет ничего автоматически**. Ожидается ручной QA исходного Bahrain и P0 пока OPEN.



## BUGARE #93 — Bahrain QA: player index 21 vs participant validity (15.12.2026)

**User-supplied redacted QA v1:** Race / Bahrain, playerCarIndex=21, three verified Session snapshots and three Participants snapshots, 20 participant names; pilot+team UNKNOWN. This does **not** prove m_numActiveCars=20, only that 20 names could be validated by the existing decoder. Official EA 2026 UDP allows **24 car slots**, but Participants validity is constrained by `m_numActiveCars` (range 0–24). New unit tests prove that player index 21 is accepted when `numActiveCars>=22`, but rejected when `numActiveCars=20`. Under no circumstances silently promote bytes in a slot beyond `m_numActiveCars` into verified driver/team data.

**Redacted QA extension** (same `Скопировать QA` user-triggered button, no extra SQLite scanning or automatic upload): output `participants_active_counts` from all sampled #4 packets; number of samples in which player index is in active range; count of samples containing non-empty name bytes in player slot even when outside active range (diagnostic-only, never identity). A targeted **05:10–05:15** focus shows event counts, distinct raw car indices and up to 30 source event rows; still no driver names, session UID, profile, source database bytes or filesystem paths. The original source reports **990 OVTK, 618 SPTP, 40 COLL, 8 PENA, 7 SCAR, 2 RTMT + three finishing/summary messages**; these are processed packet messages, not unique racing actions. No assumption that 8 earlier speed traps were duplicates until real focus data is inspected.

**Acceptance gate:** user reruns QA on same Bahrain, shares redacted v2 JSON and verifies new passport reason; exact database file remains untouched. Follow-up fixes depend on real active counts and focused event evidence. G3.3C / #93 NOT USER PASS, PR #81 Draft, main/v0.8.4/Launcher unchanged.



## BUGARE #93 — Bahrain real-archive QA: active Participants + journal exclusion (15.12.2026)

**Owner redacted Bahrain diagnostic:** `player_car_index=21`, `participants_active_counts=[22,22,20]`, `player_index_within_active_samples=2`, `player_slot_name_present_samples=3`, three same-session Participants snapshots. Previous overly strict player-identity consensus rejected all three snapshots as soon as the late `m_numActiveCars=20` snapshot had `21 >= 20`, even though the earlier two snapshots **legitimately included index 21**. This dev change computes player/each-car consensus **only over snapshots where that specific index is within the active range**. The late out-of-range record is *not proof of a name mismatch* and is never read as authoritative identity. Two in-range snapshots must still agree; an in-range name/team conflict or no valid observations yields `Не определено`. Same UID/player index and source provenance guards still apply. The actual Bahrain driver/team may now be recovered; it MUST be verified by owner before acceptance.

**Owner UX decision: REMOVE SPTP (Speed Trap) from race-event journal**, including «Последние 40», «Только важные», advanced full-history search, category menu, digest and user-visible event timeline. Speed-trap remains a verified source message in `CleanEventMarkers090.markers` and the read-only original source and is retained for **explicit QA diagnostics/future speed analytics**; the visible journal instead uses `journal_markers` and excludes `SPTP` in all its query methods. This prevents technical trap measurements from displacing meaningful race incidents in the last-40 window. Eight source SPTP messages between 05:10 and 05:15 have **eight distinct UDP car indices** (2,6,8,10,11,14,16,20); none are pit stops. Counts 618 SPTP, 990 OVTK etc are source messages, NOT unique pit stops/overtakes. No source data deleted.

**Tests and acceptance:** new regression for Bahrain 22→22→20 player21, conflict among two valid observations, correct empty/fail-closed behavior, preserved source SPTP but not UI, 618-sample journal bound, advanced search/menu exclusion, redacted diagnostic preservation. Full Windows/Linux unit + packaged Windows QA and Visual Preview must pass on final HEAD. **G3.3C USER QA / P0 #93 remain OPEN** pending actual pilot/team validation and later verified pit-stop events. Main, signed v0.8.4 and Launcher unchanged.

