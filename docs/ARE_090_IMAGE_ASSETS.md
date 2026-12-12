# ARE 0.9 — UI-ASSET-01–04: versioned image assets, no runtime glyph drawing

**User decision (13 December 2026):** Brand mark and navigation icons must be independent **image files**, not polygons, font symbols, or procedurally drawn Canvas geometry in the running UI.

## Assets checked into the repository

- `assets/branding/are-logo.svg` — editable vector artwork master.
- `assets/branding/are-logo.png` — transparent full-width ARE image, 244 × 80 px. The header uses Tk `PhotoImage.subsample(2)` for a 122 × 40 layout.
- `assets/branding/are-window-icon.png` — branded 64 × 64 PNG used by `window.iconphoto(...)` at runtime.
- `assets/branding/are-window-icon.ico` — **separate physical ICO** included for future Windows packaging; this asset does NOT magically replace the embedded icon in an existing EXE/shortcut.
- `assets/icons/{overview,pace,compare,debrief,tyres,replay,profiles}.png` — seven static 48 × 48 RGBA PNG icons. In Tk sidebar each is shown at 24 × 24.
- The images are original ARE geometry and contain no official F1/team insignia, no downloaded fonts, and no embedded telemetry.

## Source and frozen file resolution

`app/ui/assets_090.py` resolves whitelisted image names only:

1. `sys._MEIPASS/assets/` when packed by PyInstaller;
2. `<repository>/assets/` for local source preview;
3. `<frozen exe directory>/assets/` for the supported onedir shipping pattern.

`image(master, name)` loads a physical PNG with native Tk `PhotoImage(file=...)`; no SVG parser, Pillow dependency, internet request, runtime rasterizer or font fallback. A missing required asset raises an explicit `FileNotFoundError`, not a silent fallback to the old feather icon. The caller retains its PhotoImage reference for Tk's lifetime.

`AppShell090` uses files for the branded header and every navigation icon; retains each object in the widget and still exposes the **same screen-factory, register/unregister, profile invalidation and status methods**. The launcher's signed source and the actual installed ARE 0.8.4 remain untouched.

## Frozen EXE integration contract — NOT YET EXECUTED

`ci/ui_assets_manifest_090.py` checks the complete manifest and returns the explicit `--add-data <root>/assets<path separator>assets` and `--icon <root>/assets/branding/are-window-icon.ico` arguments for the **future 0.9 PyInstaller packager**.

**Important:** `ci/build_windows_exe.py` and `ci/build_windows_launcher.py` intentionally still target ARE 0.8.x and are NOT retargeted to 0.9 by this PR. No new EXE is currently built. Run packaged EXE + window/taskbar/shortcut/Explorer icon checks on the real Windows machine after new packaging is integrated, with DPI 100/125/150%.

The current .ico is a valid single-size 64 × 64 PNG-compressed ICO. A multi-resolution 16/24/32/48/64/128/256 ICO remains a production-fidelity requirement; do not mark EXE branding accepted until this is produced and Windows-verified.

## Checks and commands

In a detached local test branch:

```powershell
git fetch origin
git switch --detach origin/feature/are-090-image-assets
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_image_assets_090.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe ci\preview_dashboard_090.py --demo
```

Unit tests verify actual PNG signature/decoding, ICO header, standalone resource path, seven icons, logo and titlebar, navigation/replay hooks, and future PyInstaller manifest. **No CI claims:** account Actions allowance exhausted; local 326-test PASS was on **previous** branch #64, not this new asset PR. New regression and real Windows screenshots must be performed again.

This PR does not touch `Data/`, installed profiles/SQLite, real Replay sources, update signatures, or production versions.

Linked issues: FEAT-010 #30, FEAT-012 #41, release tracking #50, CI-001 #60.
