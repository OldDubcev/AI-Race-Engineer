## Cumulative v0.8.1 acceptance clarification — 16/16 PASS

The eight additional user checks contain **all five previously untested** v0.8.1 checklist items plus three BUG-013 regression checks. Accordingly, the original v0.8.1 checklist is now **16/16 PASS**, and the follow-up is **8/8 PASS**. None of the original five remain untested. The newly reported Ctrl+A failure is **BUG-014**, a distinct issue outside those passed tests.

## Subsequent v0.8.1 / v0.8.2 checks: 8/8 PASS

User completed all 8 additional checks: update check responsive; previous versions listed and launchable after installing new release; rollback on a temporary profile; no private data in Launcher EXE directory; actual BUG linked with registry; Ctrl+V in all 3 report fields with Russian/English layouts, Shift+Insert/context Paste, replacement of selected/multiline text. **No failures**. Earlier 11/16 results are now 16/16 with the previously unchecked five explicitly passed; previous 0.7.x accepted checks remain preserved; only explicitly covered formerly untested dimensions can be treated as passed.

New observation: **Ctrl+A fails** in bug-report form, registered [BUG-014](https://github.com/OldDubcev/AI-Race-Engineer/issues/20), not part of the 8 PASS tests. v0.8.3 focused acceptance: Ctrl+A in title, description and steps under RU and EN layouts; right-click “Выделить всё”; replace selection using Ctrl+V; saved report stays read-only. Source fix CI does not equal manual Windows acceptance. FEAT-003 screenshot clipboard still separate.

## Дополнение реальной приёмки — 11/16 PASS

Результат второго прохода на основном Windows ПК: **11 PASS, 0 FAIL, 5 не проверено, 0 недоступно**. К ранее принятым проверкам добавлены: создание локального `REPORT-...`, сохранение после перезапуска, подтверждение перед отправкой, успешная приватная GitHub Issue и отсутствие дубликатов при повторной отправке. Приватная [тестовая Issue #17](https://github.com/OldDubcev/AI-Race-Engineer/issues/17) с REPORT-5E82DB11A161 обнаружена и закрыта как тест. Проверка центрального связывания реального бага с BUG-кодом по-прежнему не выполнена — не подменять её тестовой Issue.

**Оставшиеся 5 непроверенных:** очевидность/неблокирующая автопроверка обновлений (отдельно подтверждён BUG-012 — всплывающие консольные окна), список/запуск старых версий, откат, отсутствие SQLite рядом с Launcher.exe и связь реального обращения с BUG-кодом после триажа. На новом ПК список старых версий естественно может быть пуст.

**Новая просьба:** FEAT-004, [Issue #19](https://github.com/OldDubcev/AI-Race-Engineer/issues/19) — предварительно собирать диагностику (логи и контекст), но отправлять только с видимым составом и явным согласием. Отдельная FEAT-003 — скриншоты Ctrl+V. Это запросы функций, а не неуспешные тесты.

## BUG-013 focused Windows verification (v0.8.2 candidate)

- [ ] Скопировать обычный русский текст, нажать Ctrl+V при русской раскладке в каждом из трёх полей формы; текст вставляется.
- [ ] Повторить с английской раскладкой; проверить замену выделения и многострочный текст в двух больших полях.
- [ ] Shift+Insert и «Вставить» по правому клику работают, отсутствует двойная вставка.
- [ ] После «Сохранить локально» поля остаются заблокированы; исходные REPORT-квитанции и Replay сохраняются.
- [ ] Ctrl+V с изображением из «Ножниц» пока не является частью этого исправления (FEAT-003 в работе).

## Real main-PC acceptance, 12 December 2026 — user reported

**7 PASS / 0 FAIL / 9 NOT TESTED**, no inaccessible items. Independently confirmed: first Launcher startup on main PC, profile ZIP transfer from laptop, Race Control launch, Replay functional. Within the detailed checks PASS: Launcher 1.7.0 / app 0.8.1 labels; update install requires consent; offline launch/Replay; profile title, pilot name, engineer, UUID and session list match; restart persistence; no Python or console required for Race Control launch; bug-report form opens.

**Not tested:** visible automatic update status (brief GitHub CLI command windows were observed and logged as **BUG-012**, not counted as failed test); old-version list/launch; rollback; no personal SQLite in launcher folder; report receipt persistence; offline queue after restart; send consent; private GitHub issue/deduplication; triage linkage. Empty historical version list on a fresh machine with only v0.8.1 is expected. **FEAT-003**: user proposes optional screenshot attachments; pending security design.

Historical acceptance preserved: v0.7.3 11/11 PASS, v0.7.4 6/6 PASS, 760 MB profile export in 30 sec. No untested item was marked failed. Last user report is not full product acceptance.

# v0.8.1 Windows Launcher Acceptance

**New architecture under test:** Launcher v1.7.0 + Race Control v0.8.1; Windows source bundle remains Ed25519-signed. This is not the final automatic binary runtime self-updater.

## Preparation
- On laptop save an independent backup of `%LOCALAPPDATA%/AI Race Engineer/Data` and export the real profile via ZIP.
- Main PC may already have v0.8.0 portable EXE. **Do not remove it** before accepting the new launcher.
- Download `AI-Race-Launcher-v0.8.1-Windows.zip` and its SHA-256 from the official private GitHub Release; extract all files to a separate folder.
- For first install from a private repository, authenticate once with **GitHub CLI**, e.g. `gh auth login`, using the account that has access. No access tokens are typed into the Race Control program or support reports.

## Launcher and updates
- [ ] Launch `AI Race Launcher.exe` without installed Python/BAT/CMD; window says Launcher v1.7.0.
- [ ] First boot sets up the signed v0.8.1 app if no Version Manager source exists. Previous local Data is unaffected.
- [ ] Launcher checks GitHub updates automatically on startup without freezing, but does not install without consent.
- [ ] With internet disabled, Launcher can still open already installed Race Control / Replay and browse its saved history; offline update error must not be a blocking dialog.
- [ ] Launcher shows the current app version and installed historical versions. Older versions run separately without overwriting current Data.
- [ ] Rollback to an earlier signed app version and return to v0.8.1 without lost data (on test profile only).
- [ ] Existing laptop Version Manager install can update via the signed app+manager module bundle; original Python workflow still works.

## Main PC / Race Control
- [ ] Launcher starts Race Control v0.8.1 without Python installed; no pop-up console.
- [ ] Profile ZIP from laptop imports with preserve UUID, pilot name, title, engineer, sessions and Replay intact.
- [ ] Windows main PC produces no unwanted shadow copies of original pilot data in the EXE folder.

## Report bug / backlog
- [ ] «Сообщить об ошибке» opens a form in Race Control and accepts title, symptom and reproduction steps.
- [ ] «Сохранить локально» creates a stable REPORT receipt; report can be found under Data/feedback.
- [ ] «Отложенные отчёты» shows pending reports after app restart; no auto-upload occurred.
- [ ] Sending asks for explicit consent and creates a GitHub Issue visible only in the private repository (if GitHub CLI access present).
- [ ] Repeating send does not create duplicate issue. Without GitHub CLI, local queue survives; no tokens / SQLite / UUID / UDP uploaded.
- [ ] Later triage links that report/Issue to permanent BUG-NNN, CHANGELOG and a regression test. The next code is never chosen independently on two machines.

## Not in this release
- Signed update of frozen Launcher **binary runtime** itself, no-GitHub-account support relay, installer, Authenticode signing. These remain 0.8.x roadmap tasks. Launcher **source modules** already update with the signed Version Manager bundle.

**Before declaring the main PC primary:** manually verify current source + replay, stable update, archived version and rollback on Windows. Do not remove the former accepted laptop installation.
