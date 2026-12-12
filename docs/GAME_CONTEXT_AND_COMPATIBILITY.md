# Game Context, Career State & Future F1 Compatibility

**Архитектурное дополнение к Profile Foundation — 12 декабря 2026.**
**Статус:** проектное решение, **не реализовано** в AI Race Engineer v0.5.1. Не менять текущие SQLite или пользовательский интерфейс до отдельной тестируемой реализации.

## 1. Зачем разделять профиль, карьеру, болид и физику игры

Один реальный пилот и один личный инженер могут управлять разными машинами, командами и игровыми персонажами. Та же команда в Career и Grand Prix не гарантирует одинаковую производительность; машина в одной карьере развивается после R&D, бывает модернизирована индивидуально для выбранного пилота и имеет собственный setup. Карьерные сезоны продолжают изменять контекст независимо от календарной даты.

**Семантическая иерархия**:

```text
profile_id (человек)
 └─ engineer_id (собственный личный инженер; общая личная история)
     └─ game_context_id (F1 25 / F1 25 2026 Pack / будущая игра; физика и правила)
         ├─ career_save_id / campaign_id (отдельный слот Driver Career/My Team)
         │   └─ championship_season_id (игровой сезон, может продолжаться после 2026 года)
         │       └─ weekend_id → session_id (FP, Q, Sprint, Race)
         └─ standalone_event_id (Grand Prix, Time Trial, Multiplayer и т. д.)
             └─ session_id
                  └─ car_snapshot_id (team, controlled_driver, upgrade revision, setup, performance mode)
```

Индивидуальная история инженера объединяет **профиль**; математические модели машины и стратегия получают **жёсткие фильтры по game_context, physics/ruleset, career_save, vehicle revision и условиям**. Нельзя считать, что любое улучшение результата — это рост навыка пилота.

## 2. Что F1 25 2026 реально даёт через UDP

В опубликованной спецификации F1 25: 2026 Season Pack (см. ссылки ниже) описаны:

- Заголовок: `m_packetFormat` (2026), `m_gameYear`, major/minor версии игры, `m_sessionUID`, `m_playerCarIndex`. **Версия UDP не равна году или названию новой игры**.
- Session: `m_gameMode`, `m_sessionType`, `m_trackId`, `m_formula`, `m_aiDifficulty`, `m_equalCarPerformance`, `m_ruleSet`, `m_seasonLinkIdentifier`, `m_weekendLinkIdentifier`, `m_sessionLinkIdentifier`, `m_weekendStructure`, настройки ассистов, погодные/SC/VSC поля.
- Participants: `m_teamId`, `m_driverId`, `m_name`, `m_myTeam`, `m_raceNumber` и другие атрибуты на индекс машины.
- Car Setups packet: фактические параметры setup. Car Status / Damage / Telemetry / Tyre Sets, и отдельный packet 16 (Car Telemetry 2) для Active Aero / Overtake / признака регламента 2026.
- Time Trial dataset: `m_equalCarPerformance`, `m_customSetup` и ассисты; набор доступных полей различается по режимам.

**Критический пробел:** это НЕ API чтения игровых карьерных сохранений. Надёжный уникальный ID конкретного слота карьеры, установленное дерево R&D, рейтинг аэродинамики/шасси/силового агрегата и список обновлений конкретного пилота *не подтверждены как доступные UDP-поля*. `m_techLevel` в Participants относится к F1 World, не следует трактовать его как уровень R&D болида в карьере. Идентификаторы season/weekend/session link помогают группировать события, но до испытаний на реальных карьерных слотах **не считать их безусловно уникальным идентификатором карьеры**.

**Надо проверить на реальной PS5/записях:** значения gameMode ID для 2026 Driver Career, My Team и GP, корректность season links после сохранения/перезагрузки, смена driver/team, равная производительность, 2026Regulations, сетевые/сессионные вариации и доступность setup. Парсер v0.5.1 пока извлекает далеко не все эти поля.

## 3. Механика автоматического определения (с подтверждением при сомнении)

