"""Fail-closed preflight for production 0.9.0 from reviewed, immutable source.

The repository deliberately retains cryptographically immutable 0.8.4
app/version.json as its baseline. A complete v0.9.0 metadata file is generated
from the actual pinned source and verified before release; NEVER overwrite
app/version.json or use an unsigned QA candidate manifest for publication.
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
from stage_release_manifest_090 import build_manifest

BRIDGE = "ci/release090_legacy_entry.py"


def release_member_bytes(root, name):
    """Select the immutable 0.9 signed source for each whitelisted member.

    The published 0.8.4 updater requires race.py as its launch entry. Only the
    0.9 bundle substitutes the reviewed shim, never the tracked 0.8.4 file.
    """
    root = Path(root)
    if name == "race.py":
        path = root / BRIDGE
    else:
        path = root / "app" / name
    if not path.is_file() or path.is_symlink():
        raise RuntimeError("Missing or unsafe release source: " + name)
    return path.read_bytes()


def verify_release_source(root=ROOT):
    root = Path(root)
    app = root / "app"
    metadata = build_manifest(app)  # verifies untouched signed 0.8.4 baseline
    # Stage a backwards-compatible entry only in the signed 0.9 source
    # bundle. This is mandatory for old installed update_worker.py 1.8.1.
    shim = release_member_bytes(root, "race.py")
    compile(shim, "race.py", "exec")
    if b"from production_bootstrap_090 import main" not in shim:
        raise RuntimeError("Unsigned 0.9 compatibility entrypoint is invalid")
    metadata["launcher_entry"] = "race.py"
    metadata["sha256"]["race.py"] = hashlib.sha256(shim).hexdigest()
    metadata["release_notes"] = "ARE 0.9.0 integrated LIVE RACE and Replay Studio"
    if metadata.get("version") != "0.9.0":
        raise RuntimeError("Only verified 0.9.0 source is releasable")
    assert_release_ready(root, metadata)  # 9 real gates, no public feedback
    members = metadata.get("sha256")
    if not isinstance(members, dict) or not members:
        raise RuntimeError("Missing complete production source hashes")
    if not (APP_FILES - {"version.json"}) <= members.keys():
        raise RuntimeError("Missing trusted launcher source members")
    if len(members) + 1 > MAX_MEMBERS:
        raise RuntimeError("Updater source member limit exceeded")
    for name, digest in members.items():
        if not safe_app_member(name) or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise RuntimeError("Invalid source inventory member: " + name)
        if hashlib.sha256(release_member_bytes(root, name)).hexdigest() != digest:
            raise RuntimeError("Production source hash mismatch: " + name)
    notes = root / "docs" / "release-notes" / "v0.9.0.md"
    if not notes.is_file():
        raise RuntimeError("Missing reviewed 0.9.0 release notes")
    body = notes.read_text(encoding="utf-8")
    if (len(body.strip()) < 400 or not body.startswith("# AI Race Engineer v0.9.0")
            or any(w in body.lower() for w in ("todo", "tbd", "черновик", "pending acceptance"))):
        raise RuntimeError("0.9.0 release notes are missing or unfinished")
    return metadata


def stage_manifest(root=ROOT):
    """Generate an exact reviewed manifest ONLY AFTER acceptance succeeds."""
    root = Path(root)
    meta = verify_release_source(root)
    path = root / "out" / "release-090" / "version.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(meta, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")
    return path


def main():
    path = stage_manifest()
    m = json.loads(path.read_text(encoding="utf-8"))
    print("ARE_090_PRODUCTION_PREFLIGHT_OK", m["version"], len(m["sha256"]))


if __name__ == "__main__":
    main()
