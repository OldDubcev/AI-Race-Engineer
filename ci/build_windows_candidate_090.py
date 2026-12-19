"""Unsigned 0.9 candidate EXE, separate from G3 QA and signed 0.8.4.

This packager is intentionally fail-closed until a dedicated 0.9 metadata
manifest exists. Never sign, publish, or install from this script.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from ui_assets_manifest_090 import pyinstaller_preview_asset_args
from windows_version_info import build_version_file

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "windows-090-candidate"
NAME = "AI Race Engineer 0.9 Candidate"


def validate_candidate_metadata(root=ROOT, manifest_path=None):
    # The CI script is executed from ci/, so app/ is not importable by default.
    # Validate metadata here without importing the Tk production entrypoint.
    app = Path(root) / "app"
    manifest_path = Path(manifest_path) if manifest_path is not None else app / "version.json"
    metadata = json.loads(manifest_path.read_text("utf-8"))
    import re
    version = metadata.get("version")
    if not isinstance(version, str) or re.fullmatch(r"0\.9\.\d+", version) is None:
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


def command(root=ROOT, *, version="0.9.0"):
    if os.name != "nt":
        raise RuntimeError("0.9 candidate EXE must be built on Windows")
    root = Path(root)
    from stage_candidate_manifest_090 import build_manifest
    manifest = build_manifest(root / "app", version=version)
    if version == "0.9.0":
        out, name = root / "out" / OUT.name, NAME
    else:
        out, name = root / "out" / "windows-091-candidate", "AI Race Engineer 0.9.1 Candidate"
    staged = out / "candidate-metadata"
    staged.mkdir(parents=True, exist_ok=True)
    metadata_file = staged / "version.json"
    metadata_file.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    validate_candidate_metadata(root, metadata_file)
    version_args = []
    if version == "0.9.1":
        resource = build_version_file(staged, product="AI Race Engineer",
                                      description=name, original_filename=name + ".exe",
                                      version=version)
        version_args = ["--version-file", str(resource)]
    assets = pyinstaller_preview_asset_args(root)
    return [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onedir", "--windowed",
        "--name", name,
        *version_args,
        "--distpath", str(out / "dist"),
        "--workpath", str(out / "build"),
        "--specpath", str(out / "spec"),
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=("0.9.0", "0.9.1"), default="0.9.0")
    options = parser.parse_args(argv)
    cmd = command(version=options.version)
    subprocess.run(cmd, cwd=ROOT, check=True)
    name = cmd[cmd.index("--name") + 1]
    exe = Path(cmd[cmd.index("--distpath") + 1]) / name / (name + ".exe")
    if not exe.is_file():
        raise FileNotFoundError("Unsigned 0.9 candidate EXE missing")
    print("ARE_090_UNSIGNED_CANDIDATE_EXE:", exe, flush=True)


if __name__ == "__main__":
    main()
