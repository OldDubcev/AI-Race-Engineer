"""Windows frozen Launcher 2.0 build candidate. Not a publication workflow."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from build_windows_launcher_182 import command as old_launcher, ROOT
from ui_assets_manifest_090 import verify_assets, verify_race_visuals
from windows_version_info import build_version_file

OUT = ROOT / "out" / "windows-launcher-200"
VERSION = "2.0.0"
META = ROOT / "release" / "launcher-200.json"
ART = ROOT / "assets" / "launcher2" / "visuals.zip"
ICONS = ROOT / "assets" / "launcher2" / "icons.png"


def command(version=VERSION):
    if os.name != "nt":
        raise RuntimeError("Build v2 on Windows only")
    metadata_file = META if version == VERSION else ROOT / "release" / "launcher-201.json"
    meta = json.loads(metadata_file.read_text(encoding="utf-8"))
    if (meta.get("schema") != "ARE-LAUNCHER-200-v1"
            or meta.get("launcher_version") != version
            or meta.get("launcher_tag") != "launcher-v" + version
            or meta.get("self_update_manifest") != "launcher-release.json"
            or meta.get("signed_app_assets_unchanged") is not True):
        raise RuntimeError("Launcher 2.0 release metadata contract mismatch")
    if not ART.is_file():
        raise RuntimeError("Missing actual original artwork assets")
    with ART.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    if sha != meta["visuals_archive_sha256"]:
        raise RuntimeError("Designer artwork assets differ from approved hash")
    if not ICONS.is_file():
        raise RuntimeError("Original graphic icon asset is missing")
    with ICONS.open("rb") as stream:
        icon_sha = hashlib.file_digest(stream,"sha256").hexdigest()
    if icon_sha != meta["icons_sprite_sha256"]:
        raise RuntimeError("Artist-produced icon sprite differs from approved hash")
    # Build script runs from ci/, but new signed-host UI lives in client/.
    sys.path.insert(0, str(ROOT / "client"))
    from launcher_v2_ui import asset_paths
    asset_paths(ROOT / "assets")
    verify_assets(ROOT)
    verify_race_visuals(ROOT)
    argv = old_launcher()
    file_version = build_version_file(
        OUT / "resources", product="AI Race Engineer",
        description="AI Race Launcher",
        original_filename="AI Race Launcher.exe", version=version,
    )
    for flag, value in (
        ("--version-file", file_version),
        ("--distpath", OUT / "dist"),
        ("--workpath", OUT / "build"),
        ("--specpath", OUT / "spec"),
    ):
        argv[argv.index(flag) + 1] = str(value)
    argv[-1:-1] = [
        "--hidden-import", "launcher_binary_update",
        "--hidden-import", "launcher_v2_ui",
        "--hidden-import", "launcher_v2_bridge",
        "--hidden-import", "PIL.ImageTk",
        "--add-data", str(metadata_file) + os.pathsep + "bootstrap",
        "--add-data", str(ROOT / "assets/branding/are-window-icon.ico") + os.pathsep + "assets/branding",
        "--add-data", str(ART) + os.pathsep + "assets/launcher2",
        "--add-data", str(ICONS) + os.pathsep + "assets/launcher2",
    ]
    return argv


def main():
    version = sys.argv[1] if len(sys.argv) > 1 else VERSION
    if version not in (VERSION, "2.0.1"):
        raise RuntimeError("Unreviewed Launcher version")
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(command(version), check=True, cwd=ROOT)
    exe = OUT / "dist" / "AI Race Launcher" / "AI Race Launcher.exe"
    if not exe.is_file():
        raise RuntimeError("Frozen Launcher 2.0 not built")
    print("ARE_LAUNCHER_200_CANDIDATE_BUILT", exe)


if __name__ == "__main__":
    main()
