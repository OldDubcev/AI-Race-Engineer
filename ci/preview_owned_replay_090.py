"""Opt-in ARE 0.9 REAL saved Replay GUI — separate offline preview.

Usage (with installed ARE 0.8.4 / game fully closed):
    python ci/preview_owned_replay_090.py --offline --data-root "C:\\...\\AI Race Engineer\\Data"

NO --demo, no automatic profile creation, no content writes, no migration,
no network, and no integration with production race.py. Data root must be
explicitly provided; do not guess from the current user's home directory.

The offline status predicate is conservative, not a cross-process locking
guarantee; the user MUST shut down the old ARE and game before launching.
"""
import argparse
from pathlib import Path
import sys
import time
import tkinter as tk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from ui.app_shell_090 import AppShell090
from ui.offline_registry_090 import OfflineProfileRegistry090
from ui.owned_replay_host_090 import OwnedReplayHost090

MIN_IDLE_SECONDS = 120


def is_safe_completed_recording(path, *, now=None):
    """False only for conservative offline idle evidence.

    True means busy/unknown and must not be opened. mtime and sidecars are
    heuristic safety gates, not a cross-process lease; caller must require
    --offline and tell user to close the running app.
    """
    try:
        path = Path(path)
        if path.suffix.lower() != ".sqlite" or path.is_symlink() or not path.is_file():
            return True
        if any(parent.is_symlink() for parent in path.parents):
            return True
        if any(Path(str(path) + suffix).exists() for suffix in
               ("-wal", "-shm", "-journal")):
            return True
        stat = path.stat()
        if stat.st_size <= 0:
            return True
        moment = time.time() if now is None else now
        if moment - stat.st_mtime < MIN_IDLE_SECONDS:
            return True
        return False
    except (OSError, ValueError, TypeError):
        return True


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="ARE 0.9 offline owned Replay")
    parser.add_argument("--data-root", type=Path, required=True,
                        help="Existing path to AI Race Engineer/Data")
    parser.add_argument("--offline", action="store_true",
                        help="I closed the installed ARE and F1 game / recording")
    args = parser.parse_args(argv)
    if not args.offline:
        parser.error("Закройте ARE и F1 25 и явно передайте --offline")
    return args


def main(argv=None):
    args = parse_args(argv)
    store = OfflineProfileRegistry090(args.data_root)
    pilot = store.active()
    if pilot is None:
        raise RuntimeError("В реестре нет выбранного профиля — данные не изменены")
    root = tk.Tk()
    root.title("AI Race Engineer · 0.9.0-dev · ОФЛАЙН REPLAY")
    root.geometry("1400x820")
    root.minsize(940, 640)
    shell = AppShell090(root, version="0.9.0-dev · ОФЛАЙН")
    shell.pack(fill="both", expand=True)
    bridge = OwnedReplayHost090(
        shell, store, is_recording_active=is_safe_completed_recording)
    # This status is a provenance claim, not a live game connection.
    shell.set_source_status("ОФЛАЙН REPLAY · источник: локальная запись")
    shell.select("replay")

    def shutdown():
        bridge.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", shutdown)
    try:
        root.mainloop()
    finally:
        if root.winfo_exists():
            shutdown()


if __name__ == "__main__":
    main()
