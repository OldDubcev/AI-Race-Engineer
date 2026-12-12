# v0.6.1 — Profile Management & UX acceptance

**Signed release:** [v0.6.1](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.6.1). **Windows 11 user acceptance pending.** Windows/Linux CI 152 automated tests passed. No PS5/full GP needed.

## Five practical checks

1. **Online update**: close game and manager, install v0.6.1 through Version Manager. Launch app, confirm no error, version v0.6.1.
2. **Personality descriptions**: in the profile wizard create a deliberately temporary pilot (e.g. `Тестовый пилот`) with an engineer (e.g. `Максим`). Choose `спокойный`, `живой`, `эмоциональный` successively; each must show a different description and illustrative future-radio message. Save and reopen: choice persists. These are future speech examples, not current live spoken behaviour.
3. **WoW-style safety**: select this *test* pilot and click `Удалить профиль`. Confirm button must remain disabled for blank, misspelled, wrong-case or missing/extra-space name. Exact `Тестовый пилот` unlocks it. Click `Отмена` first; profile must remain. Then repeat and delete using correct name; it disappears from the active list.
4. **Recovery**: click `Восстановить удалённые`, pick the same test profile and restore. Verify the pilot, engineer name/persona and identity return. Underlying `Data/profiles/<UUID>/recordings` and every raw SQLite remain unchanged. The operation has no permanent physical deletion.
5. **Current live profile protection & Legacy**: while the running Race Engineer window has an active profile, click `Сменить профиль` and attempt to delete the currently loaded identity: a clear warning must block it. Verify Replay's old Bahrain/Antonelli remain in opt-in `Показать Legacy`. None of their files are moved or assigned.

**Safety**: Do not test removal on your main Nikita/Vladimir profile. Use the temporary test pilot. If a failure happens, retain Data, report which step and a screenshot. The signed manager supports rollback to v0.6.0. A separate backup of Data protects against disk/database damage, which is not the same as the reversible delete.

## Scope constraints

- Existing `registry.sqlite` remains schema 1; an additive `deleted_profiles` table holds a tombstone with IDs, engineer settings and session ownership rows. This works when rolling back to v0.6.0: the old client ignores tombstones and the removed profile stays hidden.
- Never delete the profile's directory manually: files are required for history restoration.
- Per-profile full export/import and assignment of old races remain v0.7.0. Permanent shredding/deleting recordings is **not** included.
- A profile currently active in a *separate* concurrently running copy of the app is not protected by a global process lock. Do not launch multiple engineer instances simultaneously; a multi-instance guard remains future work.
