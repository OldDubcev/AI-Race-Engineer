"""Review-only 0.9 source bundle manifest; never changes signed 0.8.4.

This module does not authorize a release, sign, or publish anything.
It inventories source modules and supported assets for the v2 updater.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
sys.path.insert(0, str(ROOT / "client"))
from update_crypto import APP_FILES, MAX_MEMBERS, safe_app_member

REQUIRED = frozenset({
    "production_bootstrap_090.py", "g1_integrated_host_090.py",
    "production_context_090.py", "production_live_090.py",
    "recording_sink_090.py", "live_service_090.py",
    "profiles.py", "bug_reports.py", "ui/bug_report.py",
    "ui/app_shell_090.py", "ui/owned_replay_host_090.py",
})


def build_manifest(app=APP):
    app = Path(app)
    old = json.loads((app / "version.json").read_text(encoding="utf-8"))
    if old.get("version") != "0.8.4" or old.get("product") != "AI Race Engineer":
        raise RuntimeError("Expected unchanged 0.8.4 metadata")
    if old.get("bundle_protocol") != 2 or old.get("data_schema") != 1:
        raise RuntimeError("Unsupported baseline package or data schema")
    for name, expected in old["sha256"].items():
        path = app / name
        if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise RuntimeError("0.8.4 baseline source modified: " + name)

    hashes = {}
    for path in sorted(app.rglob("*")):
        if not path.is_file():
            continue
        name = path.relative_to(app).as_posix()
        if name == "version.json":
            continue
        if not safe_app_member(name):
            continue
        if path.is_symlink():
            raise RuntimeError("Symlink in release source: " + name)
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    if not (APP_FILES - {"version.json"}) <= hashes.keys() or not REQUIRED <= hashes.keys():
        raise RuntimeError("Missing 0.9 release modules")
    if len(hashes) + 1 > MAX_MEMBERS:
        raise RuntimeError("0.9 source inventory exceeds signed ZIP member limit")
    return {
        "product": "AI Race Engineer",
        "version": "0.9.0",
        "data_schema": 1,
        "bundle_protocol": 2,
        "release_notes": "ARE 0.9.0 release source inventory; pending acceptance and signing",
        "sha256": dict(sorted(hashes.items())),
    }


def main():
    manifest = build_manifest()
    path = ROOT / "out" / "release-090-review" / "version.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("ARE_090_REVIEW_ONLY_MANIFEST", path, len(manifest["sha256"]))


if __name__ == "__main__":
    main()
