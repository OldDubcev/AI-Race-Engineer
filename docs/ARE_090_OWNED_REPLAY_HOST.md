

### Windows LOCAL PASS — 356 tests (13 Dec 2026)
Пользователь подтвердил результаты **на исправленной Replay ветке** `feature/are-090-owned-replay-host` после восстановления байт-в-байт подписанного `app/replay.py` и выноса нового `mode=ro` загрузчика в `app/ui/replay_readonly_090.py`: read-only Replay **5 OK за 0,079 с**, autoupdater **18 OK за 2,044 с**, manifest/version labels **5 OK за 0,036 с**, Windows update recovery **40 OK за 4,678 с**; **полный Windows unittest discover: `Ran 356 tests in 23.673s; OK (skipped=2)`**, т.е. 354 PASS, 2 skips, без ошибок. Ранее пользователь также подтвердил targeted owned Replay host **9 OK** после устранения проблемы `Combobox`/Tk selection.

**Локальный исходный код прошёл регрессию.** НЕ следует приравнивать результат к настоящей проверке F1 25 Replay на собственной записи, интеграции во входную точку приложения `app/race.py`, проверке профилей во время реальной записи, frozen Win EXE v0.9.0, мульти-DPI или GitHub Actions CI (квота исчерпана). Нельзя автоматически merge в main/публиковать релиз. Дизайн/PNG-ассеты заморожены по утверждению пользователя; ARE 0.8.4 / Launcher 1.8.1 нетронуты.

### Windows signed-replay / SQLite cleanup regression fixed (13 Dec 2026)

После устранения UI Combobox-глюка пользователь подтвердил **9 host tests, OK**. Но полный прогон **`Ran 354 tests in 20.107s; FAILED (failures=1, errors=15, skipped=2)`** выявил критическую совместимость: изменение `app/replay.py` ради нового `readonly=True` нарушило зафиксированный `sha256["replay.py"]` в историческом `app/version.json`; updater, rollback, Windows recovery и hash regression корректно отвергали пакет. **ИСПРАВЛЕНО:** `app/replay.py` восстановлен байт-в-байт из успешной baseline ветки (blob SHA `a953223752f788e7e941a2ae0ba680a4159eb7c8`), ни старый манифест, ни подписи не пересоздавались. Новый `app/ui/replay_readonly_090.py` изолирует копию только legacy timeline-algorithm с SQLite URI `mode=ro`; `ReplayOverviewWorker` использует его по умолчанию, существующие вызовы `replay.load()` не меняются.

Две ошибки `WinError 32` в `tests/test_090_readonly_replay.py` связаны с `with sqlite3.connect(...)`, который **не закрывает** connection при выходе (только транзакцию). Тесты теперь используют `contextlib.closing` и явно `db.commit()`, гарантируя разблокировку временного SQLite-файла до удаления `TemporaryDirectory`. Добавлены hash-contract и raw-timeline parity test; ожидание **356 тестов**, фактический результат Windows ещё требуется. Этот фикс относится к исходному коду, а не к `main`; **не считать PASS до повторной проверки**. Документ `docs/ARE_090_OWNED_REPLAY_HOST.md`, release plan, README и roadmap актуализированы.

### Windows Tk failure and targeted fix (13 Dec 2026)

Пользователь запустил на реальном Windows 11 `test_owned_replay_host_090.py`: **Ran 8 tests in 1.173s; FAILED (failures=1)**. Конкретно `test_real_shell_browser_button_feeds_existing_controller` обнаружил, что вызов кнопки не доходит до `FakeController.open()` (ожидалось 1, фактически 0). Код браузера создавал локальную `tk.StringVar` и привязывал её к `ttk.Combobox(textvariable=selected)`; после выхода из фабрики экрана Python может удалить локальную переменную, обнулить Tcl variable и `Combobox.current()` становится -1. **Исправление:** не использовать временную `StringVar`, держать выбор непосредственно в `ttk.Combobox`. Добавлены явные проверки sources/dropdown.current/enabled button, `gc.collect()` после фабрики экрана, дополнительный тест множественного открытия экрана. **Причина пока гипотеза, подтверждение только следующим локальным Windows запуском.**

Результат 8 тестов FAILED означает, что предыдущие 340 OK относятся к базовой ветке #67, а новый PR ещё не принят. После исправления ожидается 9 host-тестов и 354 теста в общем наборе, фактические показатели подтвердить Windows. Продукционное приложение не меняется.

# ARE 0.9.0 — opt-in real Replay host bridge (integration stage 2)

