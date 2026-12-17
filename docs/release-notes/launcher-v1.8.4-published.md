# AI Race Launcher v1.8.4 — critical UI/auto-update identity hotfix

Published v1.8.3 has a **confirmed PyInstaller data-path defect**: EXE VERSIONINFO says v1.8.3, while the main signed manager still displays Launcher v1.8.0 and the **"Проверить обновления Launcher"** button never appears. The separately bundled frozen host could not resolve `bootstrap/launcher-183.json`: `--add-data` treated the second operand as a directory, introducing an unexpected nested filename folder.

## Fixed in 1.8.4
- Embed exact identity in `bootstrap/launcher-184.json` (correct PyInstaller destination directory).
- Run actual **frozen** Windows checks for embedded update identity and Tk title, caption, and manual update button; inspect exact path, not recursive basename.
- Main title `AI Race Engineer — Launcher`, subtitle `Launcher v1.8.4`, independent **Проверить обновления Launcher**.
- Keep signed 0.9.0 manager intact, native app version 0.9.0, all profiles/recordings/archives and 1 managed Launcher backup.
- Future binary self-updates still require explicit user approval and verification of signed full ZIP.

**First migration 1.8.3→1.8.4:** download and fully extract this release's complete Windows ZIP **once**, into a fresh directory. Because v1.8.3's update identity lookup is broken, its automatic self-updater may not run. Never replace individual EXE or delete `%LOCALAPPDATA%\AI Race Engineer`. After migration, the fixed check should handle future signed releases.

**Security:** full ZIP is authenticated by Ed25519-signed release manifest; Windows Authenticode certification is not claimed. Previous immutable releases remain unchanged. Launcher 2.0 redesign is separate.