1. `GameAdapter.detect(raw header)` определяет семейство парсера по *packet format + version + validated packet lengths*, с отказом или raw-only при неизвестном формате.
2. `SessionContextResolver` собирает доказательства: `m_gameMode, m_sessionType, season/weekend/sessionLink, track, formula, controlled player index, participant team/driver, equalCarPerformance`.
3. `CareerContextMatcher` сопоставляет обнаруженное с **подтверждённым владельцем career_save_id**. Если связка сомнительна или найдено несколько подходящих карьер, показываем однократное понятное уточнение: «Это карьера A, карьера B или отдельный GP?» — без угадывания.
4. После подтверждения сохраняем `context_id` и provenance; последующие сессии с согласованным набором стабильных признаков привязываются автоматически. Изменение игры, команды, игрового персонажа, режима, года правил или ключа карьеры фиксируется отдельным событием.
5. Владельцем остаётся прежний `profile_id`; инженер продолжает общение, но модели износа/темпа не перенастраиваются на чужой болид автоматически.
6. Текущая сессия сохраняет **снимок контекста на момент старта и изменений во времени**, а не перезаписывает историю после очередного апгрейда.

**Реальный календарный год != игровой сезон != год регламента != год названия игры.** Например: 2027 год на часах, игра F1 25, пакет 2026, сохранение карьеры со своим игровым 2028-м сезоном; все четыре поля хранятся отдельно.

## 4. Car Evolution — как учитывать R&D

Создать `CarSpecSnapshot` с:
- `car_spec_id`, `career_save_id|standalone_event_id`, `team_id`, `controlled_driver_id`, `effective_from_session_id`, `vehicle_revision`;
- `setup_id` и фактическими параметрами setup, если они подтверждены UDP;
- `performance_mode` (equal / realistic / unknown), `regulations_profile_id`, `physics_profile_id`, `game_build`;
- необязательными `rd_aero, rd_chassis, rd_powertrain, rd_durability`, `facility_level`, `upgrade_events` и `upgrade_recipient_driver`; их значения **unknown**, пока не подтверждены пользователем/проверяемым импортом;
- для каждого поля: `source = udp|user|derived|unknown`, `observed_at`, `confidence`. Не выдавать оценку модели за факт из меню R&D.

**UX без лишних опросов:** при открытии новой карьерной сессии программа сама определяет режим, команду и пилота. Только при обнаружении существенного контекстного изменения может ненавязчиво предложить «У машины появились обновления? [Нет] [Есть] [Не знаю]». В будущем можно прикреплять **добровольный** скриншот R&D/ручную заметку; без доступа к PS5 save data не заявлять автоматическое чтение точных деталей. Отсутствие ответа не препятствует записи — изменение помечается как неизвестное, снижается уверенность рекомендаций.

**Тонкость My Team 2.0:** EA прямо указывает, что owner выбирает одного из двух пилотов на уикенд, а новые компоненты могут выпускаться одному пилоту раньше второго. Поэтому `team_id` недостаточен: `car_spec` должен учитывать **конкретный автомобиль/получателя обновления**.

## 5. Стратегия сравнения истории

- **Максимальная сопоставимость:** тот же регламент/игровая физика + версия машины + трасса и конфигурация + режим performance + тип резины/состояние трассы + сходные условия. Сопоставлять после учёта fuel/tyre/temperature/SC и setup.
- **Тот же карьерный слот, другая ревизия:** сохранять общую историю, но маркировать обновление машины и не приписывать весь рост скорости пилоту.
- **Тот же профиль, другой GP/карьера:** переносить навыки/предпочтения инженера, но НЕ напрямую нормы темпа, ERS, degradation и pit-time.
- **2026 vs новая игра 2027:** общая биография и память остаются; конкретные модели физики и рассчитанные калибровки раздельны, пока сравнение не валидировано.
- При отсутствии контекста: не строить ложные точные выводы; показывать «режим/развитие машины не подтверждены — сравнение предварительное».

