# FEAT-011 — аудит архитектуры AI Race Engineer / Launcher (AS-IS, этап 1)

**Дата:** 12.12.2026 · **Статус:** начато исследование, **не завершён полный аудит**. Исходная реализация: ARE 0.8.4 / AI Race Launcher EXE 1.8.1. Аудит планирования ARE 0.9.0. Основной Issue: [FEAT-011 #34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34).

## 1. Проверенные границы и пути данных (по исходному коду)

```mermaid
flowchart LR
  PS5["PS5 · F1 25 UDP"] -->|LAN UDP 20777| Tk["app/race.py · Tk main thread"]
  Tk --> Decode["decode() + field_packet()"]
  Decode --> Snapshot["in-memory data / field, live_rows"]
  Decode --> Writer["replay.Archive.add()"]
  Snapshot --> Writer
  Writer --> SQLite["per-profile SQLite · packets/snapshots"]
  SQLite --> Loader["replay.load(clean=True)"]
  Loader --> Cache["full replay_rows / replay_times in memory"]
  Cache --> View["Tk LIVE/Replay views and strategy"]
  Cache -.-> NewAnalytics["ARE 0.9 draft: lap_analytics / lap_comparison"]
  Profile["profiles.ProfileStore"] --> SQLite
  Profile --> ZIP["profile_portability ZIP"]
  Launcher["launcher_host.exe"] --> Manager["manager / update_center"]
  Manager -->|Ed25519 + signed bundle| App["ARE app"]
  Manager --> History["previous app versions / rollback"]
```

Этот граф отражает проверенные в коде основные связи; не является завершённой dependency map всех модулей.

## 2. Первые подтверждённые характеристики архитектуры

| Узел | Наблюдение с привязкой к исходнику | Риск / статус |
|---|---|---|
| `app/race.py` | Большой Tk модуль: UI, `decode()`, UDP socket + `tick()`, LIVE state, запуск Replay и аналитики; `tick` читает до 2000 datagrams на вызов | Высокая связанность и потенциальный UI latency **по структуре кода**. Временная задержка на PS5 ещё **не замерена** |
| `app/replay.py:load` | Вызов materializes все `snapshots` из SQLite в список JSON, затем, в режиме clean, проходит по `packets` для Flashback, строит очищенный список и восстанавливает имена | Память O(N snapshots); I/O дополнительного чтения packets. Это алгоритмическое наблюдение, **не измеренная проблема на ПК** |
| `app/replay.py:library` | Для каждой `*.sqlite`: `count(*)`, `max(t)`, затем цикл от последнего снимка, пока не найдётся непустое имя пилота | При отсутствии подходящей метки может пройти по всем снимкам каждого архива. Риск медленной библиотеки, **ещё не пользовательский FAIL** (D03 N/A) |
| `app/replay.py:recording_info` | Чтение последнего снапшота и, при неизвестных session/circuit, до 256 исходных пакетов в режиме `mode=ro` | Bounded scan по исходным пакетам и явный `Неизвестно`. Надо проверить старые архивы и ошибки несовместимых пакетов |
| `app/ui/profile_transfer.py:run_operation` | Отдельный поток, `queue.Queue()` и `after(100,...)` для тяжёлых операций профилей | Наличие безопасного worker-механизма уже доказано. Аналогичный reusable pattern исследовать для графиков (не заменять весь Tk) |
| `app/profiles.py` / `app/profile_portability.py` | Реестр профилей в SQLite, ownership, ZIP v1/v2/v3 с защитными проверками | Data/ и старые ZIP не изменять при оптимизации, требуется fault-injection и backup |
| `client/launcher_host.py`, `client/update_center.py` | Отдельный frozen Launcher, менеджер и обновляющий код, signed bundle / migration | Самообновление бинарника Launcher EXE не готово (FEAT-001 #23), BUG-012 консоль и Windows icon/shortcut открыты |

## 3. Срез FEAT-011: воспроизводимый baseline Replay

В рамках этапа добавлен **неразрушающий измерительный инструмент**:

```bash
python benchmarks/benchmark_replay_090.py --frames 2000 --recordings 3
```

- Генерирует целиком синтетические `snapshots` и таблицу `packets` в отдельной временной папке; пользовательские `Data/` и прошлые Replay **не читает и не изменяет**.
- Измеряет по одному запуску `replay.library`, `replay.recording_info`, `replay.load(clean=False)`, фиксирует миллисекунды (`perf_counter`) и Python peak allocations (`tracemalloc`), количество кадров/файлов и размер синтетических SQLite.
- Скрипт не выдаёт общий process RSS, не моделирует настоящий UDP и Flashback, не измеряет `load(clean=True)`, не задаёт performance target и не заявляет speedup.
- Ограничения аргументов: 1–100 000 кадров на запись и 1–10 записей. Результат — JSON, без путей профилей/UUID.
- CI tests `tests/test_replay_baseline_090.py` проверяют изоляцию синтетических данных на уровне API, форму результата и ограничение входов.

**Реальные baseline CPU/RAM, LARGE Replay/ZIP, startup, seek/Flashback, LAN-UDP, launcher update/rollback и Windows DPI пока не измерены.** Они остаются обязательными для закрытия [FEAT-011 #34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34).

## 4. Decision draft (ADR-001): не переписывать технологический стек до измерений

**Вариант A — оставить Tk + SQLite + чистый Python**, добавить read-only независимые аналитические модули, индексные/ленивые запросы и рабочий поток для потенциально тяжёлой аналитики после baseline. Минимальный packaging/data риск, простой fallback.

**Вариант B — заменить UI/хранилище/процессы до проверки**, потенциально расширяет UI возможности, но повышает стоимость миграций, вероятность регрессий, объём сборок и требования к CPU/RAM. На текущем этапе нет измерений, оправдывающих B.

**Временное решение:** сохранить A как базовый план, **не заявляя превосходства по скорости до бенчмарков**. Обновить ADR после реальных замеров и технических trade-off на железе Windows 11.

## 5. Следующие этапы

1. Снять повторяемый синтетический baseline из PR и на Windows ноутбуке, указав аппаратную конфигурацию/профиль тестовых данных и median/p95 нескольких прогонов.
2. Добавить отдельную измерительную дорожку `load(clean=True)` с валидным synthetic UDP + Flashback, а затем испытания на обезличенной копии большого Replay.
3. Зафиксировать memory/RSS, Tk frame stall, загрузку Library и latency seek в UI; только после замеров выбрать оптимизации.
4. Дополнить аудит Launcher/ZIP/безопасности и профильной памяти, а также TO-BE и ADR; результаты оформить раздельными Issues с регрессиями.
5. Непосредственно перед интеграцией ARE 0.9.0 получить согласование UI-макетов FEAT-012; ни один внешний вид не утверждён в этом документе.

**Никаких изменений `app/version.json`, подписей, данных, Launcher.exe, релизных тегов и исходных .sqlite в этом PR.**
