# v0.7.0 — Windows acceptance (Profile Data & Migration)

**Candidate release:** signed v0.7.0, Windows 11 user acceptance **partially completed** (12/23 interactive checks confirmed; profile ZIP transfer untested). The profile-button placement change is proposed for v0.7.1 and is not published yet. No new race required.

## Before install

- Close AI Race Engineer and Version Manager, then back up **the whole `%LOCALAPPDATA%/AI Race Engineer/Data`** somewhere else (including `registry.sqlite` and `recordings/`), not only the two famous SQLite files.
- Keep your backup while checking the new release. Don't run two Race Engineer processes on the same Data folder.
- Install signed v0.7.0 via Version Manager.

## Seven short acceptance actions

1. **Start/identity.** Version Manager and app show v0.7.0, existing human profiles and engineer names persist. Windows opens UI without errors.
2. **Legacy remains unassigned.** In Replay, select your main human pilot, click «Показать непривязанные». Bahrain and Antonelli must be present. Neither file is moved or rewritten.
3. **Attach one old race.** Select Bahrain → «Закрепить Legacy за пилотом», confirm main human profile. It appears as **МОЙ ПРОФИЛЬ / LEGACY**; switching to a second human profile must **not** show Bahrain as owned, nor allow opening it through «Открыть SQLite». Antonelli remains unassigned.
4. **Undo and redo.** Select Bahrain → «Открепить Legacy»; it returns to unassigned. Re-attach to the main profile. Replay Bahrain lap 17 and 27 still shows VERSTAPPEN, seek and fuel/tyre analysis still work.
5. **Export (v0.7.1 fix).** In «Ваш гараж / Профили», select the main pilot and click «Экспорт выбранного профиля ZIP». Keep archive on local disk. It should include the selected engineer, existing personal races and your attached Bahrain. The user must be warned that ZIP is **not encrypted**.
6. **Import as copy (v0.7.1 fix).** In the same «Ваш гараж / Профили» window, click «Импорт профиля ZIP» → «Создать отдельную копию с новым UUID». New profile appears under a separate ID and gets its own recordings, without replacing the original. Choose the copy and open an imported race in Replay. On a clean second Windows install the «Перенести исходный профиль» option must preserve identity; where UUID already exists, use «Объединить» and confirm duplicate import adds zero extra races.
7. **Recovery and rollback.** Test deletion and restoration only with a **temporary/copy pilot**, not your main profile. The original owner and Legacy assignment must stay intact. Manager should still list v0.6.1 for rollback. Do not restore a new-format deleted profile from an older app: perform restoration only in v0.7.0.

**Stop and report** any missing original SQLite, profile mix-up, unhandled import exception, corrupt archive, broken update, or changed historical replay data. Leave Data backup intact; do not delete orphan files. No whole GP / live PS5 run needed.

## Expected engineering evidence

- Synthetic Windows + Linux unit tests including corrupt ZIP, traversal, owner UUID collisions, duplicate sessions, failed transfers and no modification to original recordings.
- Real Windows UI and Replay acceptance by user for these seven steps.
- Actual second-computer transfer, if tested, should be logged separately from same-PC copy tests.

*DREAM TEAM ENGINEERING — In data we trust.*
