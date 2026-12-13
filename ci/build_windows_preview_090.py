"""Build the isolated ARE 0.9 LIVE visual preview on Windows.

This does NOT publish a signed release or alter the current 0.8.x packager,
launcher runtime, production tag, installed user data, or profile registry.
"""
import os
from pathlib import Path
import subprocess
import sys

from ui_assets_manifest_090 import pyinstaller_preview_asset_args

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "windows-preview-090"


def command():
    if os.name != "nt":
        raise RuntimeError("ARE 0.9 preview EXE can only be built on Windows")
    assets = pyinstaller_preview_asset_args(ROOT)
    return [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onedir", "--windowed",
        "--name", "AI Race Engineer 0.9 Preview",
        "--distpath", str(OUT / "dist"),
        "--workpath", str(OUT / "build"),
        "--specpath", str(OUT / "spec"),
        "--paths", str(ROOT / "app"),
        "--hidden-import", "PIL._tkinter_finder",
        *assets,
        str(ROOT / "ci" / "preview_live_090.py"),
    ]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(command(), cwd=ROOT, check=True)
    app = OUT / "dist" / "AI Race Engineer 0.9 Preview"
    exe = app / "AI Race Engineer 0.9 Preview.exe"
    if not exe.is_file():
        raise RuntimeError("Windows Preview EXE was not produced")
    for name in ("car-top.png", "hud-radar.png"):
        found = list(app.rglob(name))
        if not found:
            raise RuntimeError("Missing bundled visual resource: " + name)
    print("ARE_090_PREVIEW_BUILT:", exe)


if __name__ == "__main__":
    main()
