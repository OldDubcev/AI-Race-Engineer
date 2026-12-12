

### Real F1 25 Replay on Windows — user-confirmed PASS (13.12.2026)
Пользователь подтвердил на настоящем **завершённом Replay F1 25** (офлайн-запуск отдельного source-run интерфейса v0.9.0-dev) успешную загрузку в утверждённый дашборд: **28 измеренных завершённых кругов**, отображаемый лучший круг **1:33.492**, статус `REPLAY · измеренные времена кругов`; пользователь предоставил реальный скриншот. Проверка нового офлайн-адаптера: **`Ran 8 tests in 1.002s; OK`**. Полный локальный набор Windows: **`Ran 364 tests in 23.991s; OK (skipped=2)`** (362 pass, 2 skipped). Это пройденный этап **реальных данных (только офлайн/read-only)**, а не только синтетический тест; сохранённое право доступа относится к активному профилю. Пиковые времена на графике не трактуем как пит-стопы без данных. Сравнение кругов пока без выбранной пары; доступность шин, секторов, telemetry/speed и контекста трассы не доказана — UI верно показывает отсутствие данных.

**Оставшиеся обязательные релизные задачи:** интерактивный выбор двух измеренных кругов, связь с живым хостом и проверкой активного писателя, аудит TOCTOU, отдельная Windows EXE-сборка v0.9.0 с реальными PNG/ICO, DPI 100–150%, hosted GitHub CI после восстановления квоты и явное согласование публикации. Подписанный `app/replay.py` предыдущего релиза, установленная ARE 0.8.4 / Launcher 1.8.1 и `main` не менялись. Визуальный дизайн заморожен.

# ARE 0.9.0 — opt-in offline real Replay preview

**Status:** source-run test candidate; NOT production ARE 0.9.0, NOT packaged EXE and NOT integrated with installed 0.8.4/Launcher 1.8.1. **User Windows test pending.**

## Why separate?

Existing `app/race.py`, `app/replay.py` and `app/version.json` are part of the 0.8.4 signed compatibility boundary. Changing `replay.py` previously broke 15 updater/recovery tests and the immutable hash test. We must not repeat this. The already accepted Windows 356-test result belongs to PR #71 code *before* these changes.

The new opt-in source launch `ci/preview_owned_replay_090.py` supplies actual previously **completed**, profile-owned F1 25 SQLite recordings to the approved ARE 0.9 desktop dashboard, without calling legacy `app/race.py` or migrating any user DB.

## Run on your Windows 11 system — source only

**IMPORTANT:** Close ARE 0.8.4, F1 25 and any Replay recorder first. Don't start recording during the preview. The CLI requires both an explicit existing `Data` path and your acknowledgement that the app/game are stopped.

```powershell
git fetch origin
git switch --detach origin/feature/are-090-offline-replay-preview
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_090_offline_replay_preview.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe ci\preview_owned_replay_090.py --offline --data-root "$env:LOCALAPPDATA\AI Race Engineer\Data"
```

Open **Replay** on launch, select a completed recording, press **Открыть Replay**, then the approved **Обзор** displays only measured completed lap times from clean Replay frames. Other data types (e.g. tyres, fuel, accurate per-distance throttle) remain unavailable if not measured. The title and header explicitly mark **0.9.0-dev / ОФЛАЙН**. No DEMO numbers enter the model.

If “Нет доступных завершённых записей” appears, check that there is an existing selected active profile in that data root, its `sessions` ledger has entries, the file has been idle for 120 seconds, and no SQLite `-wal`, `-shm`, or `-journal` sidecar files exist. The preview **deliberately does not** open assigned Legacy archives or unregistered loose SQLite recordings.

## Read-only safety contract

- `app/ui/offline_registry_090.py` is an explicit `sqlite3.connect(..., uri=True, mode=ro)` adapter to existing registry schema version 1. It never imports `app/storage.py` or creates directories, migrates tables, inserts rows, or switches active profiles; it reads only existing `profiles`, `preferences`, `sessions` data.
- `app/ui/owned_replay_host_090.py` presents only registered session paths from `ProfileStore`-equivalent schema and checks active profile ownership through `ReplayAccessGuard`. The bridge does not accept a generic user-selected path or traverse other profiles.
- `app/ui/replay_readonly_090.py` uses URI `mode=ro` for actual Replay frames. No profile or recording file writes are designed to occur.
- `ci/preview_owned_replay_090.py` refuses startup without `--offline` and `--data-root` and conservatively rejects missing, symlink, recently modified, empty, or journal-sidecar SQLite recordings. File stability is rechecked both before **and after** async loading.
- This is **NOT an OS-level proof that another process isn't writing**. File locks may be transient and long-running data reads have TOCTOU considerations. **The human must close ARE/F1 before using this source preview.** Full physical locking and holistic signed 0.9 packaging remain tracked for release.
- The imported existing `app/replay.py` SHA remains identical to the 0.8.4 manifest; no changes to legacy app code, secrets or update signing.

## Test gate

`tests/test_090_offline_replay_preview.py` includes **8 tests**: real temporary ProfileStore setup, read-only registry and no-create behavior, listing owned sessions and blocking another profile, strict offline CLI, 120s idle and sidecar exclusions, measured analysis from temporary synthetic F1-shaped SQLite packet/snapshot fixtures, and read-only input-file bytes. No personal data in tests.

Expected new suite discovery: **364 tests** (previous user-tested 356 + 8); actual local count/status is authoritative. GitHub Actions hosted CI remains constrained by exhausted included quota.

**Do not claim production integration/GA or merge** until the user validates real owned Replay source on Windows, profile policies, standalone 0.9 packaging, DPI/Explorer ICO, cross-PR test gates, and final release authorization. Design is user-approved and frozen.
