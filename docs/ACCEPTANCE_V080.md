# v0.8.0 — Windows portable EXE & Race Control acceptance

**Status:** candidate, not yet user-accepted. Last accepted patch v0.7.4: 6/6 PASS, 760 MB export in 30 seconds.

## Before testing
1. Keep a safe independent backup of the laptop's entire Data directory. Do not copy it over the main PC's Data directory.
2. On the laptop, export ONE complete pilot profile ZIP (title, pilot name, engineer and personal/attached Legacy sessions) using the existing garage.
3. From the v0.8.0 GitHub Release, download the **Windows-portable ZIP** and the corresponding SHA-256 text file. Source update bundle and EXE are separate assets.
4. Extract the **whole portable ZIP** on the main Windows 11 PC; run the included AI Race Engineer.exe. Never run only the EXE without its accompanying folder.
5. The EXE is **not Authenticode-signed**. SHA-256 verifies content integrity only. A SmartScreen warning is possible. No admin rights/Python/BAT should be required for a normal user.
6. Ensure both PCs are on a trusted network when UDP testing; the profile ZIP itself should be transferred privately, not uploaded to a public issue or repository.

## Manual acceptance (use dedicated remarks per section)
- [ ] EXE launches on the main Windows 11 PC without Python or BAT/CMD and without a console window; app version shows v0.8.0.
- [ ] Opening app on a fresh machine offers profile creation and ZIP import without needing to start F1 25 or PS5.
- [ ] Import the original profile with **preserve UUID** on the clean PC: profile title, pilot name, engineer, UUID, dates and session inventory match export.
- [ ] Replay opens an imported recording and shows the expected telemetry and Flashback state.
- [ ] Laptop source profile and its recordings remain unchanged.
- [ ] LIVE Race Control shows UDP state and transitions to Replay status while viewing a recording; speed, lap, tyres, fuel/ERS and timing retain prior values.
- [ ] All buttons and panels fit the primary PC screen; note display scaling/resolution.
- [ ] Windows portable app writes profiles and recordings only under LOCALAPPDATA, not into extracted application directory.
- [ ] Export back from main PC and import as a **new UUID copy** on laptop without unintended merges/duplicates.
- [ ] ZIP SHA-256 matches the published checksum. If update from old Version Manager source bundle is also used, its existing signature checks still pass.

**Do not claim:** that this is a full installer, desktop shortcut provisioner, self-updating EXE, Authenticode-signed binary, AI memory, or fully redesigned racing UI.

## If something fails
Report the exact action, visible error, Windows version, installed-app path, screen scaling and which profile import mode was used. Keep telemetry files private. A failure does not invalidate previously passed v0.7.4 checks unless it reproduces their behavior.
