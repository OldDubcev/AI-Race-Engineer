"""Approved 0.9.0 Windows portable app, distinct from unsigned QA Candidate.

May only execute after the complete compact release contract and source
manifest pass preflight. EXE itself is not Authenticode signed; the separately
published source update bundle is Ed25519 signed by ci/build_release.py.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

from preflight_release_090 import ROOT, stage_manifest
from ui_assets_manifest_090 import pyinstaller_preview_asset_args
from generate_brand_assets import build as build_brand_icon
from windows_version_info import build_version_file

OUT = ROOT / "out" / "windows-090-release"
NAME = "AI Race Engineer"


def command(root=ROOT):
    if os.name != "nt":
        raise RuntimeError("Release EXE must be built on Windows")
    root = Path(root)
    metadata_file = stage_manifest(root)
    return portable_command(root, metadata_file, OUT)


def portable_command(root, metadata_file, out):
    """Assemble Windows packaging arguments for already staged metadata."""
    meta = json.loads(metadata_file.read_text(encoding="utf-8"))
    app = root / "app"
    icon = build_brand_icon()
    version_file = build_version_file(
        out / "resources", product="AI Race Engineer",
        description="AI Race Engineer", original_filename=NAME + ".exe",
        version=meta["version"])
    return [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onedir", "--windowed",
        "--name", NAME,
        "--icon", str(icon),
        "--version-file", str(version_file),
        "--distpath", str(out / "dist"),
        "--workpath", str(out / "build"),
        "--specpath", str(out / "spec"),
        "--paths", str(app),
        "--paths", str(root / "ci"),
        "--hidden-import", "g1_integrated_host_090",
        "--hidden-import", "profiles",
        "--hidden-import", "ui.onboarding",
        "--hidden-import", "ui.bug_report",
        "--hidden-import", "PIL._tkinter_finder",
        "--collect-submodules", "ui",
        "--add-data", str(metadata_file) + os.pathsep + ".",
        *pyinstaller_preview_asset_args(root),
        str(app / "production_bootstrap_090.py"),
    ]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(command(), check=True, cwd=ROOT)
    exe = OUT / "dist" / NAME / (NAME + ".exe")
    if not exe.is_file():
        raise RuntimeError("Approved 0.9.0 portable EXE missing")
    print("ARE_090_RELEASE_PORTABLE_BUILT", exe)


if __name__ == "__main__":
    main()
