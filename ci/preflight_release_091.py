"""Stage the reviewed 0.9.1 source without modifying the signed 0.8.4 baseline."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
from stage_release_manifest_090 import build_manifest
from preflight_release_090 import release_member_bytes


def stage_manifest(root=ROOT):
    root = Path(root)
    acceptance = json.loads((root / "docs" / "ARE_091_RELEASE_ACCEPTANCE.json").read_text(encoding="utf-8"))
    if acceptance.get("version") != "0.9.1" or acceptance.get("owner_accepted") is not True:
        raise RuntimeError("0.9.1 owner acceptance is missing")
    notes = root / "docs" / "release-notes" / "v0.9.1.md"
    if not notes.is_file() or len(notes.read_text(encoding="utf-8").strip()) < 200:
        raise RuntimeError("0.9.1 release notes are missing")
    meta = build_manifest(root / "app")
    meta.update(version="0.9.1", launcher_entry="race.py", release_notes="ARE 0.9.1 Bahrain Replay and Launcher update")
    meta["sha256"] = {name: hashlib.sha256(release_member_bytes(root, name)).hexdigest() for name in meta["sha256"]}
    if b"from production_bootstrap_090 import main" not in release_member_bytes(root, "race.py"):
        raise RuntimeError("Launcher compatibility entrypoint missing")
    path = root / "out" / "release-091" / "version.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(meta, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    print("ARE_091_PRODUCTION_PREFLIGHT_OK", stage_manifest())
