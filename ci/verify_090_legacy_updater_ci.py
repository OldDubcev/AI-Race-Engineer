"""CI-only signed test-key migration from ACTUAL v0.8.4 updater to v0.9.

Never uses the production signing key, never contacts GitHub, never publishes
artifacts, never touches the user's LOCALAPPDATA. The source of old_worker is
a separate actions/checkout of the published v0.8.4 tag. This proves that the
old updater can install the new 0.9 "race.py" bridge and the new updater can
rollback without modifying Data.
"""
import argparse
import base64
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"client"))
sys.path.insert(0,str(ROOT/"ci"))
import update_crypto as c
import update_worker as new_worker
from stage_release_manifest_090 import build_manifest


def digest(b):
    return hashlib.sha256(b).hexdigest()


def zip_data(content):
    result=io.BytesIO()
    with zipfile.ZipFile(result,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,value in sorted(content.items()):
            z.writestr(name,value)
    return result.getvalue()


def install_legacy_test_key(old_root):
    if os.environ.get("GITHUB_ACTIONS","").lower()!="true":
        raise RuntimeError("Only allowed in a disposable GitHub Actions runner")
    temp=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    old_root=Path(old_root).resolve(strict=True)
    old_client=old_root/"client"
    old_source=(old_client/"update_worker.py").read_bytes()
    if b"m['entry']!='race.py'" not in old_source:
        raise RuntimeError("Old updater checkout is not the published 0.8.4 contract")
    if (old_client/"update_crypto.py").read_bytes() != (ROOT/"client"/"update_crypto.py").read_bytes():
        raise RuntimeError("Trusted bundle validator is not byte-compatible")
    # Ensure no code can address the real OS user's AppData.
    isolated=temp/"ARE-090-old-updater-test"
    if isolated.exists():
        raise RuntimeError("CI staging directory already exists")
    base=isolated/"AI Race Engineer"
    base.mkdir(parents=True)
    base.resolve().relative_to(temp)

    old_metadata_raw=(ROOT/"app"/"version.json").read_bytes()
    old_meta=json.loads(old_metadata_raw)
    if old_meta.get("version")!="0.8.4":
        raise RuntimeError("Baseline must remain signed v0.8.4")
    # build_manifest() also verifies every source hash of signed v0.8.4.
    fresh=build_manifest(ROOT/"app")
    oldfiles={name:(ROOT/"app"/name).read_bytes() for name in old_meta["sha256"]}
    oldfiles["version.json"]=old_metadata_raw
    oldhashes={name:digest(data) for name,data in oldfiles.items()}
    oldkey=digest(json.dumps(oldhashes,sort_keys=True).encode())[:20]
    oldfolder=base/"versions"/oldkey
    for name,data in oldfiles.items():
        dest=oldfolder/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
    (oldfolder/"manifest.json").write_text(json.dumps({
        "version":"0.8.4","legacy":False,
        "entry":"race.py","hashes":oldhashes
    }),encoding="utf-8")
    new_worker.verify_code_folder(oldfolder)
    for name in c.BUNDLE_FILES-{"app.areupdate"}:
        shutil.copyfile(old_client/name,base/name)
    (base/"active-version.txt").write_text(oldkey,encoding="utf-8")

    key=Ed25519PrivateKey.generate()  # explicitly disposable test key
    pub=key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
    (base/"update_trust.json").write_text(json.dumps({
        "primary":base64.b64encode(pub).decode("ascii")
    }),encoding="utf-8")
    sentinel=base/"Data"/"recordings"/"unchanged.txt"
    sentinel.parent.mkdir(parents=True,exist_ok=True)
    sentinel.write_bytes(b"TEST_USER_DATA_UNCHANGED")
    before=sentinel.read_bytes()

    bridge=(ROOT/"ci"/"release090_legacy_entry.py").read_bytes()
    if b"from production_bootstrap_090 import main" not in bridge:
        raise RuntimeError("Missing vetted v0.9 entry bridge")
    fresh["sha256"]["race.py"]=digest(bridge)
    fresh["launcher_entry"]="race.py"
    fresh["release_notes"]="ARE 0.9 synthetic signing test; not publishable"
    newfiles={
        name:(bridge if name=="race.py" else (ROOT/"app"/name).read_bytes())
        for name in fresh["sha256"]
    }
    newfiles["version.json"]=json.dumps(
        fresh,ensure_ascii=False,sort_keys=True).encode("utf-8")
    appzip=zip_data(newfiles)
    managers={
        name:(ROOT/"client"/name).read_bytes()
        for name in c.BUNDLE_FILES-{"app.areupdate"}
    }
    outer=zip_data({**managers,"app.areupdate":appzip})
    signed={
        "product":"AI Race Engineer","tag":"v0.9.0",
        "filename":c.ASSET,"sha256":digest(outer),
        "size":len(outer),"key_id":"primary","data_schema":1,
        "min_manager":c.MANAGER_VERSION,"bundle_protocol":2,
        "app_members":sorted(newfiles),
        "manager_members":sorted({**managers,"app.areupdate":appzip}),
    }
    manifest=json.dumps({
        "signed":signed,
        "signature":base64.b64encode(key.sign(c.canonical(signed))).decode("ascii")
    },ensure_ascii=False).encode("utf-8")
    archive=isolated/c.ASSET
    document=isolated/c.MANIFEST
    archive.write_bytes(outer)
    document.write_bytes(manifest)
    c.validate_bundle(archive,manifest,{"primary":pub},"v0.9.0")

    # Import the actual published source worker, not a mock/modified copy.
    spec=importlib.util.spec_from_file_location(
        "published084_worker",old_client/"update_worker.py")
    old_worker=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old_worker)
    result=old_worker.apply(base,archive,document,"v0.9.0")
    assert result["tag"]=="v0.9.0"
    newkey=new_worker.verify_present(base)
    if newkey==oldkey:
        raise RuntimeError("Signed v0.9 source was not activated")
    newfolder=base/"versions"/newkey
    m=new_worker.verify_code_folder(newfolder)
    if m["entry"]!="race.py":
        raise RuntimeError("Legacy installed v0.9 entry is incorrect")
    probe=subprocess.run(
        [sys.executable,str(newfolder/"race.py"),"--healthcheck"],
        cwd=newfolder,capture_output=True,text=True,timeout=40,
        env={**os.environ,"LOCALAPPDATA":str(isolated)})
    if probe.returncode!=0 or "ARE_090_PRODUCTION_BOOTSTRAP_OK" not in probe.stdout:
        raise RuntimeError("Legacy shim failed to start integrated 0.9 application")

    restored=new_worker.rollback(base)
    if restored!=oldkey or new_worker.verify_present(base)!=oldkey:
        raise RuntimeError("Rollback did not restore installed 0.8.4")
    if sentinel.read_bytes()!=before:
        raise RuntimeError("Old user Data changed during signed install or rollback")
    for name in c.BUNDLE_FILES-{"app.areupdate"}:
        if (base/name).read_bytes()!=(old_client/name).read_bytes():
            raise RuntimeError("Rollback failed to restore old client module")
    if (ROOT/"app"/"version.json").read_bytes()!=old_metadata_raw:
        raise RuntimeError("Working source baseline was modified")
    print("ARE_090_ACTUAL_084_WORKER_TESTKEY_SIGNED_UPGRADE_ROLLBACK_PASS")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--test-key",action="store_true",required=True)
    parser.add_argument("--old-root",type=Path,required=True)
    args=parser.parse_args()
    install_legacy_test_key(args.old_root)
