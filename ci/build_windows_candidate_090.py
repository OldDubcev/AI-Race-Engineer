"""Unsigned 0.9 candidate EXE, separate from G3 QA and signed 0.8.4.

This packager is intentionally fail-closed until a dedicated 0.9 metadata
manifest exists. Never sign, publish, or install from this script.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

from ui_assets_manifest_090 import pyinstaller_preview_asset_args

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "windows-090-candidate"
NAME = "AI Race Engineer 0.9 Candidate"


def validate_candidate_metadata(root=ROOT):
    from production_bootstrap_090 import validate_version
    version = validate_version(Path(root) / "app")
    metadata = json.loads((Path(root) / "app" / "version.json").read_text("utf-8"))
    if not isinstance(metadata.get("sha256"), dict):
        raise RuntimeError("Candidate requires a complete 0.9 manifest")
    return version


def command(root=ROOT):
    if os.name != "nt":
        raise RuntimeError("0.9 candidate EXE must be built on Windows")
    root = Path(root)
    validate_candidate_metadata(root)
    assets = pyinstaller_preview_asset_args(root)
    return [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onedir", "--windowed",
        "--name", NAME,
        "--distpath", str(root / "out" / "windows-090-candidate" / "dist"),
        "--workpath", str(root / "out" / "windows-090-candidate" / "build"),
        "--specpath", str(root / "out" / "windows-090-candidate" / "spec"),
        "--paths", str(root / "app"),
        "--paths", str(root / "ci"),
        "--hidden-import", "g1_integrated_host_090",
        "--hidden-import", "profiles",
        "--hidden-import", "ui.onboarding",
        "--hidden-import", "ui.bug_report",
        "--hidden-import", "PIL._tkinter_finder",
        "--collect-submodules", "ui",
        "--add-data", str(root / "app" / "version.json") + os.pathsep + ".",
        *assets,
        str(root / "app" / "production_bootstrap_090.py"),
    ]


def main():
    cmd = command()
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, cwd=ROOT, check=True)
    exe = OUT / "dist" / NAME / (NAME + ".exe")
    if not exe.is_file():
        raise FileNotFoundError("Unsigned 0.9 candidate EXE missing")
    print("ARE_090_UNSIGNED_CANDIDATE_EXE:", exe, flush=True)


if __name__ == "__main__":
    main()
