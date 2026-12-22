# Setup Engineering — F1 25 2026 and future games

**Architecture requirement added 2026-12-12; updated 2026-12-22.** Status: approved for ARE 0.9.4 Foundation and 0.9.5 Intelligence; NOT implemented in 0.9.3. This document describes the planned in-session setup coach, not an already functioning feature.

## Product goal

During FP1/FP2/FP3 and other appropriate sessions, the personal engineer must use *actual telemetry and a known car configuration* to help the user find a setup for their **track, career save, car-spec revision, regulation/physics build, weather, driving style and objective**. The engineer should explain a hypothesis, suggest a small reproducible test and remember evidence. The word “ideal” must mean **best observed among tested alternatives for the chosen objective**, not proof of a universal global optimum.

Career car upgrades affect comparability. Do not mix setup outcomes across different car revisions or games without explicit caveats.

## F1 25 / 2026 Season Pack: adjustable setup areas

The game's visible setup menu has 6 setup groups and approximately 20 editable setup parameters, plus separate fuel load. UI labels/limits are **game/version dependent**; confirm allowable min/max and step values against the actual 2026 in-game screen or verified packet. Do not make up exact numeric ranges for unobserved values.

| Group | Parameters (20 total) | Experimental hypotheses |
| --- | --- | --- |
| Aerodynamics (2) | front wing; rear wing | straight speed vs cornering downforce, aero balance, high-speed response |
| Transmission (2) | on-throttle differential; off-throttle differential | traction out of slow corners; rotation/stability on entry and under lift |
| Suspension Geometry (4) | front camber; rear camber; front toe; rear toe | lateral grip, turn-in, tyre thermal/wear trends |
| Suspension (6) | front suspension; rear suspension; front anti-roll bar; rear anti-roll bar; front ride height; rear ride height | kerb compliance, body control, balance, ride height/bottoming indicators |
| Brakes (2) | brake pressure; front brake bias | braking consistency, front/rear lockup risk, stability |
| Tyres (4) | front-left; front-right; rear-left; rear-right pressure | inner/surface temperature balance, wear, race-stint stability |
| Separate | Fuel Load | used for fair comparisons and planning; not part of the 20 main setup settings |

The user's illustrative screenshot shows **Suspension: front suspension 37, rear suspension 19, front anti-roll 15, rear anti-roll 9, front ride height 23, rear ride height 50**. These six values are **only a screenshot example**, NOT the user's live or preferred setup. The visible screenshot slider limits are not automatically universal across games.

**Engine braking caveat**: A UDP setup struct and some external databases include an `engineBraking` field, often 50%, while the current F1 25 in-game editable menu appears not to expose engine braking. Do not generate “change engine braking” instructions unless a supported game adapter explicitly confirms that editable control. Similarly, ballast and internal metadata may be present in UDP without an editable menu control.

**2026-specific context**: Active Aero / Overtake Mode affect driving and strategy, but should not be misrepresented as two static wing sliders. Physics/ruleset and patch may change which setup works best.

## Data pipeline

```text
GameAdapter / UDP decoder (packet id=5 Car Setups, 2026 format)
   + SessionContext (FP/Q/Race, track, weather, rules, game mode)
   + CarSpecSnapshot (career save, team, driver, R&D revision, equal-car setting)
   + Telemetry (lap/sector time, throttle/brake/steer, speeds, corner position,
                tyre surface/inner temp & wear, fuel, ERS, slip if valid)
   + Trial metadata (practice run ID, user objective, dry/wet, assist settings)
       ↓
SetupSnapshot (exact observed values + timestamp + source + validation)
       ↓
Clean comparable RunSummary (lap matching, sectors/segments, tyre/fuel/track controls)
       ↓
Hypothesis & ProposedChange (1–2 adjustable controls + reason + expected tradeoff)
       ↓
User tests in F1 manually; record changed setup and new clean run
       ↓
Evidence review: improve/regress/insufficient evidence → personal engineer memory
```

**Availability notes**:
- EA's 2026 specification lists **Car Setups packet 5** with 24-car payload and fields for wings, differential, camber/toe, suspension, ride heights, brake pressure/bias and 4 tyre pressures; additional setup fields may not map to editable controls. Verify byte offsets, stride, game version and packet length from the original 2026 specification and test on the user's actual PS5 before calling setup acquisition “working”.
- ARE 0.9.3 currently does **not decode packet 5 into UI/setup store**. The existing recording retains raw packets, but setup packet presence and integrity must be checked on real archives. If packets were not emitted, no reconstruction or implied settings.
- A game only provides partial signals for cause and effect: e.g., tyre temperatures are measurable, but the reason for sliding may be driving input, fuel load, wear, aero balance or surface conditions. No certainty without comparable runs.
- A read-only LAN telemetry client **cannot automatically write a chosen setup to the PS5**. The profile-named engineer gives instructions for manual changes, optionally producing an exact values list.
- Setups can be restricted or locked during events (including parc fermé); the coach must detect or let the user indicate whether changes are permitted.

