# Signed updater compatibility bridge — v0.5.2

**Status:** implementation in PR #3, not yet user-accepted on Windows.

## Why this release must use protocol v1

The currently installed Version Manager 1.5.1 rejects any new signed-manifest fields, unknown files, nested ZIP members and `data_schema != 1`. Its accepted `APP_FILES` and `BUNDLE_FILES` are fixed.

Therefore **the v0.5.2 signed asset itself is v1**, unchanged in its manifest shape:
`{product, tag, filename, sha256, size, key_id, data_schema:1, min_manager:"1.5"}`.
The v0.5.2 application still carries the original seven flat package members and original client files; only the CONTENTS of the manager/updater change. The old manager can authenticate and install the bridge as an ordinary update.

## Modularity support after the bridge

Version Manager **1.6** accepts either:
- **v1**: exactly the legacy manifest, seven app files, six bundle members, strictly flat.
- **v2**: the same signed fields plus `bundle_protocol:2`, sorted, signed `app_members` and `manager_members`, and `min_manager:"1.6"`.

Only the seven essential original app files are required; additional files may be:
- ASCII `[a-z][a-z0-9_]*.py` or `__init__.py` at app root;
- ASCII Python modules inside `ui/`, with simple nested module folders;
- `assets/*.png`, `assets/*.webp`, `assets/*.json` in scoped asset directories.

Manager-side file membership is still fixed in v2. This is intentional for the bridge: future manager plugins must have separately designed reversible backup/migration logic.

Both protocols validate: pinned Ed25519 public key, signature of canonical JSON, exact release tag, file size, SHA-256 of outer ZIP, expected ZIP file names, no duplicate members, no symlinks, no encrypted entries, unpacked-size limit, SHA-256 per app file, Python syntax compilation, allowed path patterns, and explicit data-schema compatibility. Signed v2 members cannot bypass the on-disk path validation.

## Data migration deliberately BLOCKED

- `data_schema:1` is the only supported value during v0.5.2 and for this bridge.
- A release that requests a new schema is refused; **do not silently mutate or overwrite SQLite**.
- v0.6.0 may create a new profile namespace in Data with separate metadata. Any migration of existing legacy recordings or schema increment requires a separate explicit tested release, backups and recovery plan.
- Old versions are run with isolated environment when not active; do not make a pre-profile release the writer of new per-profile data.

## Test contracts

1. Sign v0.5.2 with an ephemeral private key and verify its generated bundle with the **old v1 validator**, not only the new one. (Local result PASS.)
2. Unmodified v1 signature/asset structure remains valid.
3. Sign v2 with new nested Python and JSON, validate/install as a separate version, rollback, assert Data sentinel unchanged.
4. Sign deliberately malformed v2 manifests: missing files, duplicate names, Windows case conflicts, path traversal, absolute paths, executable asset types, wrong version requirement and unsupported schema → reject.
5. Tampering after signing → reject.
6. Windows and Linux test suites must pass before publishing a real signed release from main.
7. Actual Windows acceptance: update from accepted v0.5.1 using existing button, verify Replay and version labels, then safe rollback to v0.5.1 and re-update. No new PS5 session required.

**Limitations:** production updater cannot claim atomic recovery from every power-loss sequence; manager modules are still flat/fixed. v0.5.2 does not implement profiles, UI refresh, memory, voice or additional telemetry. The developer's experimental test keys are never sent to GitHub.
