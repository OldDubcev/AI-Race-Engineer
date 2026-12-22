> **Historical snapshot — reviewed 22.12.2026.** The dated design/QA evidence below is retained for traceability. It is not the current release status or installation procedure. [Current documentation index](../docs/README.md) · [Current release status](../docs/PROJECT_STATUS.md).

# Signed private releases — prototype

Current status: **read-only release discovery + verified download/staging prototype**. No actual release has been published, no signing key has been provisioned and **installation/self-update are disabled**.

## Transport and trust

1. Windows user installs GitHub CLI and authenticates locally via `gh auth login`. No token is shared with ChatGPT or stored in source code. ChatGPT's GitHub connection does not authorize the installed app.
2. The updater runs `gh release download` without `shell=True` to obtain two fixed filenames: `are-release.json` and `AI-Race-Engineer.areupdate`.
3. `are-release.json` contains `signed` (product, tag, filename, sha256, size, key_id, data_schema) and a base64 `signature`. It must be signed with Ed25519 over `json.dumps(signed, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')`.
4. The client must already have the expected Ed25519 **public** key embedded in its trusted key set. Do not fetch a public key from the same GitHub release. The matching **private** key must be generated and held securely outside the repository. No production key exists yet.
5. The client verifies signature, package byte length, SHA-256, ZIP membership, internal file hashes and version/schema consistency. Only then it moves the inert package into the local staging directory.
6. The current allowlist is specific to the seven files of v0.4.0 package; expand it only as part of a reviewed manifest/schema upgrade.

## Not implemented

- Provisioning the genuine signing key securely.
- Authenticated GitHub integration into the live Tkinter Version Manager.
- Download progress, retries, rate limits and Windows end-to-end testing against real GitHub releases.
- Automatic installation, schema migrations, process/session locks, atomic application swap, rollback, launcher self-update.
- Real GitHub Release publisher, Windows packaged executable, user-facing auth UI.

## Test policy

Unit tests generate **ephemeral test-only** signing keys in memory and mock the GitHub CLI; no private key is uploaded. Github Actions tests must pass on both Windows and Linux before linking to the installed application.
