"""Unsigned 0.9 candidate EXE, separate from G3 QA and signed 0.8.4.

This packager is intentionally fail-closed until a dedicated 0.9 metadata
manifest exists. Never sign, publish, or install from this script.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from ui_assets_manifest_090 import pyinstaller_preview_asset_args

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "windows-090-candidate"
NAME = "AI Race Engineer 0.9 Candidate"


def validate_candidate_metadata(root=ROOT, manifest_path=None):
    # The CI script is executed from ci/, so app/ is not importable by default.\n    # Validate metadata here without importing the Tk production entrypoint.\n    app = Path(root) / "app"
    manifest_path = Path(manifest_path) if manifest_path is not None else app / "version.json"
    metadata = json.loads(manifest_path.read_text("utf-8"))
    import re
    version = metadata.get("version")
    if not isinstance(version, str) or re.fullmatch(r"0\\.9\\.\\d+", version) is None:
        raise RuntimeError("ARE 0.9 production bootstrap requires 0.9.x metadata")
    if metadata.get("product") != "AI Race Engineer":
        raise RuntimeError("Unexpected application product")
    members = metadata.get("sha256")
    if not isinstance(members, dict) or not members:
        raise RuntimeError("Candidate requires a complete 0.9 manifest")
    required = {"storage.py", "bug_reports.py", "profiles.py",
                "production_bootstrap_090.py", "g1_integrated_host_090.py"}
    if not required.issubset(members):
        raise RuntimeError("Candidate manifest is missing required modules")
    for name, digest in members.items():
        rel = Path(name)
        if (rel.is_absolute() or ".." in rel.parts or not isinstance(digest, str)
                or len(digest) != 64):
            raise RuntimeError("Invalid candidate manifest member")
        file = app / rel
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Candidate manifest hash mismatch: " + name)
    return version


def command(root=ROOT):
    if os.name != "nt":
        raise RuntimeError("0.9 candidate EXE must be built on Windows")
    root = Path(root)
    from stage_candidate_manifest_090 import build_manifest
    staged = root / "out" / "windows-090-candidate" / "candidate-metadata"
    staged.mkdir(parents=True, exist_ok=True)
    metadata_file = staged / "version.json"
    metadata_file.write_text(json.dumps(build_manifest(root / "app"), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    validate_candidate_metadata(root, metadata_file)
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
        "--add-data", str(metadata_file) + os.pathsep + ".",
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
