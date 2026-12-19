"""Exercise the signed transition with real Windows shortcut activation."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

from runpy import run_path

sys.path.insert(0, str(Path("client").resolve()))
from launcher_binary_update import (
    MANIFEST_NAME, REPOSITORY, activate_desktop_shortcut, archive_name, embedded_trust, healthcheck,
    prepare_user_update, release_manifest_name, stage_runtime, verify_manifest,
)


def restore_shortcut(backup, shortcut):
    """Stage next to the shortcut so replacement works across drives."""
    data = backup.read_bytes()
    with NamedTemporaryFile(dir=shortcut.parent, suffix=".lnk", delete=False) as file:
        staged = Path(file.name)
    try:
        staged.write_bytes(data)
        staged.replace(shortcut)
        if shortcut.read_bytes() != data:
            raise RuntimeError("Rollback shortcut differs from the saved copy")
    finally:
        staged.unlink(missing_ok=True)


def main():
    if os.name != "nt" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Run on an isolated Windows GitHub Actions runner")
    key = Path("previous/keys/release-public.json")
    old_package = Path("rollback")
    old_manifest = verify_manifest(
        (old_package / MANIFEST_NAME).read_bytes(), embedded_trust(key), "launcher-v1.8.4"
    )
    tag = "launcher-v2.0.0"
    names = (release_manifest_name(tag), archive_name("2.0.0"))
    assets = {
        f"https://github.com/{REPOSITORY}/releases/download/{tag}/{name}": Path("package") / name
        for name in names
    }
    release = {
        "tag_name": tag,
        "draft": False,
        "prerelease": False,
        "assets": [{"name": path.name, "browser_download_url": url} for url, path in assets.items()],
    }
    release_index = json.dumps([release]).encode()
    old_updater = run_path("previous/client/launcher_binary_update.py")
    if old_updater["pick_newer_release"]("1.8.4", [release]) is not None:
        raise RuntimeError("Published 1.8.4 would offer a direct update")
    bridge_archive = Path("transition") / archive_name("1.8.5")
    bridge_manifest = verify_manifest(
        (bridge_archive.parent / MANIFEST_NAME).read_bytes(),
        embedded_trust(key), "launcher-v1.8.5",
    )

    def fetch(url, maximum):
        if url == f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=50":
            data = release_index
        else:
            data = assets[url].read_bytes()
        if len(data) > maximum:
            raise RuntimeError("Candidate fixture exceeds download limit")
        return data

    with TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
        root = Path(folder)
        os.environ["LOCALAPPDATA"] = str(root)
        base = root / "AI Race Engineer"
        recording = base / "Data" / "recordings" / "fixture.bin"
        recording.parent.mkdir(parents=True)
        recording.write_bytes(b"synthetic recording")
        runtime = base / "launcher-runtimes"
        old_exe = stage_runtime(old_manifest, old_package / old_manifest["filename"], runtime)
        desktop = Path(subprocess.check_output(
            ["powershell.exe", "-NoProfile", "-Command",
             "[Environment]::GetFolderPath('DesktopDirectory')"], text=True
        ).strip())
        shortcut = desktop / "AI Race Engineer.lnk"
        if shortcut.exists():
            raise RuntimeError("The isolated runner already has an ARE desktop shortcut")
        activate_desktop_shortcut(old_exe)
        previous_shortcut = shortcut.read_bytes()
        bridge_exe = stage_runtime(bridge_manifest, bridge_archive, runtime)
        subprocess.run([str(bridge_exe), "--probe-transition-identity"], check=True, timeout=45)
        activate_desktop_shortcut(bridge_exe)
        bridge_shortcut = shortcut.read_bytes()
        bridge_backup = bridge_exe.parent.parent / "previous-desktop-shortcut.lnk"
        if bridge_backup.read_bytes() != previous_shortcut:
            raise RuntimeError("Transition did not preserve the 1.8.4 shortcut")
        outcome = prepare_user_update(
            "1.8.5", key, runtime, fetcher=fetch,
            confirm=lambda version, notes: version == "2.0.0",
            shortcut_switch=activate_desktop_shortcut,
        )
        backup = runtime / "launcher-v2.0.0" / "previous-desktop-shortcut.lnk"
        if outcome != "updated" or backup.read_bytes() != bridge_shortcut:
            raise RuntimeError("The updater did not activate 2.0.0 and preserve the 1.8.5 shortcut")
        restore_shortcut(backup, shortcut)
        healthcheck(bridge_exe)
        restore_shortcut(bridge_backup, shortcut)
        healthcheck(old_exe)
        if recording.read_bytes() != b"synthetic recording":
            raise RuntimeError("Update changed the synthetic recording")
        print("Signed 1.8.4 to 1.8.5 to 2.0.0 upgrade and both rollbacks passed")


if __name__ == "__main__":
    main()