## Repeatable FP experiments

1. **Baseline**: identify game build, regulations, career & vehicle revision; capture a validated full setup snapshot and conditions. Tag the objective: Qualifying, Race, Tyre Life, Wet/Stability, or Custom.
2. **Measure**: require several representative clean laps, preferably comparable fuel, tyre compound/set, track evolution and weather. Eliminate invalid/flashback/traffic/SC/pit/in-out laps. Separately report best clean lap, median race pace, sector loss, tyre delta and variability.
3. **Diagnose**: classify observation, not certainty (understeer slow/high-speed, oversteer on throttle/off throttle, lockup, kerb instability, temperatures). Explain alternative causes. Never infer a precise setup change from a single dirty lap.
4. **Propose**: change at most 1–2 editable parameters per test, within confirmed menu limits and increments; specify expected direction of effect, potential cost and a reversal plan. Baseline stays immutable.
5. **Validate**: compare matched run groups, quantify time difference with noise/small-sample caveat and changes in stability/wear. Distinguish driving technique improvements from tune effects; don't claim causality from one faster lap.
6. **Preserve**: record setup A/B versions and annotations in the profile's track/car/physics context. Produce qualifying and race recommendations separately with confidence and measurements.
7. **Learn**: memory stores tested parameter change, result, track section, car rev, telemetry source ID, tyre/fuel/weather controls, confidence. A new R&D upgrade or new game starts a new calibration group.

### Prototype engineer message (illustrative, not measured)

> «На выходе из медленных поворотов заметны повторные потери тяги. Это может быть техника газа или настройки дифференциала. Давай попробуем один небольшой шаг в настройке дифференциала на газу, затем проедем сравнимую серию. Если ухудшится стабильность или темп — вернём прежнее значение».

An actual recommendation must specify **exact supported step and verified telemetry evidence**, not guessed numbers.

## Future UI modules

- `Setup Laboratory`: live detected setup and read/write status (UDP reading only); A/B configuration versions; chosen objective, car context, run metadata, comparison, hypothesis, user confirmation, before/after graphs.
- `Weekend Planning`: FP test programme → Q baseline / Race baseline; planned tests adjusted for remaining FP time.
- `Setup History`: profile → game/build/ruleset → career save → car revision → track/weather → setup variants → run metrics → verdict.
- `Engineer Dialogue`: ask “Почему меня срывает на выходе из T10?”, “Предложи сетап для квалификации”, “Как изменился баланс после обновления шасси?” and receive bounded, cited answers.
- `Safety`: no unverified automatic setup writes, no recommendation of controls absent in UI, no claims of equivalence across versions, explicit sample-size labels.

## Acceptance and engineering tests

1. Decode full 2026 UDP packet-5 setup for player on synthetic *and real* buffers; compare every visible setting with actual game UI, validate endianness and file sizes; handle partial/old/new format safely.
2. One profile, two careers for same team and differing car specs: setup experiments never merge in the wrong vehicle revision.
3. Same circuit, 2025 cars versus Season Pack 2026: don't silently reuse calibrated values as if physics identical.
4. Setup A/B tests: controlled fuel, tyre, weather and clean laps, proper exclusions for Flashback, in/out and traffic.
5. Thin/noisy evidence: show “недостаточно данных”, not “оптимальный сетап”.
6. Wet/rain/standing water and changing track grip: reject invalid comparison; separate dry/wet variants.
7. Changes locked due to event/parc fermé: no advice to move unavailable knobs now.
8. Save/export/import per profile, preserve unchanged raw recording, preserve prior setup versions across updates and rewind.
9. Actual PS5 FP/Q/Race user acceptance and regression on existing Bahrain/Antonelli archives. **No new test races requested at design stage.**

## Sources and evidence checked on 2026-12-12

- EA: https://help.ea.com/ru/articles/f1/f1-25/car-setups-guide/
- EA: https://www.ea.com/games/f1/news/f1-25-2026-season-edition-tips-and-tricks
- EA official F1 25 2026 Season Pack UDP specification: https://forums.ea.com/blog/f1-games-game-info-hub-en/ea-sports%E2%84%A2-f1%C2%AE25-2026-season-pack-udp-specification/12187347
- Community UDP parser for structural cross-check: https://github.com/MacManley/f1-26-udp
- Independent setup overview: https://driverdojo.app/f1-25-setup-guide.html

**Scope at document update:** requirements and data availability research only. No app code, telemetry parsing or Windows installation was altered.


# Утверждённый план 0.9.4 (22.12.2026)

