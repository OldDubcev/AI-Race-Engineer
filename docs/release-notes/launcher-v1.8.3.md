# AI Race Launcher 1.8.3 — candidate release notes (NOT PUBLISHED)

**Release status:** planned. This file is used only for signing a manually
reviewed GitHub Actions candidate. It does not authorize a GitHub Release.

## Changes
- Added independently signed Windows Launcher binary update protocol and
  public GitHub Release discovery, separate from ARE application updates.
- New frozen host checks Launcher updates without blocking normal app launch.
  Future updated Launcher archives are downloaded **only after user approval**,
  authenticated with embedded Ed25519 public key, unpacked to a fresh folder,
  verified by healthcheck and linked via Desktop shortcut. Prior EXE/shortcut
  version remains available for rollback.
- New Windows EXE VERSIONINFO 1.8.3.0, full onedir runtime and previous
  dynamic dependency closure preserved.
- Continued fixes for startup child processes, manager recovery and shortcut
  handling from the 0.9.1 preparation work. Historical #14/#37/#39/#51
  remain open until real installed-user acceptance.
- Host and archive version are separate from signed application version.

## Important limitations before owner acceptance
- Launcher 1.8.2 has no self-update mechanism: first upgrade to 1.8.3 requires
  downloading/extracting this **complete** ZIP into a new folder once.
- Existing signed 0.9.0 manager may still display legacy 1.8.0 until the
  updated manager UI code from #125 is delivered by a separate signed ARE
  release. Do not treat frozen EXE 1.8.3 as automatically replacing signed
  installed manager modules.
- No Authenticode certificate: signed Ed25519 release manifest independently
  confirms origin and SHA-256 of the complete ZIP, not Windows publisher identity.
- Do not copy individual EXE files out of _internal, delete older Launcher
  folders or remove %LOCALAPPDATA%/AI Race Engineer.
- The user Data/recordings, profiles and already installed ARE application
  must remain unchanged. Launcher 2.0 visual redesign follows separately.

QA remains mandatory: real Windows 11, offline, interruption, old-install
migration, app 0.9.0 launch, PlayStation LIVE and historical recordings.
