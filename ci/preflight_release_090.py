"""Fail-closed preflight for manually approved 0.9.0 production publication.

Unlike stage_candidate_manifest_090.py, this expects real reviewed 0.9.0
metadata already committed in app/version.json. It neither stages nor signs
anything, creates no acceptance evidence, and never modifies existing Data.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
sys.path.insert(0, str(ROOT / "client"))
from update_crypto import APP_FILES, MAX_MEMBERS, safe_app_member
from guard_090_release import assert_release_ready


def verify_release_source(root=ROOT):
    root = Path(root)
    app = root / "app"
    metadata = json.loads((app / "version.json").read_text(encoding="utf-8"))
    if metadata.get("version") != "0.9.0":
        raise RuntimeError("0.9.0 release preflight refuses v0.8.x and future versions")
    assert_release_ready(root, metadata)
    members = metadata.get("sha256")
    if not isinstance(members, dict) or not members:
        raise RuntimeError("Missing complete production source hashes")
    if not (APP_FILES - {"version.json"}) <= members.keys():
        raise RuntimeError("Missing trusted launcher source members")
    if len(members) + 1 > MAX_MEMBERS:
        raise RuntimeError("Updater source member limit exceeded")
    for name, digest in members.items():
        path = app / name
        if not safe_app_member(name) or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise RuntimeError("Invalid source inventory member: " + name)
        if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Production source hash mismatch: " + name)
    notes = root / "docs" / "release-notes" / "v0.9.0.md"
    if not notes.is_file():
        raise RuntimeError("Missing reviewed 0.9.0 release notes")
    body = notes.read_text(encoding="utf-8")
    if (len(body.strip()) < 400 or not body.startswith("# AI Race Engineer v0.9.0")
            or any(w in body.lower() for w in ("todo", "tbd", "черновик", "pending acceptance"))):
        raise RuntimeError("0.9.0 release notes are missing or unfinished")
    return metadata


def main():
    m = verify_release_source()
    print("ARE_090_PRODUCTION_PREFLIGHT_OK", m["version"], len(m["sha256"]))


if __name__ == "__main__":
    main()