[SETUP LAB & WEEKEND ENGINEERING (#172)](https://github.com/OldDubcev/AI-Race-Engineer/issues/172)

Утверждено владельцем 22.12.2026. Цель ARE 0.9.4 — SETUP LAB & WEEKEND ENGINEERING, обязательный базовый функционал v1.0. Не реализовано на момент постановки.

## Продукт
Отдельный SETUP LAB для подготовки машины; единый инженер в LIVE ANALYTICS озвучивает рекомендации, RACE ANALYTICS оценивает итог, REPLAY STUDIO предоставляет доказательства. Имя инженера задаёт пользователь при создании профиля; Руслан — только название голосовой модели Voice Engine 1.0.0, не имя персонажа. Не хардкодить имя пилота или инженера. Не создавать второй UDP receiver, AI engine или голосовой движок.

## План
- [ ] SE-1: аудит реальных SQLite, декодер Car Setups (packet 5), проверка 20 редактируемых параметров, формата 2025/2026, владельца, freshness, диапазонов/шагов по фактическому меню.
- [ ] SE-2: расширенные Motion/Motion Ex/Car Telemetry, валидированные каналы динамики; отсутствие поля = unknown.
- [ ] SE-3: дистанционное сопоставление кругов, фазы поворотов и чистые серии.
- [ ] SE-4: диагностика understeer/oversteer, тяги, блокировок, поребриков, шин; отличать признаки от причин, учитывать стиль пилота.
- [ ] SE-5: инженерная база знаний по 20 параметрам, ограничения и компромиссы, версия игры/физики.
- [ ] SE-6: конкретные гипотезы, текущее/предложенное значение, допустимый шаг, evidence, confidence, ожидаемый эффект/риск; 1–2 изменения за эксперимент, только вручную в игре.
- [ ] SE-7: интеграция с существующим радио (приоритеты, TTL, revalidation, не отвлекать на быстром круге, гараж/боксы).
- [ ] SE-8: A/B серии, контроль топлива, шин, погоды, трафика, повреждений, Flashback; сравнение темпа, стабильности и деградации; недостаточно данных — честный отказ.
- [ ] SE-9: Setup Memory — версии сетапов и результаты по профилю, карьере, машине/R&D, трассе, погоде, версии игры; история и переносимость.
- [ ] SE-10: ML/персонализация — ARE ML LAB #168, параллельное исследование, не блокирует 0.9.4/v1.0.
- [ ] Weekend Context: связь FP1/FP2/FP3, sprint, qualifying, race между session UID, изоляция разных уик-эндов, профилей и карьеры; сокращённые/пропущенные сессии.
- [ ] Parc Fermé Controller: фактический игровой режим, правила и стадия, разрешения для каждого параметра, момент блокировки/следующее окно. Проверить F1 25 Season Pack 2026 на PS5, включая sprint, отключённый parc fermé, неизвестный статус. Не переносить автоматически реальный регламент FIA в игру. Unknown — не рекомендовать изменение как доступное; отложить до подтверждённого окна. Проверка при генерации и озвучке.
- [ ] SETUP LAB UI: текущий сетап и источник, стадия, статус ограничений, доступность каждого параметра, рекомендации, A/B, итоговый брифинг перед блокировкой. Не показывать произвольные оценки 0–100 как измеренные.
- [ ] FP1 baseline; FP2 длинные серии и A/B; FP3 короткие серии/квалификационный темп и финальный компромисс под гонку; Q/Race — только доступные регулировки, стратегия; после гонки — оценка опыта.
- [ ] QA: синтетические и реальные пакеты, сопоставление всех полей с UI игры, смена профиля/карьеры, Flashback, потеря UDP, переход сессий/уик-эндов, запрет советов при блокировке, старые записи, Windows EXE, signed update/rollback, физическая PS5. Основной ПК i5-12400 / RTX 4060 8 GB / 32 GB RAM; CPU fallback.

Не гарантировать оптимальный сетап: лучший из сопоставимых проверенных вариантов. Не выдавать пример 60→55% за подтверждённый шаг или результат. Сохранить предыдущую спецификацию docs/SETUP_ENGINEERING.md. Связано с #86 #88 #144 #168. Следующие цели: RACE ANALYTICS/Q&A, архитектурная чистка и v1.0; конкретные номера после 0.9.4 не фиксировать без отдельного согласования.

## Approved release split (22.12.2026)
0.9.4 Foundation: SE-1/2, Weekend Context, Parc Fermé Controller, setup snapshot/history and read-only UI. 0.9.5 Intelligence: SE-3–8, evaluated A/B history and briefing; SE-9 split between both releases, SE-10 independent ML LAB. No unverified setup recommendations in Foundation. See [release plan](../ROADMAP.md) and [personal learning contract](ARE_ML_LAB_ROADMAP.md).
