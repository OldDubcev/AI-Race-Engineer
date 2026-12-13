# ARE 0.9.0 — Visual Asset Integration Gate

This document describes the **development preview**, not the published/signed
0.8.4 app and not a production-ready 0.9.0 release.

## Approved image archive

The original approved ZIP is `ARE_090_visual_assets.zip` shared in the project
conversation. It contains the following transparent PNG files:

| File | Size | Dimensions | SHA-256 |
| --- | ---: | --- | --- |
| `assets/race_control/car-top.png` | 1,026,263 bytes | 800×1200 RGBA | `04cefedeef3781acebf963d65e0c74f032b47ac20fd7ad3661b12d61dc8c7d2a` |
| `assets/race_control/hud-radar.png` | 21,607 bytes | 1024×1024 RGBA | `812ba92bbeadf3e7968cc3da2298d81d75d25c60eb8fefc1a39072441c0e4469` |

The images are not committed to GitHub yet, and **a source checkout by itself
does not contain them**. The renderer falls back to the native Tk car when
images are missing. A dedicated 0.9 preview build fails closed instead.

## Install, verify and preview (Windows 11)

From the repository root, after checking out
`feature/are-090-race-control-peloton-fidelity`:

```powershell
py -3.11 -m pip install "Pillow>=10,<13" "pyinstaller==6.16.0"
py -3.11 ci/install_race_visual_assets_090.py "C:\Path\To\ARE_090_visual_assets.zip"
py -3.11 -m unittest discover -s tests -v
py -3.11 ci/build_windows_preview_090.py
```

The installer accepts only the two expected images with exactly pinned SHA-256,
RGBA and dimensions, and refuses to overwrite modified existing images.
No profile store, replay recording, production launcher or Data/ directory is
accessed. **Do not** run an installed 0.8.4/0.9 UDP listener concurrently with
the preview; port 20777 can be owned by only one receiver.

To test using artificially generated UDP (two separate consoles):

```powershell
# Console A: local preview; intentionally labeled СИМУЛЯЦИЯ.
py -3.11 ci/preview_live_090.py --listen --simulation --bind 127.0.0.1
# Console B: synthetic binary packets to 127.0.0.1 only.
py -3.11 ci/simulate_f1_udp_090.py --simulate --seconds 120 --hz 10
```

To launch the packaged EXE preview, use its own flags:

```powershell
& ".\out\windows-preview-090\dist\AI Race Engineer 0.9 Preview\AI Race Engineer 0.9 Preview.exe" --listen --simulation --bind 127.0.0.1
```

Production LIVE testing requires a separate real PS5 UDP capture and explicit
Windows visual QA at 100%, 125%, 150% DPI. Neither the PNGs nor the snapshot
prove a successful frozen build, replay compatibility or signed updater
compatibility. Preview EXE is unsigned and must never be advertised as release.

## Remaining gates

1. Preserve both approved PNGs in version control or through an authenticated,
   repeatable binary upload mechanism; verify them in the 0.9 release workflow.
2. Run complete Linux/Windows unit suites and an actual Windows preview
   packaging/smoke job, including binary asset presence.
3. Confirm numerical live overlays align to visual wheel locations at multiple
   DPI scales; tune if necessary.
4. Merge into the main v0.9 integration candidate only after compatibility
   checks; user verifies real Windows screenshots. No production tag before that.
