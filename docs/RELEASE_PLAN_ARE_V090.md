## CI cost-guard — 12 декабря 2026

**CI-001 #60:** GitHub account-level Actions budget $0.00 shows **Usage blocked** (confirmed by user's GitHub Settings screenshot). PR #58–61 jobs failed before runner allocation, and did **not** execute source tests. This is separate from application code defects. **Do not publish 0.9.0 based on these jobs.**

Proposed [CI guard PR](https://github.com/OldDubcev/AI-Race-Engineer/pulls): `.github/workflows/tests.yml` will cancel obsolete in-progress workflow runs in the same PR, skip docs-only PRs, and run Linux/Windows unit jobs for drafts. The expensive Windows bundled EXE smoke runs only when a PR is marked **Ready for review** or a developer explicitly uses **Actions → Updater unit tests → Run workflow** on the integration branch. This does **not** remove any release gate: packaged Windows EXE smoke is still mandatory before merge/release. Both unit jobs have an 8-minute timeout; the full EXE smoke has an 18-minute timeout (each subprocess has its existing internal timeout).

**Owner action:** Review the account-level Actions budget: $0 hard-stop, included compute usage, payment method and spending policy. Do not remove budget or enable unlimited billing without explicit agreement. A nonzero hard-capped limit may enable paid usage: disclose cost before applying. Do not turn private repo public or host runner on personal Windows laptop as a billing workaround.

**Note:** the number of workflow runs (287/day) is not the same as billable minutes. Evaluate actual Actions usage dollars/minutes in billing dashboard. After budget resolution, run one **manually initiated** build on the integration head and verify all jobs actually executed.

---

# AI Race Engineer (ARE) 0.9.0 — Visual & Intelligence

**Статус:** scope утверждён пользователем 12 декабря 2026, **только планирование**. Код ARE, Launcher, подписи, сборки и версии не меняются. [Релизный трекер #50](https://github.com/OldDubcev/AI-Race-Engineer/issues/50).

## 1. Контекст и именование

Текущая опубликованная версия приложения — **AI Race Engineer (ARE) 0.8.4**. Поставка проекта `2026.12.12.1` содержит **AI Race Launcher EXE 1.8.1**. Версия приложения, версия лаунчера и номер поставки проекта независимы. Цель **ARE 0.9.0** — согласованный функциональный релиз, а не выпущенный бинарник и не тег текущей поставки.

После приёмки 0.8.4 пользователь отправил **23 PASS / 5 FAIL / 15 N/A** (43 проверки). Отмечены нерешённые вопросы: всплывающее окно командной строки (BUG-012 #14), качество бренда/иконок и ярлыка (#30/#37), а самообновление frozen Launcher EXE (#23) не входит в текущую поставку. Replay bookmarks пользователь решил убрать (FEAT-013 #44), при сохранении данных и ZIP v3-совместимости.

## 2. Утверждённый функциональный состав

| Направление | Issue | Что получит пользователь | Граница объёма |
|---|---|---|---|
| Полноценный фирменный интерфейс | [FEAT-012 #41](https://github.com/OldDubcev/AI-Race-Engineer/issues/41) | Настоящий визуальный редизайн ARE с утверждённым монограммным логотипом и согласованными макетами | Сначала макеты и пользовательское одобрение, потом код; не выдумывать новые функции из макетов |
| Сравнение двух кругов | [FEAT-014 #45](https://github.com/OldDubcev/AI-Race-Engineer/issues/45) | Сопоставление времени, дистанции, скорости, газа, тормоза и доступного ERS | Только совместимые завершённые круги и подтверждённые поля; не «идеальная траектория» |
| Темп и стабильность | [FEAT-015 #46](https://github.com/OldDubcev/AI-Race-Engineer/issues/46) | Лаптаймы и изменение темпа по гонке/stint, лучшая/средняя скорость темпа и разброс | Отдельные in/out laps, пит-стопы, Flashback, missing packets |
| Разбор после финиша | [FEAT-016 #47](https://github.com/OldDubcev/AI-Race-Engineer/issues/47) | Offline debrief по фактической записи гонки | Никаких недоказанных событий, причин, советов и подтверждений финиша |
| Шины и температура | [FEAT-017 #48](https://github.com/OldDubcev/AI-Race-Engineer/issues/48) | Графики подтверждённых шинных температур/износа, сравнение stint | Факты отделены от оценок; нет фальшивого прогноза ресурса |
| Карточка заезда | [FEAT-018 #49](https://github.com/OldDubcev/AI-Race-Engineer/issues/49) | Контекст текущей сессии — трасса, режим, команда/машина, пилот | Неизвестное явно неизвестно; не смешивать карьерные save slots |

**Приоритет в рамках 0.9.0:** P0 — FEAT-012, FEAT-014, FEAT-015; P1 — FEAT-016, FEAT-017; P2 — FEAT-018 (включена пользователем, не опциональна без отдельного изменения scope).

## 3. Отложено, не реализовывать в 0.9.0

- **NEW-05 — интерактивный обзор Replay / новая шкала событий**, включая PIT/SC/VSC/OVERTAKE без проверенного источника; остаётся в долгосрочном ROADMAP, без реализации сейчас.
- **NEW-06 — история результатов пилота** / долговременная память и сравнение карьер; остаётся в ROADMAP.
- Также вне scope: локальная AI/LLM, голос Владимира, Setup Laboratory, полноформатная модель GP weekend, стратегия undercut/overcut и самостоятельное обновление frozen Launcher EXE (#23). Эти темы требуют собственных подтверждённых этапов.

## 4. Обязательные накопленные исправления и подготовка

Пользователь **дополнительно включил в ARE 0.9.0 исправления всех известных подтверждённых багов**, собранных к моменту планирования. Их нельзя автоматически считать исправленными на основании CI: требуется воспроизведение, тест и реальная приёмка. Полный учёт в [release tracker #50](https://github.com/OldDubcev/AI-Race-Engineer/issues/50) и [BUG_REGISTER](BUG_REGISTER.md).

| Код / пользовательский тест | GitHub | Приоритет | Действия для 0.9.0 |
|---|---|---|---|
| **BUG-012 / E01 FAIL** | [#14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14) | P0 | Найти источник чёрных окон при работе Launcher / GitHub CLI / Issue submission, устранить и перепроверить на Windows |
| **BUG-016** | [#43](https://github.com/OldDubcev/AI-Race-Engineer/issues/43) | P2 | Исправить неподходящую строку «Гонки не изменяются» при отправке отчёта, сохранить контроль отправки и приватность |
| **BUG-017 / F04 FAIL** | [#37](https://github.com/OldDubcev/AI-Race-Engineer/issues/37) | P1 | Качественные фирменные иконки/EXE metadata в Explorer, Taskbar и Windows 11 |
| **BUG-018 / G05 FAIL** | [#51](https://github.com/OldDubcev/AI-Race-Engineer/issues/51) | P1 | Ярлык актуального Launcher: правильный путь, рабочая директория, иконка |
| **F03 FAIL** | [FEAT-010 #30](https://github.com/OldDubcev/AI-Race-Engineer/issues/30), [FEAT-012 #41](https://github.com/OldDubcev/AI-Race-Engineer/issues/41) | P1 | Монограмма ARE в реально работающем GUI, единая идентичность EXE/Launcher |
| **Повторная регрессия установки** | [BUG #39](https://github.com/OldDubcev/AI-Race-Engineer/issues/39) | P1 | Не сломать переход 1.7 → 1.8.1 и fail-closed Ed25519-обновления |

**Не путать с ошибками:** G02 FAIL — отсутствующая по заявленному scope фича автоматического обновления frozen Launcher EXE; FEAT-001 #23 остаётся отдельно. Пункты N/A из приёмки 0.8.4 не подтверждены как ошибки. Issue #42 — тестовая отправка сообщения, не программный баг без дополнительной проверки.

**Сопутствующие работы и границы:**
1. [FEAT-011 #34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34) — сначала AS-IS/TO-BE архитектура, baseline CPU/RAM/UI/Replay и ADR без переписывания стеков ради моды.
2. [FEAT-013 #44](https://github.com/OldDubcev/AI-Race-Engineer/issues/44) — убрать UI закладок Replay и не создавать новые bookmark sidecars; не удалять личные записи и не ломать импорт/валидацию ZIP v3.
3. Подтвердить F1 25/2026 UDP поля и корректность сопоставления двух кругов; no-fabrication «Нет данных».
4. Согласовать скриншоты «0.8.4 → макет 0.9.0» до UI-кода; безопасность записей и обратная совместимость обязательны.
5. Если исправление Windows Launcher потребует нового frozen EXE, отдельно повысить **версию Launcher**, не выдумывая новый номер приложения; номер проектной поставки независимо. Изменения launcher бинарника подчиняются его собственному Windows QA.

**Ни один BUG не закрывается только по CI**: требуется actual user PASS после Windows 11 приёмки. Не исправлять обычные дефекты одиночными релизами без срочной причины; объединять в согласованную функциональную поставку.

## 5. Порядок реализации после отдельного старта работ

| Этап | Результат | Условие выхода |
|---|---|---|
| 0 — Архитектура и UX design gate | Замеры, перечень рисков, утверждённые макеты, карта верифицированных UDP-полей | Пользователь утвердил UI, методику обработки данных, тестовый архив |
| 1 — Аналитическое ядро | Deterministic lap comparison и lap pace trend, готовые test fixtures | Совпадение с исходными лаптаймами, корректная работа при Flashback |
| 2 — Графики и session card | Шины/температуры, session context, новая визуализация | Никаких выдуманных полей, нет регрессии Replay/UDP |
| 3 — Post-race Debrief | Fact-based debrief и навигация к данным | Поддержка неполных гонок и ошибок источника |
| 4 — Багфиксы и стабилизация | BUG-012/016/017/018, QA branding/shortcut, replay bookmark removal, README/changelog, CI, signed release и rollback | Подтверждённая пользовательская перепроверка после тестов; критические регрессии блокируют выпуск |

**Это план, а не разрешение на реализацию.** Кодовые PR, изменение `app/version.json`, создание тегов/релизов и выпуск артефактов возможны только после отдельного начала разработки.

## 6. Неприкосновенные гарантии

- Никакого удаления/изменения существующих `Data/`, записей SQLite, profile UUID, старых версий и исходных Replay в ходе аналитических сравнений.
- Совместимость ZIP v1/v2/v3 и исторических записей; при миграции — документированный rollback.
- Подписанные Ed25519 обновления и существующий старый Launcher сохраняют fail-closed поведение, независимые версии проекта/app/launcher.
- Полностью офлайн анализ, никакой фоновой отправки телеметрии или диагностик.
- Win11 в том числе ограниченное железо: избегать UI thread blocking, больших RAM allocations и лишних проходов по SQLite; измерять, а не обещать.
- В каждом Issue указаны приёмочные критерии; тесты Windows/Linux, frozen Windows EXE smoke, реальные PS5 записи, скриншоты сравнения и отдельный пользовательский протокол.

## 7. Ссылки и сопровождение

[Трекер ARE 0.9.0 #50](https://github.com/OldDubcev/AI-Race-Engineer/issues/50) · [Текущий ROADMAP](../ROADMAP.md) · [Приёмка 0.8.4](ACCEPTANCE_V08_QOL_IDENTITY.md) · [Архитектура #34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34) · [Редизайн #41](https://github.com/OldDubcev/AI-Race-Engineer/issues/41).

Последующие изменения состава требуют новой фиксации решения пользователя и синхронного обновления GitHub Issues, ROADMAP и README.
