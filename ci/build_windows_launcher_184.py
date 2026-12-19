"""Build the independent complete onedir Launcher 1.8.4 runtime.

No change to the signed application or published Launcher v1.8.2.
Actual publication and release signing require explicit later approval.
"""
import json
import os
from pathlib import Path
import subprocess

from build_windows_launcher_182 import command as launcher_182_command, ROOT
from windows_version_info import build_version_file
from ui_assets_manifest_090 import verify_assets, verify_race_visuals

OUT = ROOT / "out" / "windows-launcher-184"
VERSION = "1.8.4"
META = ROOT / "release" / "launcher-184.json"


def command(*, version=VERSION, meta_path=META, output=OUT):
    if os.name != "nt":
        raise RuntimeError("Launcher must be frozen on Windows")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if (meta.get("schema") != "ARE-LAUNCHER-184-v1"
            or meta.get("launcher_version") != version
            or meta.get("launcher_tag") != "launcher-v" + version
            or meta.get("self_update_manifest") != "launcher-release.json"
            or meta.get("type") != "launcher-binary-only"
            or meta.get("signed_app_assets_unchanged") is not True):
        raise RuntimeError("Launcher 1.8.4 packaging contract mismatch")
    verify_assets(ROOT)
    verify_race_visuals(ROOT)
    argv = launcher_182_command()
    version_file = build_version_file(
        output / "resources", product="AI Race Engineer",
        description="AI Race Launcher",
        original_filename="AI Race Launcher.exe", version=version,
    )
    for name, value in (
        ("--version-file", version_file),
        ("--distpath", output / "dist"),
        ("--workpath", output / "build"),
        ("--specpath", output / "spec"),
    ):
        argv[argv.index(name) + 1] = str(value)
    # The binary updater must ship inside the frozen EXE. App release bundles
    # are independently signed and are not changed by this builder.
    argv[-1:-1] = [
        "--hidden-import", "launcher_binary_update",
        "--add-data", str(meta_path) + os.pathsep + "bootstrap",
    ]
    return argv


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(command(), check=True, cwd=ROOT)
    exe = OUT / "dist" / "AI Race Launcher" / "AI Race Launcher.exe"
    if not exe.is_file():
        raise RuntimeError("Launcher 1.8.4 frozen EXE missing")
    print("ARE_LAUNCHER_184_BUILT", exe)


if __name__ == "__main__":
    main()