Пример правильной реплики: «В этой карьере после ГП Японии установлены подтверждённые аэродинамические обновления. В Барселоне ты быстрее на 0,4 с, но часть прироста может объясняться развитием машины; отделить вклад без сопоставимых условий пока нельзя». Это **условный пример**, не реальная телеметрия.

## 6. Game/Protocol Compatibility Layers

Разделить пять независимых уровней:

```text
UDP UDPFormatAdapter(2025 | 2026 | future unknown)
 → CanonicalTelemetry(data, source, confidence, normalized units)
 → GameSessionAdapter(game_id + patch + ruleset + gameMode + sessionType)
 → CarContextResolver(career save + team/driver + car revision + setup)
 → StrategyModel(regulation/physics-specific) + EngineerMemory(profile-specific)
 → UI / Replay / Briefing / Debrief
```

- **Parser plugins**: каждый поддерживаемый пакет формат/версия с собственными проверками размеров, endianness, полей и golden UDP fixtures. Не переписывать старый парсер при выходе нового.
- **Physics/Regulation profiles**: 2025 DRS / 2026 Active Aero + Overtake — разные способы управления энергией и аэродинамикой; будущие 2027+ profile ids добавляются после изучения реальной игры.
- **Versioned metadata**: `game_id, game_build, content_pack, udp_format, packet_version, realworld_regulation_year, ingame_season_year, physics_model_version`; без догадки по календарю ПК.
- **Feature capabilities**: адаптер объявляет, доступны ли значения `active_aero, overtaking_state, setup, tyre_sets, mode_id, career_linkage`; если нет — выключаем функцию и объясняем причину.
- **Raw packets are immutable**; старые записи доступны через соответствующий адаптер; новая версия может переобработать историю **с сохранением старого результата** (versioned calculation result).
- **Unknown future release**: raw-only / «формат не поддержан», безопасное сохранение, обновление адаптера через подписанный релиз, автоматические тесты + реальная проверка; не пытаться декодировать новый пакет как 2026 наугад.
- **Обновление game patch** может менять физику и R&D баланс внутри одной игры. Поэтому `game_build` и `physics_profile` сохраняются отдельно от v0.x.y нашего приложения.

## 7. Схема реестра (проектная, миграция отдельно)

```text
profiles(profile_id, ...)
engineers(engineer_id, profile_id, ...)
game_contexts(game_context_id, game_id, content_pack, game_build, udp_format, physics_profile_id, ...)
career_saves(career_save_id, profile_id, game_context_id, display_name, confirmed, ...)
championship_seasons(championship_id, career_save_id, in_game_season, ...)
weekends(weekend_id, profile_id, career_save_id NULL, link_id, track, ...)
sessions(session_id, profile_id, game_context_id, career_save_id NULL,
         season_link, weekend_link, session_link, game_mode, session_type,
         player_car_idx, game_session_uid, car_spec_id, started_at, ...)
car_specs(car_spec_id, profile_id, career_save_id NULL, team_id, driver_id,
          revision, effective_at, setup_id, equal_performance, ...)
car_upgrade_events(car_spec_id, source, category, recipient_driver_id, ...)
derived_metrics(metric_id, session_id, model_version, car_spec_id, value, confidence, ...)
```

**Ключи** `profile_id, career_save_id, game_context_id` — собственные UUID приложения; значения UDP являются **наблюдаемыми внешними атрибутами**, а не единственным ключом владения. Не путать `gameSessionUID` с человеческим профилем. В каждый session записывать provenance/validation status и первичный game context.

## 8. План интеграции по релизам

