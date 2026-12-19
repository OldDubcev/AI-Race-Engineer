"""Verify production-signed 0.9.0 to 0.9.1 upgrade and rollback on Windows CI."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "client"), str(ROOT / "ci")]
import update_crypto as crypto
import update_worker as worker
import launcher_binary_update as launcher


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--new", type=Path, required=True)
    parser.add_argument("--launcher", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS", "").lower() != "true" or os.name != "nt":
        raise RuntimeError("Production install gate requires Windows CI")
    temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    base = temp / "ARE-091-production-signed-test" / "AI Race Engineer"
    if base.exists():
        raise RuntimeError("Install smoke directory must be empty")
    base.mkdir(parents=True)
    keys = crypto.load_trusted_keys(ROOT / "keys" / "release-public.json")
    old = crypto.validate_bundle(args.old / crypto.ASSET, (args.old / crypto.MANIFEST).read_bytes(), keys, "v0.9.0")
    new = crypto.validate_bundle(args.new / crypto.ASSET, (args.new / crypto.MANIFEST).read_bytes(), keys, "v0.9.1")
    if new["signed"]["key_id"] != "primary":
        raise RuntimeError("Unexpected signing identity")
    oldkey = worker.prepare_new_version(base, old, "v0.9.0")
    for name, data in old["manager_files"].items():
        worker.atomic_write(base / name, data)
    worker.atomic_write(base / "active-version.txt", oldkey.encode())
    worker.atomic_write(base / "update_trust.json", (ROOT / "keys" / "release-public.json").read_bytes())
    sentinel = base / "Data" / "recordings" / "unchanged.txt"
    worker.atomic_write(sentinel, b"DATA_INTACT")
    published_launcher = launcher.verify_manifest((args.launcher / "launcher-release.json").read_bytes(), keys, "launcher-v1.8.4")
    launcher.unpack_verified(published_launcher, args.launcher / "AI-Race-Launcher-v1.8.4-Windows.zip", args.launcher / "unpacked")
    exe, = (args.launcher / "unpacked").rglob("AI Race Launcher.exe")
    env = dict(os.environ, ARE_LAUNCHER_BASE=str(base), LOCALAPPDATA=str(base.parent))

    def health(key):
        subprocess.run([str(exe), "--run-version", key, "--healthcheck"], env=env, check=True, timeout=40)

    health(oldkey)
    installed_worker = "import pathlib,sys; p=pathlib.Path(sys.argv[1]); sys.path.insert(0,str(p)); import update_worker as w; w.apply(p,pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]),'v0.9.1')"
    subprocess.run([sys.executable, "-c", installed_worker, str(base), str(args.new / crypto.ASSET), str(args.new / crypto.MANIFEST)], env=env, check=True, timeout=75)
    newkey = worker.verify_present(base)
    if newkey == oldkey:
        raise RuntimeError("Upgrade did not activate")
    health(newkey)
    rollback_worker = "import pathlib,sys; p=pathlib.Path(sys.argv[1]); sys.path.insert(0,str(p)); import update_worker as w; w.rollback(p)"
    subprocess.run([sys.executable, "-c", rollback_worker, str(base)], env=env, check=True, timeout=75)
    if worker.verify_present(base) != oldkey:
        raise RuntimeError("Rollback failed")
    health(oldkey)
    if sentinel.read_bytes() != b"DATA_INTACT":
        raise RuntimeError("User Data changed")
    for name, data in old["manager_files"].items():
        if (base / name).read_bytes() != data:
            raise RuntimeError("Rollback changed published manager: " + name)
    print("ARE_091_PRODUCTION_SIGNED_UPGRADE_ROLLBACK_PASS")


if __name__ == "__main__":
    main()
