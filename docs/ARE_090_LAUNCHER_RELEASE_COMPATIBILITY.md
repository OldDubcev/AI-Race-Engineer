# ARE 0.9.0 — production release compatibility audit (2026-12-15)

## Evidence reviewed
- `ci/build_windows_candidate_090.py`: unsigned **PyInstaller onedir EXE**, separate from 0.8.4, not a signed updater payload.
- `app/production_bootstrap_090.py`: frozen candidate requires staged 0.9 version metadata; isolates data under `%LOCALAPPDATA%/AI Race Engineer 0.9/AI Race Engineer/Data` and overrides `LOCALAPPDATA` only within the candidate process.
- `ci/build_release.py`: signed release contains `app.areupdate` (source modules and version.json) plus the `client/` manager modules. It does **not** package or install the candidate frozen EXE.
- `client/update_crypto.py`: v2 updater validates an allowlisted signed source bundle, `MAX_BUNDLE=20 MiB`, `MAX_MEMBERS=128`, and `safe_app_member` (Python modules/assets), **not** arbitrary PyInstaller onedir binaries.
- `ci/guard_090_release.py`: release is fail-closed unless acceptance manifest has all G1–G5 and parity gate entries plus signed source member requirements. Current source `app/version.json` remains `0.8.4`.

## Release blocker: two different delivery contracts
A passing frozen Candidate smoke and a 28/28 real PS5 candidate acceptance **do not** establish that the existing Launcher 1.8.1 can install or start the frozen 0.9 executable. Publishing the candidate ZIP as if it were the signed `app.areupdate` payload would violate the updater's integrity/format contract. Changing `app/version.json` alone is not sufficient. **Do not bypass Ed25519 verification, weaken the release gate, overwrite 0.8.4, or claim rollback works without an end-to-end update/rollback test.**

## Minimum bounded production integration before release
1. Select and implement **one** reviewed 0.9 delivery contract: a signed source-based package with a verified 0.9 entrypoint and Launcher startup, **or** a versioned signed frozen-EXE package with a deliberately updated Launcher installer/validator. Do not mix the two.
2. Create complete 0.9 release metadata with verified file hashes and production entrypoint; keep 0.8.4 rollback copy intact.
3. Exercise an actual signed update and startup in a disposable Windows installation, including failure/rollback and user-data ownership; do not rely on candidate frozen smoke alone.
4. Verify profile selection/switching and existing feedback flow under the production launcher path; reconcile old release guard's parity gate with the owner's newer compact-scope policy through reviewed changes, not fabricated acceptance flags.
5. Update README, ROADMAP, CHANGELOG and release notes; only then tag and publish `v0.9.0`.

## Accepted
Owner's manual F1 25/PS5 candidate QA: **28/28 PASS**; see `docs/ARE_090_REAL_PS5_ACCEPTANCE_2026-12-15.md`. This is not a Launcher install/rollback acceptance.

**Decision:** Production publication blocked on packaging/update contract, not on another racing test. No production tag or release created by this audit.
