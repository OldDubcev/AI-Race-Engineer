"""Stage ACTUAL signed v0.9.0 release into disposable Windows CI launcher data.

Do NOT use an unsigned 0.9 candidate or current working-tree app sources.
The only application bytes used here come from the already published release,
verified with the versioned Ed25519 production public key and all SHA-256s.
"""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"client"))
from update_crypto import validate_bundle, load_trusted_keys
from update_worker import prepare_new_version, atomic_write, verify_present


def stage(bundle, manifest, *, env=os.environ):
    if env.get("GITHUB_ACTIONS")!="true":
        raise RuntimeError("Only disposable GitHub Actions CI is authorized")
    temp=Path(env["RUNNER_TEMP"]).resolve(strict=True)
    local=Path(env["LOCALAPPDATA"]).resolve(strict=True)
    try:
        local.relative_to(temp)
    except ValueError as exc:
        raise RuntimeError("CI LOCALAPPDATA must be under RUNNER_TEMP") from exc
    if local==temp:
        raise RuntimeError("Require a dedicated isolated LOCALAPPDATA")
    base=local/"AI Race Engineer"
    if base.exists() or base.is_symlink():
        raise RuntimeError("Refusing to overwrite an existing installation")
    bundle=Path(bundle).resolve(strict=True)
    manifest=Path(manifest).resolve(strict=True)
    keys=load_trusted_keys(ROOT/"keys"/"release-public.json")
    verified=validate_bundle(bundle,manifest.read_bytes(),keys,"v0.9.0")
    signed=verified["signed"]
    if signed.get("tag")!="v0.9.0" or signed.get("key_id")!="primary":
        raise RuntimeError("Invalid production signing identity")
    meta=json.loads(verified["app_files"]["version.json"])
    if meta.get("version")!="0.9.0" or meta.get("launcher_entry")!="race.py":
        raise RuntimeError("Expected reviewed v0.9.0 legacy-launcher bridge")
    if "production_bootstrap_090.py" not in verified["app_files"]:
        raise RuntimeError("Actual signed 0.9 integrated bootstrap missing")
    base.mkdir(parents=True,exist_ok=False)
    atomic_write(base/"update_trust.json",
                 (ROOT/"keys"/"release-public.json").read_bytes())
    key=prepare_new_version(base,verified,"v0.9.0")
    for name,payload in verified["manager_files"].items():
        atomic_write(base/name,payload)
    atomic_write(base/"active-version.txt",key.encode("ascii"))
    if verify_present(base)!=key:
        raise RuntimeError("Signed v0.9.0 install could not be verified")
    # Give CI a fake recording sentinel to prove the 1.8.2 launcher never
    # overwrites 0.8.4 recordings. Never load a real user database.
    sentinel=base/"Data"/"recordings"/"unchanged.txt"
    atomic_write(sentinel,b"ARE-182-CI-FAKE-USER-DATA")
    print(key)
    return key


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--ci",action="store_true",required=True)
    parser.add_argument("--bundle",type=Path,required=True)
    parser.add_argument("--manifest",type=Path,required=True)
    args=parser.parse_args()
    stage(args.bundle,args.manifest)
