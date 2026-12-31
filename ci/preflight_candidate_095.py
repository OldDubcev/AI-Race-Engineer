"""Unsigned isolated 0.9.5 Windows candidate; no signing or publication."""
import io
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

from preflight_candidate_093 import ROOT, stage_candidate
from preflight_candidate_094 import download,BUNDLE_SHA,VOICE_SHA,REQUIRED as FOUNDATION
from build_windows_release_090 import portable_command
from voice_component import descriptor,install

REQUIRED=FOUNDATION|{"setup_traffic.py","setup_run_evidence.py","setup_corner_phases.py","setup_diagnostics.py",
    "setup_knowledge.py","live_setup_advisor.py","live_setup_evaluation.py","local_engineer_ai.py","ai_component.py","weekend_intelligence.py","setup_wheel_rotation.py","setup_ab_experiment.py","setup_intelligence.py",
    "setup_experiment_store.py","setup_recommendation_gate.py","setup_qualifying_briefing.py",
    "profile_portability_095.py","ui/profile_transfer_095.py","engineer_conversation.py","engineer_voice.py"}


def stage_095(root,voice_spec):
    meta=json.loads(stage_candidate(root,voice_spec=voice_spec).read_text("utf-8"))
    if not REQUIRED<=set(meta["sha256"]):
        raise RuntimeError("Missing SETUP LAB Intelligence members")
    if meta["voice_component"]["archive_sha256"]!=VOICE_SHA:
        raise RuntimeError("Voice model changed")
    meta.update(version="0.9.5",candidate_only=True,
                release_notes="0.9.5 SETUP LAB Intelligence / unsigned isolated QA candidate")
    out=Path(root)/"out/windows-095-candidate"
    out.mkdir(parents=True,exist_ok=True)
    manifest=out/"version.json"
    manifest.write_text(json.dumps(meta,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    return manifest


def main():
    root=ROOT
    out=root/"out/windows-095-candidate"
    out.mkdir(parents=True,exist_ok=True)
    bundle=out/"previous.bundle.zip"
    download("AI-Race-Engineer.bundle.zip",bundle,BUNDLE_SHA,1361302)
    # Reuse the EXACT pinned published voice descriptor from 0.9.3.
    with zipfile.ZipFile(bundle) as outer:
        with zipfile.ZipFile(io.BytesIO(outer.read("app.areupdate"))) as inner:
            old=json.loads(inner.read("version.json"))
    spec=descriptor(old["voice_component"])
    if old["version"]!="0.9.3" or spec["version"]!="1.0.0" or spec["archive_sha256"]!=VOICE_SHA or spec["release_tag"]!="v0.9.3":
        raise RuntimeError("Unexpected published voice descriptor")
    manifest=stage_095(root,spec)
    subprocess.run(portable_command(root,manifest,out),check=True,cwd=root)
    archive=out/"voice.zip"
    download("ARE-Voice-Ruslan-v1.0.0-Windows-x64.zip",archive,VOICE_SHA,spec["archive_size"])
    command=install(spec,out/"voice-cache",archive=archive)
    shutil.copytree(Path(command[0]).parent,out/"dist/AI Race Engineer/voice/ARE-Piper")
    print("ARE_095_UNSIGNED_CANDIDATE_BUILT")


if __name__=="__main__":
    main()