- **v0.6.0 Profile Foundation**: UUID-профили и инженеры, профильный архив и экспорт, каркас `game_context` + `career_save`, запись наблюдаемых raw identifiers в метаданных (без выдуманной идентификации R&D), wizard, проверка двух карьер и отдельного GP; старые SQLite не переписывать.
- **Следующий этап Context Intelligence**: декодирование и тесты всех относящихся к контексту полей UDP 2026, автоматическая проверка смены режима/команды/игрового сезона/смены пилота в My Team, интерфейс уточнения неоднозначной карьеры, ручной журнал развития болида.
- **Car Evolution + Advanced Strategy**: сопоставление по ревизии машины, setup и регламенту; адаптация моделей износа/темпа/ERS и оценка достоверности после R&D.
- **Game Adaptation 2027+**: новый адаптер только после официальной UDP спецификации или реальных тестовых пакетов; без потери старых карьер, памяти и Replay. Новая игра не гарантирует сохранение форматов EA.

### Приёмочные сценарии

1. Один профиль/один Владимир: Career Red Bull → GP Williams → обратно Career. Контексты не смешиваются; Владимир помнит обе сессии.
2. Два сохранения Driver Career за одну команду: из-за неуникальности team/driver должны оставаться разными `career_save_id`.
3. My Team: один team_id, два разных контролируемых водителя, обновления ставятся одному — две ревизии машины/достоверности без смешивания.
4. В одной карьере после R&D upgrade: прежний CarSpecSnapshot неизменен, следующий получает новый id. Сравнение темпа маркирует upgrade.
5. «Equal cars» GP и «Realistic» Career не смешиваются в калибровке.
6. В 2027 году игра остаётся F1 25 2026 Pack; игровой год/карьера продолжаются. Профиль не переключается из-за даты Windows.
7. Новый формат UDP: неизвестные поля/размеры не проходят за 2026, Replay старых записей работает; в случае поддержки нового формата устанавливается отдельный адаптер.
8. Импорт старого Bahrain/Antonelli: если режим/сохранение невозможно доказать, `unknown` и ручное подтверждение. Записи неизменны.
9. Отсутствует UDP/карьерный upgrade state — не выдавать коэффициент развития машины за известный факт.
10. Восстановление профиля на другом ПК сохраняет Context/Car revision/memory независимо от локального пути.

## 9. Setup snapshots and experiments (new requirement)

The `CarSpecSnapshot` distinguishes **R&D upgrades / car hardware** from **adjustable track-specific setup**. Within the same car revision one may keep multiple `SetupSnapshot` variants for FP, Quali, Race and Wet, with raw UDP packet 5 values, detected session, tyre/fuel/track/weather, controlled pilot, stated test objective and confidence. Attach setup A/B evidence to the exact car revision, physics profile and track; retain old revision history on upgrade. No absolute best setup claim without repeated comparable trials.

The in-game menu shows 20 main adjustable parameters in six categories, with Fuel Load separate. `engineBraking` may exist in data structures but not be a user-adjustable control; actual UI capability governs advice.

**New detailed design:** [Setup Engineering](SETUP_ENGINEERING.md).

## 10. Проверенные внешние источники (исследование 2026-12-12)

- Официальная EA: [2026 Season Pack FAQ](https://www.ea.com/games/f1/f1-25/faq), [Features Deep Dive](https://www.ea.com/games/f1/f1-25/news/f1-25-features-deep-dive), [My Team 2.0](https://www.ea.com/games/f1/f1-25/news/f1-25-career-deep-dive).
- EA, анонс от 18.11.2025: [2027 new EA SPORTS F1 game](https://www.ea.com/games/f1/f1-25/news/f1-franchise-announcement). Не считать будущий бренд `F1 27` или протокол подтверждённым.
- EA Forums: [F1 25: 2026 Season Pack UDP specification](https://forums.ea.com/blog/f1-games-game-info-hub-en/ea-sports%E2%84%A2-f1%C2%AE25-2026-season-pack-udp-specification/12187347). Публикация спецификации найдена, но исходный полный документ требует отдельной проверки.
- [MacManley community transcription of 2026 UDP spec](https://github.com/MacManley/f1-26-udp), используется только для первоначального перечня полей. **До реализации проверить каждый offset/enum по первичному EA SDK и реальным пакетам на PS5**.

**Изменение только документации:** проверок нового кода/поддержки разных игр нет, пользовательская v0.5.1 остаётся без изменений.
