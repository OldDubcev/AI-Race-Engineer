"""UNSIGNED v0.9.3 candidate preflight; never authorizes or signs a release.

The QA candidate is intentionally allowed BEFORE physical PS5 owner approval.
A separate accepted release gate must be written before any production signing.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "ci"), str(ROOT / "app"), str(ROOT / "client")]
from stage_release_manifest_090 import build_manifest
from preflight_release_092 import SIGNED_ASSETS, release_member_bytes
from update_crypto import APP_FILES, MAX_MEMBERS, MAX_UNPACKED, safe_app_member

REQUIRED = (
    "live_race_context.py",
    "live_coaching_rules.py",
    "live_engineer_feed.py",
    "engineer_preferences.py",
    "verified_facts.py",
    "ui/live_engineer_screen.py",
    "ui/live_screens_090.py",
    "voice_component.py",
)


def stage_candidate(root=ROOT, voice_spec=None):
    root = Path(root)
    meta = build_manifest(root / "app")  # validates immutable v0.8.4 baseline
    meta.update(version="0.9.3", launcher_entry="race.py",
                release_notes="ARE 0.9.3 intelligent LIVE engineer / unsigned candidate only")
    if voice_spec is not None:
        from voice_component import descriptor
        meta["voice_component"] = descriptor(voice_spec)
    # Launcher v2.0.1 must install the reviewed 0.9 source bridge, not the
    # immutable legacy 0.8.4 race.py contained in the baseline inventory.
    meta["sha256"]["race.py"] = hashlib.sha256(release_member_bytes(root, "race.py")).hexdigest()
    for name in SIGNED_ASSETS:
        meta["sha256"][name] = hashlib.sha256(release_member_bytes(root, name)).hexdigest()
    members = meta["sha256"]
    if not set(REQUIRED) <= set(members) or not APP_FILES - {"version.json"} <= set(members):
        raise RuntimeError("v0.9.3 candidate missing required source modules")
    if len(members) + 1 > MAX_MEMBERS:
        raise RuntimeError("v0.9.3 candidate exceeds updater member cap")
    total = 0
    for name in sorted(members):
        if not safe_app_member(name):
            raise RuntimeError("Invalid candidate member: " + name)
        data = release_member_bytes(root, name)
        total += len(data)
        if hashlib.sha256(data).hexdigest() != members[name]:
            raise RuntimeError("Candidate source hash mismatch: " + name)
    if total > MAX_UNPACKED:
        raise RuntimeError("Candidate source exceeds updater size limit")
    if b"from production_bootstrap_090 import main" not in release_member_bytes(root, "race.py"):
        raise RuntimeError("Published Launcher compatibility entrypoint missing")
    path = root / "out" / "release-093-candidate" / "version.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(meta, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice-descriptor", type=Path)
    args = parser.parse_args()
    spec = json.loads(args.voice_descriptor.read_text("utf-8")) if args.voice_descriptor else None
    print("ARE_093_UNSIGNED_CANDIDATE_PREFLIGHT_PASS", stage_candidate(voice_spec=spec))
