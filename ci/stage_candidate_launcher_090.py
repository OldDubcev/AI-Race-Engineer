"""CI-only staging of unsigned 0.9 source for a real frozen Launcher smoke.

Never installs locally, signs, publishes, migrates, or changes v0.8.4.
Only usable inside a clean GitHub Actions runner temporary directory.
Crypto verification of a separately test-key-signed bundle is covered by
tests/test_090_signed_update_rollback.py; this tests frozen host dispatch.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))
from stage_release_manifest_090 import build_manifest
from update_worker import verify_code_folder


def stage_unsigned_ci_source(root=ROOT, environ=None):
    environ = os.environ if environ is None else environ
    if environ.get("GITHUB_ACTIONS", "").lower() != "true":
        raise RuntimeError("Only an isolated GitHub Actions runner may stage source")
    runner_temp = Path(environ["RUNNER_TEMP"]).resolve(strict=True)
    local = Path(environ["LOCALAPPDATA"]).resolve()
    if (local == runner_temp or not local.is_relative_to(runner_temp)
            or local.name != "ARE-090-launcher-e2e"):
        raise RuntimeError("Refusing non-isolated LOCALAPPDATA")

    base = local / "AI Race Engineer"
    if base.exists():
        raise RuntimeError("CI launcher staging requires an empty installed root")
    app = Path(root) / "app"
    client = Path(root) / "client"
    manifest = build_manifest(app)
    if manifest.get("version") != "0.9.0" or manifest.get("bundle_protocol") != 2:
        raise RuntimeError("Unexpected candidate source version")

    files = {name: (app / name).read_bytes() for name in manifest["sha256"]}
    for name, data in files.items():
        if hashlib.sha256(data).hexdigest() != manifest["sha256"][name]:
            raise RuntimeError("Source changed during unsigned staging: " + name)
    files["version.json"] = (
        json.dumps(manifest, ensure_ascii=False, sort_keys=True) + "\n"
    ).encode("utf-8")
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    key = hashlib.sha256(
        json.dumps(hashes, sort_keys=True).encode("utf-8")
    ).hexdigest()[:20]
    folder = base / "versions" / key
    for name, data in files.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (folder / "manifest.json").write_text(json.dumps({
        "version": "0.9.0", "legacy": False,
        "entry": "production_bootstrap_090.py", "hashes": hashes,
    }, sort_keys=True), encoding="utf-8")
    verify_code_folder(folder)

    for name in ("manager.py", "update_center.py", "update_crypto.py",
                 "update_worker.py", "release_history.json"):
        shutil.copyfile(client / name, base / name)
    shutil.copyfile(Path(root) / "keys" / "release-public.json",
                    base / "update_trust.json")
    (base / "active-version.txt").write_text(key, encoding="utf-8")
    if (base / "Data").exists() or (local / "AI Race Engineer 0.9").exists():
        raise RuntimeError("Staging unexpectedly wrote to application data")
    return key


def main():
    parser = argparse.ArgumentParser(description="Unsigned 0.9 Launcher CI smoke")
    parser.add_argument("--ci-unsigned", action="store_true", required=True)
    parser.parse_args()
    print(stage_unsigned_ci_source())


if __name__ == "__main__":
    main()
