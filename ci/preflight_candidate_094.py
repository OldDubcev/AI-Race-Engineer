"""Unsigned, isolated 0.9.4 candidate. Reuse pinned 0.9.3 voice; no publishing."""
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import urllib.request
import zipfile

from preflight_candidate_093 import ROOT, stage_candidate
from build_windows_release_090 import portable_command
from voice_component import descriptor, install, _HTTPSRedirect

BASE="https://github.com/OldDubcev/AI-Race-Engineer/releases/download/v0.9.3/"
BUNDLE_SHA="d9ddd63870151e865d2069a0b947f2cfde3cc6335279bc8fc376ac0abb608fb4"
VOICE_SHA="49b932a90560e290872398e28bcb04d6a8f81e2bdb1de83e637acdc5e1bb257e"
REQUIRED={"setup_telemetry.py","dynamics_telemetry.py","data_core_replay.py",
          "weekend_engineering.py","setup_history.py","setup_lab_model.py",
          "ui/setup_lab_screen.py","assets/icons/setup_lab.png"}


def download(name,path,digest,size):
    opener=urllib.request.build_opener(_HTTPSRedirect())
    h=hashlib.sha256()
    n=0
    with opener.open(urllib.request.Request(BASE+name,headers={"User-Agent":"ARE-candidate-QA"}),timeout=45) as response, path.open("xb") as out:
        while True:
            chunk=response.read(1024*1024)
            if not chunk:
                break
            n+=len(chunk)
            if n>size:
                raise RuntimeError("Published asset exceeds pinned length")
            h.update(chunk)
            out.write(chunk)
    if n!=size or h.hexdigest()!=digest:
        raise RuntimeError("Published asset does not match pinned release")


def main():
    root=ROOT
    out=root/"out/windows-094-candidate"
    out.mkdir(parents=True,exist_ok=True)
    bundle=out/"previous.bundle.zip"
    download("AI-Race-Engineer.bundle.zip",bundle,BUNDLE_SHA,1361302)
    with zipfile.ZipFile(bundle) as outer:
        with zipfile.ZipFile(io.BytesIO(outer.read("app.areupdate"))) as inner:
            old=json.loads(inner.read("version.json"))
    spec=descriptor(old["voice_component"])
    if old["version"]!="0.9.3" or spec["version"]!="1.0.0" or spec["archive_sha256"]!=VOICE_SHA or spec["release_tag"]!="v0.9.3":
        raise RuntimeError("Unexpected published voice descriptor")
    meta=json.loads(stage_candidate(root,voice_spec=spec).read_text("utf-8"))
    if not REQUIRED<=set(meta["sha256"]):
        raise RuntimeError("Missing SETUP LAB signed-layout members")
    meta.update(version="0.9.4",candidate_only=True,
                release_notes="0.9.4 SETUP LAB Foundation / unsigned isolated QA candidate")
    manifest=out/"version.json"
    manifest.write_text(json.dumps(meta,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    subprocess.run(portable_command(root,manifest,out),check=True,cwd=root)
    archive=out/"voice.zip"
    download("ARE-Voice-Ruslan-v1.0.0-Windows-x64.zip",archive,VOICE_SHA,spec["archive_size"])
    command=install(spec,out/"voice-cache",archive=archive)
    dst=out/"dist/AI Race Engineer/voice/ARE-Piper"
    shutil.copytree(Path(command[0]).parent,dst)
    print("ARE_094_UNSIGNED_CANDIDATE_BUILT",len(meta["sha256"])+1,"members")


if __name__=="__main__":
    main()
