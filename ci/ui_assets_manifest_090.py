"""ARE 0.9 asset inclusion contract for future PyInstaller builds.

DO NOT invoke from deployed v0.8.4 packaging: release manifests / frozen
launcher are not upgraded here. Future ARE 0.9 packager must opt in.
"""
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
REQUIRED = (
    "branding/are-logo.png", "branding/are-logo.svg",
    "branding/are-window-icon.png", "branding/are-window-icon.ico",
    "icons/overview.png", "icons/pace.png", "icons/compare.png",
    "icons/debrief.png", "icons/tyres.png", "icons/replay.png",
    "icons/profiles.png",
)


def verify_assets(root=ROOT):
    base = Path(root) / "assets"
    absent = [name for name in REQUIRED if not (base / name).is_file()]
    if absent:
        raise FileNotFoundError("Не хватает ассетов ARE 0.9: " + ", ".join(absent))
    for rel in REQUIRED:
        path = base / rel
        if path.suffix == ".png" and path.read_bytes()[:8] != b"\\x89PNG\\r\\n\\x1a\\n":
            raise ValueError(f"Недопустимый PNG: {rel}")
        if path.suffix == ".ico" and path.read_bytes()[:4] != b"\\x00\\x00\\x01\\x00":
            raise ValueError(f"Недопустимый ICO: {rel}")
    return True


def pyinstaller_asset_args(root=ROOT):
    """Use ONLY in a new 0.9 packager, not the current 0.8.x release gate."""
    verify_assets(root)
    base = Path(root) / "assets"
    return ["--add-data", f"{base}{os.pathsep}assets",
            "--icon", str(base / "branding" / "are-window-icon.ico")]
