"""Release gate: authentic v0.9.3 -> v0.9.4 update via Launcher 2.0.1.

Runs in isolated Windows CI only. Validates signed source resources, real
Launcher host boot/probe, Data preservation and signed rollback.
"""
import argparse
import importlib.util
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
from preflight_release_092 import SIGNED_ASSETS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--new", type=Path, required=True)
    parser.add_argument("--launcher", type=Path, required=True)
    parser.add_argument("--voice", type=Path, required=True)
    args = parser.parse_args()
    if os.name != "nt" or os.environ.get("GITHUB_ACTIONS", "").lower() != "true":
        raise RuntimeError("Signed release compatibility gate requires Windows CI")
    temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    base = temp / "ARE-094-production-signed-test" / "AI Race Engineer"
    if base.exists():
        raise RuntimeError("Release compatibility sandbox must be empty")
    base.mkdir(parents=True)
    keys = crypto.load_trusted_keys(ROOT / "keys" / "release-public.json")
    old = crypto.validate_bundle(args.old / crypto.ASSET,
        (args.old / crypto.MANIFEST).read_bytes(), keys, "v0.9.3")
    new = crypto.validate_bundle(args.new / crypto.ASSET,
        (args.new / crypto.MANIFEST).read_bytes(), keys, "v0.9.4")
    if new["signed"]["key_id"] != "primary":
        raise RuntimeError("Unexpected release signing key")
    old_voice_spec = json.loads(old["app_files"]["version.json"])["voice_component"]
    new_voice_spec = json.loads(new["app_files"]["version.json"])["voice_component"]
    if new_voice_spec != old_voice_spec or new_voice_spec["release_tag"] != "v0.9.3":
        raise RuntimeError("0.9.4 must reuse the exact published 0.9.3 voice")
    if json.loads(new["app_files"]["version.json"]).get("candidate_only") is not None:
        raise RuntimeError("Signed release must not use candidate data root")
    missing = set(SIGNED_ASSETS) - set(new["app_files"])
    if missing:
        raise RuntimeError("v0.9.4 signed bundle omitted G4 assets: " + repr(missing))
    for name in SIGNED_ASSETS:
        if not new["app_files"][name].startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError("Invalid signed visual resource: " + name)
    oldkey = worker.prepare_new_version(base, old, "v0.9.3")
    for name, data in old["manager_files"].items():
        worker.atomic_write(base / name, data)
    worker.atomic_write(base / "active-version.txt", oldkey.encode())
    worker.atomic_write(base / "update_trust.json",
                        (ROOT / "keys" / "release-public.json").read_bytes())
    sentinel = base / "Data" / "recordings" / "keep-existing.txt"
    worker.atomic_write(sentinel, b"DO_NOT_TOUCH")
    published_launcher = launcher.verify_manifest(
        (args.launcher / "launcher-release.json").read_bytes(),
        keys, "launcher-v2.0.1")
    launcher.unpack_verified(published_launcher,
        args.launcher / "AI-Race-Launcher-v2.0.1-Windows.zip",
        args.launcher / "unpacked")
    executables = list((args.launcher / "unpacked").rglob("AI Race Launcher.exe"))
    if len(executables) != 1:
        raise RuntimeError("Published Launcher 2.0.1 executable not found")
    exe = executables[0]
    env = dict(os.environ, ARE_LAUNCHER_BASE=str(base),
               LOCALAPPDATA=str(base.parent))
    def probe(key, flag):
        subprocess.run([str(exe), "--run-version", key, flag],
                       env=env, check=True, timeout=90)
    probe(oldkey, "--healthcheck")
    # Seed the actual old installation's verified voice cache before updating.
    voice_archive = args.voice / "ARE-Voice-Ruslan-v1.0.0-Windows-x64.zip"
    old_voice_path = base / "versions" / oldkey / "voice_component.py"
    old_module = importlib.util.spec_from_file_location("signed_are_voice_existing",old_voice_path)
    old_voice = importlib.util.module_from_spec(old_module)
    old_module.loader.exec_module(old_voice)
    cache = base/"VoiceEngine"/"components"
    old_command = old_voice.install(old_voice_spec,cache,archive=voice_archive)
    # Use the published worker, not a standalone direct file copy.
    command = ("import pathlib,sys; p=pathlib.Path(sys.argv[1]); "
               "sys.path.insert(0,str(p)); import update_worker as w; "
               "w.apply(p,pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]),'v0.9.4')")
    subprocess.run([sys.executable, "-c", command, str(base),
                    str(args.new / crypto.ASSET),
                    str(args.new / crypto.MANIFEST)],
                   env=env, check=True, timeout=85)
    newkey = worker.verify_present(base)
    if newkey == oldkey:
        raise RuntimeError("0.9.4 version was not activated")
    installed = base / "versions" / newkey
    for name in SIGNED_ASSETS:
        asset = installed / name
        if not asset.is_file() or asset.read_bytes() != new["app_files"][name]:
            raise RuntimeError("Installed G4 PNG missing/altered: " + name)
    # This tests the real signed version's resolver, not the repository
    # source tree or the PyInstaller QA bundle.
    module_path = installed / "ui" / "assets_090.py"
    spec = importlib.util.spec_from_file_location("signed_are_assets_094", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Signed asset loader missing")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in ("live_race", "live_analytics", "race_car_top", "logo", "setup_lab"):
        target = module.asset_file(name)
        if not target.is_file() or installed not in target.parents:
            raise RuntimeError("Signed version did not resolve its own resources: " + name)
    # Install exactly the separately published voice asset using the signed
    # installed app's implementation and descriptor (no temporary URL override).
    voice_path = installed / "voice_component.py"
    spec_module = importlib.util.spec_from_file_location("signed_are_voice_094", voice_path)
    voice = importlib.util.module_from_spec(spec_module)
    spec_module.loader.exec_module(voice)
    component_spec = voice.descriptor(json.loads((installed/"version.json").read_text("utf-8"))["voice_component"])
    if component_spec != old_voice_spec:
        raise RuntimeError("Signed source voice descriptor differs from installed v0.9.3")
    def no_network(*_):
        raise RuntimeError("Verified voice cache was not reused")
    command = voice.install(component_spec, cache, fetch=no_network)
    if command != old_command:
        raise RuntimeError("Voice cache identity changed")
    probe(newkey, "--healthcheck")
    probe(newkey, "--probe-startup-imports")
    env["ARE_PROBE_VOICE_COMPONENT"] = "1"
    probe(newkey, "--probe-host")  # published Launcher, real Ruslan synthesis, no UDP
    env.pop("ARE_PROBE_VOICE_COMPONENT")
    rollback = ("import pathlib,sys; p=pathlib.Path(sys.argv[1]); "
                "sys.path.insert(0,str(p)); import update_worker as w; w.rollback(p)")
    subprocess.run([sys.executable, "-c", rollback, str(base)],
                   env=env, check=True, timeout=85)
    if worker.verify_present(base) != oldkey:
        raise RuntimeError("Rollback did not restore v0.9.3")
    probe(oldkey, "--healthcheck")
    if voice.install(component_spec, cache, fetch=no_network) != command:
        raise RuntimeError("Rollback touched the independent voice component")
    if sentinel.read_bytes() != b"DO_NOT_TOUCH":
        raise RuntimeError("Upgrade/rollback touched stored recordings")
    print("ARE_094_SIGNED_LAUNCHER201_UPGRADE_ASSETS_VOICE_ROLLBACK_PASS")


if __name__ == "__main__":
    main()
