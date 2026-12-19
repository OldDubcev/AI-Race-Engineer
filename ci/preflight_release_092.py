"""Fail-closed v0.9.2 release staging; does not publish or sign.

Unlike earlier 0.9 releases, a Launcher-installed source version must carry
its OWN UI assets: Windows QA PyInstaller assets are not present in the
signed source bundle by default. Keep the 0.8.4 baseline immutable.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "ci"), str(ROOT / "app"), str(ROOT / "client")]

from preflight_release_090 import release_member_bytes as legacy_member_bytes
from stage_release_manifest_090 import build_manifest
from update_crypto import APP_FILES, MAX_MEMBERS, MAX_UNPACKED, safe_app_member
from ui.assets_090 import _NAMES

# Published Launcher 2.0.1 validates names with its immutable updater:
# hyphens are not accepted in signed assets. Store identical image bytes
# under underscore aliases inside the signed update; never loosen trust.
SIGNED_ASSET_SOURCES = {
    "assets/" + path.replace("-", "_"): "assets/" + path
    for path in _NAMES.values()
}
if len(SIGNED_ASSET_SOURCES) != len(set(_NAMES.values())):
    raise RuntimeError("Colliding version-safe asset aliases")
SIGNED_ASSETS = tuple(sorted(SIGNED_ASSET_SOURCES))


def release_member_bytes(root, name):
    """Provide strictly manifest-listed assets in addition to legacy modules."""
    root = Path(root)
    if name in SIGNED_ASSETS:
        asset = root / SIGNED_ASSET_SOURCES[name]
        if not asset.is_file() or asset.is_symlink():
            raise RuntimeError("Missing or unsafe G4 release asset: " + name)
        data = asset.read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError("Not a PNG: " + name)
        return data
    return legacy_member_bytes(root, name)


def stage_manifest(root=ROOT):
    root = Path(root)
    gate = json.loads((root / "docs" / "ARE_092_RELEASE_ACCEPTANCE.json").read_text("utf-8"))
    if (gate.get("version") != "0.9.2"
            or gate.get("g4_qa_owner_accepted") is not True
            or gate.get("g4_qa_pr") != 150
            or not isinstance(gate.get("evidence"), str)
            or len(gate["evidence"].strip()) < 50):
        raise RuntimeError("G4 owner acceptance for 0.9.2 is missing")
    notes = root / "docs" / "release-notes" / "v0.9.2.md"
    if not notes.is_file() or len(notes.read_text("utf-8").strip()) < 400:
        raise RuntimeError("0.9.2 release notes are missing")
    meta = build_manifest(root / "app")  # verifies untouched 0.8.4 baseline
    meta.update(version="0.9.2", launcher_entry="race.py",
                release_notes="ARE 0.9.2 LIVE ANALYTICS MVP, verified G4 alerts")
    for name in SIGNED_ASSETS:
        if not safe_app_member(name):
            raise RuntimeError("Unexpected update asset path: " + name)
        meta["sha256"][name] = hashlib.sha256(release_member_bytes(root, name)).hexdigest()
    meta["sha256"] = {
        name: hashlib.sha256(release_member_bytes(root, name)).hexdigest()
        for name in sorted(meta["sha256"])
    }
    if b"from production_bootstrap_090 import main" not in release_member_bytes(root, "race.py"):
        raise RuntimeError("Launcher compatibility entrypoint missing")
    if len(meta["sha256"]) + 1 > MAX_MEMBERS:
        raise RuntimeError("0.9.2 source bundle exceeds update member cap")
    total = sum(len(release_member_bytes(root, name)) for name in meta["sha256"])
    if total > MAX_UNPACKED:
        raise RuntimeError("0.9.2 source exceeds extracted package size")
    for name in ("live_engineer_feed.py", "verified_facts.py",
                 "analytics_rules.py", "measured_race_status.py",
                 "ui/live_engineer_screen.py", "ui/live_screens_090.py",
                 "ui/onboarding_091.py"):
        if name not in meta["sha256"]:
            raise RuntimeError("G4 production module absent: " + name)
    if not APP_FILES - {"version.json"} <= meta["sha256"].keys():
        raise RuntimeError("Launcher source compatibility broken")
    path = root / "out" / "release-092" / "version.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(meta, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")
    return path


if __name__ == "__main__":
    print("ARE_092_PRODUCTION_PREFLIGHT_OK", stage_manifest(ROOT))
