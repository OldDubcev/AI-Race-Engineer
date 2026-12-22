> **Historical snapshot — reviewed 22.12.2026.** The dated design/QA evidence below is retained for traceability. It is not the current release status or installation procedure. [Current documentation index](README.md) · [Current release status](PROJECT_STATUS.md).

# Launcher 2.0 — approved design, implementation candidate

**Status:** development branch / PR, no production release, no installer or binary asset published. Source of truth is the owner-approved mockup with the single native title bar and panoramic background, not the legacy Launcher 1.8.4 Tk widgets. Future release needs image-by-image Windows review.

## Existing signed services reused
- Signed manager source in LOCALAPPDATA is loaded in non-main mode, preserving existing verified launch/archived launch, release notes, file diagnostics, restore shortcut, schema-safe promotion and app update_worker.
- Public binary updater is reused: Ed25519 signed release index, consent, whole ZIP, healthcheck, side-by-side Launcher, controlled backup.
- The single button \`Проверить все обновления\` calls both providers asynchronously. Independent states: unknown, checking, current, available, error. Never show "Установлены актуальные версии" until BOTH providers succeed.
- App and Launcher remain independent. The app remains ARE 0.9.0 as installed; label is NOT hard-coded to 0.9.0 in the product UI.
- All dialogs and popup confirmations must run on Tk's main thread. Heavy I/O runs in a worker.
- Archived app remains isolated; no silent promotions and no deletion of recordings, profiles or app archives.

## Original graphics

- assets/launcher2/visuals.zip contains the 2172 x 724 hero and transparent logo PNGs plus the original monitor glyph in legacy_icons.png.
- assets/launcher2/icons.png contains nine ImageGen glyphs. Both SHA-256 values are pinned in release/launcher-200.json.
- The Tk window uses the ARE icon and a single native title bar. The OS controls title bar colour.
- The window opens centred with a fixed width and no maximise or manual resize. At full scale it changes from 1040 x 660 to 1040 x 900 when the eight tools open. Smaller desktops use the available work area with scrolling. Click anywhere on the drawer header to close it.

## Candidate and acceptance gates
- [x] Independent 2.0.0 frozen identity/metadata contract; compatibility path keeps 1.8.4 unchanged.
- [x] First real visual shell: brand, race artwork, installed version, launch action, one unified update check and two independent statuses, collapsible tools.
- [x] Signed manager adapter without modifying existing Ed25519 packages or user Data.
- [x] Original graphic assets packaged and pinned by hash.
- [ ] Full Linux/Windows CI and exact frozen Windows GUI probe on this PR.
- [ ] Real production-signed ARE 0.9.0 startup and real 1.8.4→2.0.0 signed upgrade/rollback tests.
- [ ] Side-by-side visual comparison with approved mockup at Windows 100%, 125%, 150% DPI; keyboard/mouse and narrow screen tests; optimize for owner acceptance.
- [ ] Complete release publishing workflow and immutable signed Windows zip **only after owner Windows visual approval and validated binary self-upgrade**.

**Never publish automatically on this PR.** Launcher v1.8.4 remains the only accepted production Launcher.

### Local Windows QA

Build with Python 3.11, PyInstaller 6.16.0, Pillow >=10,<13 and cryptography >=43,<47.
Run python ci/build_windows_launcher_200.py. Keep the entire out/windows-launcher-200/dist/AI Race Launcher folder together.
Run the EXE with --healthcheck and --probe-frozen-launcher-ui-v2 for isolated checks.
The probe uses simulated version data. Repeat signed application and DPI checks before release.

The published 1.8.4 updater stages a Windows shortcut with a filename ending in
`.lnk.new`. WScript.Shell rejects that filename. The manual, signed 1.8.5 bridge
uses `.new.lnk` and backs up the old shortcut before switching targets.
The 2.0 release uses `launcher-release-200.json` so 1.8.4 skips the direct
upgrade. The signed manifest's schema and verification stay the same.
The release workflow stages all three signed Windows packages, checks both
shortcut changes, restores both backups and checks the retained launchers
and synthetic data before publishing either new package.
