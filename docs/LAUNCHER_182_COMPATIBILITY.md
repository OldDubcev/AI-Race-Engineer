# Launcher 1.8.2 — release compatibility and safety

## Why this launcher-only hotfix exists
Production issue #104 identified that published Launcher 1.8.1 was frozen with incomplete Python stdlib for dynamically installed, independently signed app v0.9.0. Authentic 1.8.1 frozen tests failed in concurrent.futures, and then hmac. Changing only signed application source was not a sufficient repair.

## Technical contract
- New independent Windows binary 1.8.2.0. Do not edit signed 0.8.4 app/version.json or any published v0.9.0 assets, original 1.8.1 ZIP, or user Data.
- ci/build_windows_launcher_182.py reuses the established trusted bootstrap/crypto packaging but collects UI submodules and dynamic stdlib families including concurrent and hmac.
- Launcher error popup retains the actual exception and no longer claims the public GitHub repository is private.
- CI downloads the ACTUAL published signed v0.9.0 bundle/manifest, verifies its production Ed25519 signature plus hashes, and installs it into a strictly isolated Windows RUNNER_TEMP LOCALAPPDATA.
- New frozen Launcher 1.8.2 must pass launcher/manager healthcheck, real signed 0.9 bootstrap, startup-imports, Tk UI, and host/Replay integration checks, with bounded process timeouts and explicit error reporting.
- A sentinel in simulated legacy Data/recordings and the active installed key must not change; no real user data is read or migrated.
- Publication of unique immutable tag launcher-v1.8.2 is conditional on successful source and authentic signed Windows compatibility tests. Publish only a complete onedir ZIP plus SHA-256; existing app releases are not republished.
- The EXE has no Windows Authenticode signature, and an already-installed signed on-disk manager may still use GitHub CLI for network operations.

## User check after publication
Extract all Launcher 1.8.2 files to a new folder, do not delete %LOCALAPPDATA%\AI Race Engineer, start installed 0.9.0, then inspect LIVE RACE and Replay Studio. CI cannot guarantee the user's specific Windows machine.
