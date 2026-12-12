## v0.7.4 focused QA — signed release published, Windows acceptance pending

User accepted **11/11 v0.7.3** checks. Newly reported issues are independent and are now v0.7.4 acceptance targets:

1. Select an existing Replay recording and use **Экспорт выбранной гонки ZIP** without pressing «Смотреть гонку». Confirm the exported SQLite is the selected race, not a previously viewed one.
2. If Replay library has zero recordings, verify export disabled; after selection it becomes enabled. Legacy ownership checks remain intact.
3. Start Replay playback and open profile garage. Playback must pause; personal ZIP export must complete with real processed MiB shown. The large source should not stall indefinitely.
4. Verify SQLite backup fails safely after a bounded wait when a competing writer prevents completion; source and previous ZIP untouched.
5. Check full export/import as copy and merge, and original Replay playback after restarting, without deleting original profile.

# v0.7.0 — Windows acceptance (Profile Data & Migration)

**Current status:** signed v0.7.1 is installed; 19/25 expanded Windows acceptance checks completed. Export, import-as-copy, replay validation passed, while duplicate imports, merge, corrupt ZIP and restore remain untested. v0.7.2 signed patch is published, awaiting user installation and Windows acceptance. No new race required.

## Before install

- Close AI Race Engineer and Version Manager, then back up **the whole `%LOCALAPPDATA%/AI Race Engineer/Data`** somewhere else (including `registry.sqlite` and `recordings/`), not only the two famous SQLite files.
- Keep your backup while checking the new release. Don't run two Race Engineer processes on the same Data folder.
- Install signed v0.7.0 via Version Manager.

## v0.7.3 additional acceptance checks (signed release published; Windows acceptance pending)

1. Set independent profile title `TOP F1 Career`, keep pilot `Никита`, engineer unchanged; restart and verify names/UUID/owned races.
2. Export this profile, verify title/identity and old race in the ZIP after importing on a temporary clean profile store. The v2 archive must retain title. Older are-profile-v1 ZIPs must also import.
3. Open large Bahrain Replay via «Смотреть гонку»; the UI must remain responsive and show shared loading dialog. Validate laps 17/27 VERSTAPPEN and Flashback state remain unchanged.
4. Check Replay recording ZIP and Legacy ZIP import/export show the same modal and never block the UI. Do not delete the original profile or test with the sole copy of a race.
5. Keep remaining duplicate merge, damaged archive and temporary-profile recovery checks open. No artificial memory / engineer history claim.

## v0.7.2 additional focused checks

1. Export a large ZIP (previously ~700 MB) and confirm the GUI remains responsive, shows truthful stages and finishes or displays an error. Measure time and resulting ZIP size; do not assume speed gain without a benchmark.
2. Import in copy mode again; new labels should be distinct (`Имя (копия)`, `Имя (копия 2)`), both with different UUID. Existing duplicate labels from v0.7.1 can be renamed manually with immutable IDs intact.
3. Garage must display creation, import and last modification date and short ID. Edit a copied profile name and engineer, restart app, confirm no races move and dates persist.
4. Check merge duplicate ZIP adds zero extra races, corrupt ZIP is rejected without damaging source, temporary profile deletion/restore and rollback safeguards. Do not remove the original pilot.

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
