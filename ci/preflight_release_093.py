"""Stage the signed source update with the exact immutable voice descriptor.

Launcher v2.0.1 package protocol/limits remain untouched. Voice archive is a
separate release asset, authenticated by the source bundle's signed metadata.
Does not authorize publication; the release workflow runs signed install and
rollback first.
"""
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"ci"), str(ROOT/"app"), str(ROOT/"client")]
from preflight_candidate_093 import stage_candidate
from preflight_release_092 import release_member_bytes
from voice_component import archive_name, descriptor, install, COMPONENT_VERSION, MODEL
from voice_pack.build_windows_piper import MODEL_HASH


def stage_manifest(root=ROOT):
    root = Path(root)
    component = root/"out"/"voice-pack-093"/"component"
    spec = descriptor(json.loads((component/"voice-component.json").read_text("utf-8")))
    if (spec["version"] != COMPONENT_VERSION or spec["release_tag"] != "v0.9.3"
            or spec["files"][MODEL]["sha256"] != MODEL_HASH):
        raise RuntimeError("The approved Ruslan component is not pinned")
    archive = component/archive_name(spec["version"])
    # Verify both the complete archive and all executable/model/DLL files.
    with tempfile.TemporaryDirectory(prefix="ARE-093-preflight-") as tmp:
        install(spec, Path(tmp)/"cache", archive=archive)
    meta = json.loads(stage_candidate(root, voice_spec=spec).read_text("utf-8"))
    meta["release_notes"] = "ARE 0.9.3 intelligent radio engineer, approved Ruslan and Replay radio journal"
    dest = root/"out"/"release-093"/"version.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(meta, ensure_ascii=False, sort_keys=True, indent=2)+"\n", encoding="utf-8")
    print("ARE_093_PRODUCTION_SOURCE_AND_VOICE_PREFLIGHT_PASS")
    return dest


if __name__ == "__main__":
    stage_manifest()
