"""Launcher 1.8.2: standalone frozen host with real 0.9 runtime deps.

Never edits the signed application 0.9.0 or 0.8.4 baseline. Reuses proven
1.8.1 bootstrap/crypto packaging but collects 0.9 dynamic import closure
(including concurrent.futures and hmac absent from the shipped 1.8.1 EXE).
"""
import json
import os
from pathlib import Path
import subprocess

from build_windows_launcher import ROOT, command as legacy_command
from windows_version_info import build_version_file
from ui_assets_manifest_090 import verify_assets, verify_race_visuals

OUT = ROOT / "out" / "windows-launcher-182"
META = ROOT / "release" / "launcher-182.json"
VERSION = "1.8.2"

# PyInstaller does not automatically see imports from signed source bundles
# downloaded AFTER a launcher binary was frozen. Include all reviewed UI
# submodules and dynamic stdlib families explicitly.
REQUIRED_HIDDEN = (
    "hmac", "concurrent", "concurrent.futures", "secrets",
    "ssl", "urllib.request", "email.message", "logging",
    "importlib.resources", "asyncio",
)
REQUIRED_COLLECTIONS = (
    "ui", "concurrent", "asyncio", "email", "http",
    "urllib", "importlib", "logging",
)


def command():
    if os.name != "nt":
        raise RuntimeError("Launcher 1.8.2 must be built on Windows")
    meta = json.loads(META.read_text(encoding="utf-8"))
    baseline = json.loads((ROOT / "app" / "version.json").read_text("utf-8"))
    delivery = json.loads((ROOT / "release" / "project-delivery.json").read_text("utf-8"))
    if (meta.get("schema") != "ARE-LAUNCHER-182-v1"
            or meta.get("launcher_version") != VERSION
            or meta.get("launcher_tag") != "launcher-v1.8.2"
            or meta.get("compatible_app_release") != "v0.9.0"
            or meta.get("type") != "launcher-binary-only"
            or meta.get("signed_app_assets_unchanged") is not True
            or baseline.get("version") != "0.8.4"
            or delivery.get("launcher_version") != "1.8.1"):
        raise RuntimeError("Launcher 1.8.2 independent release contract mismatch")
    # Versioned signed 0.9 source resolves its graphics through the frozen
    # host's _MEIPASS/assets. Missing PNGs are a release blocker, not a
    # runtime fallback to untrusted or user-supplied paths.
    verify_assets(ROOT)
    verify_race_visuals(ROOT)
    argv = legacy_command()
    version_file = build_version_file(
        OUT / "resources", product="AI Race Engineer",
        description="AI Race Launcher",
        original_filename="AI Race Launcher.exe", version=VERSION)
    for name, value in (
        ("--version-file", version_file),
        ("--distpath", OUT / "dist"),
        ("--workpath", OUT / "build"),
        ("--specpath", OUT / "spec"),
    ):
        index = argv.index(name)
        argv[index+1] = str(value)
    extra = []
    for module in REQUIRED_HIDDEN:
        extra += ["--hidden-import", module]
    for package in REQUIRED_COLLECTIONS:
        extra += ["--collect-submodules", package]
    extra += ["--add-data", str(ROOT / "assets") + os.pathsep + "assets"]
    argv[-1:-1] = extra
    return argv


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(command(), check=True, cwd=ROOT)
    exe = OUT / "dist" / "AI Race Launcher" / "AI Race Launcher.exe"
    if not exe.is_file():
        raise RuntimeError("Launcher 1.8.2 binary was not built")
    print("ARE_LAUNCHER_182_BUILT", exe)


if __name__ == "__main__":
    main()
