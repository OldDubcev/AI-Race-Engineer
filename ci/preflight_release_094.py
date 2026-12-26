"""Production 0.9.4 staging; owner-approved source and published Ruslan reuse.

The versioned 0.8.4 baseline and Launcher protocol stay immutable.
The release workflow still requires the signed install/rollback gate.
"""
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"ci"), str(ROOT/"app"), str(ROOT/"client")]
from preflight_candidate_093 import stage_candidate
from preflight_release_092 import release_member_bytes
from preflight_candidate_094 import BUNDLE_SHA, VOICE_SHA, REQUIRED
from voice_component import descriptor
import update_crypto as crypto

PINNED_DIRS = {"app", "assets", "client", "keys", "release"}
QA_IDS = {"QA-%02d" % i for i in range(1,11)}


def assert_acceptance(root):
    root = Path(root)
    gate = json.loads((root/"docs"/"ARE_094_RELEASE_ACCEPTANCE.json").read_text("utf-8"))
    if (gate.get("version") != "0.9.4" or gate.get("scope_contract") != "SETUP LAB Foundation"
            or gate.get("owner_release_approved") is not True
            or not re.fullmatch(r"[a-f0-9]{40}", gate.get("candidate_commit", ""))
            or not str(gate.get("approval_reference","")).startswith("https://github.com/OldDubcev/AI-Race-Engineer/issues/179#issuecomment-")
            or gate.get("qa") != dict.fromkeys(QA_IDS,"PASS")):
        raise RuntimeError("0.9.4 owner acceptance missing")
    pins = gate.get("reviewed_source_trees")
    if not isinstance(pins, dict) or set(pins) != PINNED_DIRS:
        raise RuntimeError("0.9.4 reviewed source inventory missing")
    for name in sorted(pins):
        actual = subprocess.check_output(["git","rev-parse","HEAD:"+name],
                                        cwd=root,text=True).strip()
        if actual != pins[name]:
            raise RuntimeError("Owner-reviewed source changed: "+name)
    subprocess.run(["git","diff","--quiet","HEAD","--",*sorted(PINNED_DIRS)],
                   cwd=root,check=True)
    if subprocess.check_output(["git","ls-files","--others","--exclude-standard","--",*sorted(PINNED_DIRS)],
                               cwd=root,text=True).strip():
        raise RuntimeError("Unexpected untracked release sources")
    notes = root/"docs"/"release-notes"/"v0.9.4.md"
    if not notes.is_file() or len(notes.read_text("utf-8").strip()) < 400:
        raise RuntimeError("0.9.4 release notes missing")
    return gate


def previous_voice(root=ROOT):
    root = Path(root)
    old = root/"out"/"release-093"
    bundle = old/crypto.ASSET
    if crypto.sha256(bundle) != BUNDLE_SHA:
        raise RuntimeError("Published 0.9.3 bundle identity changed")
    payload = crypto.validate_bundle(bundle,(old/crypto.MANIFEST).read_bytes(),
        crypto.load_trusted_keys(root/"keys"/"release-public.json"),"v0.9.3")
    old_meta = json.loads(payload["app_files"]["version.json"])
    spec = descriptor(old_meta["voice_component"])
    if (old_meta["version"] != "0.9.3" or spec["version"] != "1.0.0"
            or spec["release_tag"] != "v0.9.3" or spec["archive_sha256"] != VOICE_SHA):
        raise RuntimeError("Unexpected published Ruslan descriptor")
    return spec


def stage_manifest(root=ROOT):
    root = Path(root)
    assert_acceptance(root)
    spec = previous_voice(root)
    meta = json.loads(stage_candidate(root,voice_spec=spec).read_text("utf-8"))
    if not REQUIRED <= set(meta["sha256"]):
        raise RuntimeError("Required SETUP LAB release modules missing")
    if "candidate_only" in meta or meta.get("signed") is False:
        raise RuntimeError("Unsigned candidate metadata is not production")
    meta.update(version="0.9.4",
                release_notes="ARE 0.9.4 SETUP LAB Foundation: Data Core, weekend context, setup history and comparison")
    target = root/"out"/"release-094"/"version.json"
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(meta,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("ARE_094_PRODUCTION_PREFLIGHT_PASS")
    return target


if __name__ == "__main__":
    stage_manifest()
