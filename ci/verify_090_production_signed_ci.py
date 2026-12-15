"""Production-signed 0.9.0 update + rollback acceptance in isolated CI only.

Uses the REAL published v0.8.4 updater source and the actual production
Ed25519-signed release bundle prepared by a separate Actions signing job.
Does not read private signing keys, touch user Data, contact the network or
publish a GitHub Release. A test-key-only check is NOT sufficient here.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"client"))
sys.path.insert(0,str(ROOT/"ci"))
import update_crypto as crypto
import update_worker as new_worker


def digest(b):
    return hashlib.sha256(b).hexdigest()


def verify_production_signed_ci(*,old_root,bundle,manifest):
    if os.environ.get("GITHUB_ACTIONS","").lower()!="true":
        raise RuntimeError("Production bundle install smoke requires a CI runner")
    temp=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    old_root=Path(old_root).resolve(strict=True)
    bundle=Path(bundle).resolve(strict=True)
    manifest=Path(manifest).resolve(strict=True)
    if not (old_root/"client"/"update_worker.py").is_file():
        raise RuntimeError("Missing published v0.8.4 updater checkout")
    old_worker_source=(old_root/"client"/"update_worker.py").read_bytes()
    if b"m['entry']!='race.py'" not in old_worker_source:
        raise RuntimeError("Published 0.8.4 updater contract not verified")
    if (old_root/"client"/"update_crypto.py").read_bytes() != (ROOT/"client"/"update_crypto.py").read_bytes():
        raise RuntimeError("Trusted signed-bundle parser compatibility changed")
    if old_root==ROOT:
        raise RuntimeError("Do not self-test an unverified working tree")

    keys=crypto.load_trusted_keys(ROOT/"keys"/"release-public.json")
    verified=crypto.validate_bundle(bundle,manifest.read_bytes(),keys,"v0.9.0")
    signed=verified["signed"]
    if signed["key_id"]!="primary" or signed["tag"]!="v0.9.0" or signed.get("bundle_protocol")!=2:
        raise RuntimeError("Wrong production signing identity")
    newfiles=verified["app_files"]
    meta=json.loads(newfiles["version.json"])
    if meta.get("launcher_entry")!="race.py" or meta.get("version")!="0.9.0":
        raise RuntimeError("Published Launcher compatibility bridge is missing")
    if "production_bootstrap_090.py" not in newfiles:
        raise RuntimeError("Missing integrated production bootstrap")
    shim=(ROOT/"ci"/"release090_legacy_entry.py").read_bytes()
    if newfiles["race.py"]!=shim:
        raise RuntimeError("Production signed launch bridge differs from reviewed source")
    if meta["sha256"]["race.py"]!=digest(shim):
        raise RuntimeError("Production bridge manifest hash mismatch")

    isolated=temp/"ARE-090-production-signed-test"
    if isolated.exists():
        raise RuntimeError("Production signed smoke path must be empty")
    base=isolated/"AI Race Engineer"
    base.mkdir(parents=True)
    base.resolve().relative_to(temp)

    old_metadata_raw=(ROOT/"app"/"version.json").read_bytes()
    old_meta=json.loads(old_metadata_raw)
    if old_meta.get("version")!="0.8.4":
        raise RuntimeError("Original 0.8.4 metadata must remain unchanged")
    oldfiles={name:(ROOT/"app"/name).read_bytes() for name in old_meta["sha256"]}
    for name,data in oldfiles.items():
        if digest(data)!=old_meta["sha256"][name]:
            raise RuntimeError("Original 0.8.4 source hash mismatch: "+name)
    oldfiles["version.json"]=old_metadata_raw
    oldhashes={name:digest(data) for name,data in oldfiles.items()}
    oldkey=digest(json.dumps(oldhashes,sort_keys=True).encode())[:20]
    oldfolder=base/"versions"/oldkey
    for name,data in oldfiles.items():
        path=oldfolder/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    (oldfolder/"manifest.json").write_text(json.dumps({
        "version":"0.8.4","legacy":False,
        "entry":"race.py","hashes":oldhashes
    }),encoding="utf-8")
    new_worker.verify_code_folder(oldfolder)
    for name in crypto.BUNDLE_FILES-{"app.areupdate"}:
        shutil.copyfile(old_root/"client"/name,base/name)
    shutil.copyfile(ROOT/"keys"/"release-public.json",base/"update_trust.json")
    (base/"active-version.txt").write_text(oldkey,encoding="utf-8")
    sentinel=base/"Data"/"recordings"/"unchanged.txt"
    sentinel.parent.mkdir(parents=True,exist_ok=True)
    sentinel.write_bytes(b"TEST_USER_DATA_UNCHANGED")
    before=sentinel.read_bytes()

    spec=importlib.util.spec_from_file_location(
        "published084_worker_prod_smoke",old_root/"client"/"update_worker.py")
    old_worker=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old_worker)
    result=old_worker.apply(base,bundle,manifest,"v0.9.0")
    if result["tag"]!="v0.9.0":
        raise RuntimeError("Production signed install reported wrong version")
    newkey=new_worker.verify_present(base)
    if newkey==oldkey:
        raise RuntimeError("Production signed update was not activated")
    newfolder=base/"versions"/newkey
    installed=new_worker.verify_code_folder(newfolder)
    if installed["entry"]!="race.py":
        raise RuntimeError("Published binary cannot execute versioned 0.9 bridge")
    if (newfolder/"race.py").read_bytes()!=shim:
        raise RuntimeError("Installed production bridge integrity mismatch")
    health=subprocess.run(
        [sys.executable,str(newfolder/"race.py"),"--healthcheck"],
        cwd=newfolder,capture_output=True,text=True,timeout=40,
        env={**os.environ,"LOCALAPPDATA":str(isolated)})
    if health.returncode!=0 or "ARE_090_PRODUCTION_BOOTSTRAP_OK" not in health.stdout:
        raise RuntimeError("Production installed application bootstrap failed")

    restored=new_worker.rollback(base)
    if restored!=oldkey or new_worker.verify_present(base)!=oldkey:
        raise RuntimeError("Production rollback failed to restore old version")
    if sentinel.read_bytes()!=before:
        raise RuntimeError("Production signed install or rollback changed saved user Data")
    for name in crypto.BUNDLE_FILES-{"app.areupdate"}:
        if (base/name).read_bytes()!=(old_root/"client"/name).read_bytes():
            raise RuntimeError("Production rollback changed old Launcher module")
    if (ROOT/"app"/"version.json").read_bytes()!=old_metadata_raw:
        raise RuntimeError("Production smoke modified signed 0.8.4 source")
    print("ARE_090_ACTUAL_PRODUCTION_SIGNED_084_UPGRADE_ROLLBACK_PASS")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--ci-production",action="store_true",required=True)
    parser.add_argument("--old-root",type=Path,required=True)
    parser.add_argument("--bundle",type=Path,required=True)
    parser.add_argument("--manifest",type=Path,required=True)
    args=parser.parse_args()
    verify_production_signed_ci(
        old_root=args.old_root,bundle=args.bundle,manifest=args.manifest)
