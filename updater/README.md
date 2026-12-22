> **Historical snapshot — reviewed 22.12.2026.** The dated design/QA evidence below is retained for traceability. It is not the current release status or installation procedure. [Current documentation index](../docs/README.md) · [Current release status](../docs/PROJECT_STATUS.md).

# Private GitHub Releases (prototype)

Authenticated **read-only** metadata via GitHub CLI (`gh auth login`). No downloading, verification, installation or self-update. Requires separate authorization on the Windows PC. The ChatGPT GitHub connection does not authenticate Windows.

Tests: `python -m unittest discover -s tests -v` (network-free).

Not yet integrated into Version Manager 1.3. Never paste tokens into chat or source code.