**Date:** 13 December 2026  
**Base:** `integration/are-090-release-candidate` / PR #67 (340 Windows tests OK, 2 skipped, user-confirmed).  
**Feature branch:** `feature/are-090-owned-replay-host`.  
**Status:** implementation awaiting fresh Windows local tests; **not production-wired or released**.

## Purpose

Replace the isolated demo-only shell with a supported integration entry point for **existing owned Replay recordings**. The previously approved design and image assets remain unchanged.

### AppShell screen/browser bridge

`app/ui/owned_replay_host_090.py` exports `OwnedReplayHost090(shell, store, is_recording_active=...)`. The host must pass:
- Existing `AppShell090` implementing `register_screen`, `unregister_screen`, `select`, `set_source_status`;
- Existing **real** `profiles.ProfileStore` — only `active()`, `sessions()`, `recording_dir(create=False)`, ownership checks are used by the UI. No automatic import/assign or profile writes;
- Explicit **reliable active-writer predicate** mapping a resolved SQLite path to `True` (recording in progress), `False` (known idle), or indeterminate (fail closed). Passing no callback is forbidden.

The bridge registers a `replay` screen factory via the shell's established registry API. On a human click it displays a bounded `ttk.Combobox` for current active profile's **registered** session ledger only (maximum 500; no guessed imports). It omits missing, symlinked, actively written and foreign recordings. No full Replay data is read on Tk UI thread. The UI selection starts the existing `ReplayOverviewController` -> `ReplayOverviewWorker` -> `replay.load(clean=True)` pipeline. Results use the already approved `RaceDashboard090` renderer; only measured completed laps and measured delta appear.

The existing `ProfileStore` owns the session registry. External app host **must** call `bridge.before_profile_change()` on the Tk/UI thread **before** `ProfileStore.choose()` or any profile deletion, then allow an explicit new Replay selection. `bridge.close()` invalidates callbacks and releases worker.

**Known scope limits:** current browser does **not** enumerate manually assigned Legacy sessions; that will require separate asynchronous enumeration, SHA verification and visual acceptance. It does not expose a production UI switch in `app/race.py` yet. The already-installed ARE 0.8.4 / Launcher 1.8.1 remains completely unchanged.

### Security/compatibility hardening

- `ReplayOverviewWorker` validates ownership/writer policy **both before and after** reading/processing. Revoking access during a slow load rejects the result, while Tk generation tokens independently discard stale responses.
- `ReplayAccessGuard` requires the host's writer callback to return literal `False` to prove the file idle. `None`, strings, zero integers or exception are denied.
- `app/replay.load(..., *, readonly=True)` uses `file:...?...mode=ro` for SQLite; new worker **always** chooses this mode for its default real loader. The existing `load(path, clean=False)` signature/behavior is backward compatible by default, so old production Replay and export/bookmarks remain untouched.
- The model remains read-only. No synthetic image preview numbers are injected into real data.
- **Residual risk:** a malicious actor with ability to replace the underlying file during path authorization could cause a time-of-check/time-of-use race. This bridge adds post-load checks, not a fully file-descriptor-pinned no-symlink guarantee. Treat as open audit item before GA.

### Regression tests

`tests/test_owned_replay_host_090.py`: 8 cases with **real temporary ProfileStore** and non-mutating test fixtures; they verify registered-only browsing, foreign ownership denial, live-writer exclusion, explicit writer policy, correct cleanup, library overflow fail-closed, true Tk browser user selection, end-to-end real Tk controller/worker presentation with injected synthetic snapshots and profile invalidation.

`tests/test_replay_overview_worker_090.py`: new access-revoked-during-decode rejection test.

`tests/test_replay_access_guard_090.py`: new unknown writer state rejection test.

`tests/test_090_readonly_replay.py`: 3 temporary SQLite tests exercising SQLite `mode=ro`, missing-path no-create and legacy `load` compatibility.

Expected discovery count: **353** total if all 13 new tests are detected, with OS-dependent skips possible. Verify actual counts rather than assuming success.

```powershell
git fetch origin
git switch --detach origin/feature/are-090-owned-replay-host
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_owned_replay_host_090.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_090_readonly_replay.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**Release gates remaining:** in-app opt-in host integration with true archive writer state, manually owned real F1 25 Replay acceptance, profile switching, Windows frozen ARE **0.9** EXE with PNG/ICO bundle, DPI, all stacked PR compatibility and remote Linux/Windows/packaged checks once Actions quota resets. The 340-test successful Windows run belongs to the **base integration commit**, NOT this new feature.

Do not merge into `main` or publish version 0.9.0 until all gates pass.
