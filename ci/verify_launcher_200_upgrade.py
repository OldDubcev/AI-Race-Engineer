"""Verify the signed 2.0 package with the published 1.8.4 updater code."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path("previous/client").resolve()))
from launcher_binary_update import (
    MANIFEST_NAME, REPOSITORY, activate_desktop_shortcut, archive_name, embedded_trust, healthcheck,
    prepare_user_update, stage_runtime, verify_manifest,
)


def main():
    if os.name != "nt" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Run on an isolated Windows GitHub Actions runner")
    key = Path("previous/keys/release-public.json")
    old_package = Path("rollback")
    old_manifest = verify_manifest(
        (old_package / MANIFEST_NAME).read_bytes(), embedded_trust(key), "launcher-v1.8.4"
    )
    tag = "launcher-v2.0.0"
    names = (MANIFEST_NAME, archive_name("2.0.0"))
    assets = {
        f"https://github.com/{REPOSITORY}/releases/download/{tag}/{name}": Path("package") / name
        for name in names
    }
    release_index = json.dumps([{
        "tag_name": tag,
        "draft": False,
        "prerelease": False,
        "assets": [{"name": path.name, "browser_download_url": url} for url, path in assets.items()],
    }]).encode()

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
        # Existing 1.8.4 installations have a shortcut. Set it up using the
        # current helper, then exercise the historical updater unmodified.
        current_source = Path("client/launcher_binary_update.py").resolve()
        from runpy import run_path
        run_path(str(current_source))["activate_desktop_shortcut"](old_exe)
        previous_shortcut = shortcut.read_bytes()
        outcome = prepare_user_update(
            "1.8.4", key, runtime, fetcher=fetch,
            confirm=lambda version, notes: version == "2.0.0",
            shortcut_switch=activate_desktop_shortcut,
        )
        backup = runtime / "launcher-v2.0.0" / "previous-desktop-shortcut.lnk"
        if outcome != "updated" or backup.read_bytes() != previous_shortcut:
            raise RuntimeError("The updater did not activate 2.0.0 and preserve the old shortcut")
        backup.replace(shortcut)
        healthcheck(old_exe)
        if recording.read_bytes() != b"synthetic recording":
            raise RuntimeError("Update changed the synthetic recording")
        print("Signed 1.8.4 to 2.0.0 update and 1.8.4 rollback runtime passed")


if __name__ == "__main__":
    main()
