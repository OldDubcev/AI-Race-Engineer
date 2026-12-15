"""ARE 0.9 integrated application bootstrap, separate from the G3 QA runner.

This is an *unreleased* candidate entrypoint. It deliberately refuses to start
while the repository still carries v0.8.x metadata. Production packaging and
Launcher integration require separate acceptance; this module is not a release.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys


def validate_version(root):
    """Reject old signed-version metadata before touching profiles or Tk."""
    metadata = json.loads((Path(root) / "version.json").read_text("utf-8"))
    version = metadata.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"0\.9\.\d+", version):
        raise RuntimeError("ARE 0.9 production bootstrap requires 0.9.x metadata")
    if metadata.get("product") != "AI Race Engineer":
        raise RuntimeError("Unexpected application product")
    return version


def data_directory(localappdata):
    """Isolate pre-release 0.9 data from the installed 0.8.4 Data directory."""
    return Path(localappdata) / "AI Race Engineer 0.9" / "AI Race Engineer" / "Data"


def main(argv=None):
    parser = argparse.ArgumentParser(description="ARE 0.9 integrated candidate")
    parser.add_argument("--probe-host", action="store_true",
                        help="Mount real host with isolated test profile and no UDP")
    parser.add_argument("--probe-startup-imports", action="store_true",
                        help="Import real production host and onboarding without UI or UDP")
    parser.add_argument("--probe-profiles", action="store_true",
                        help="Verify isolated ProfileStore startup without opening UI or UDP")
    parser.add_argument("--probe-ui", action="store_true",
                        help="Mount and destroy LIVE/Overview shell without profiles or UDP")
    parser.add_argument("--probe-imports", action="store_true",
                        help="Verify frozen runtime imports without opening UI or Data")
    parser.add_argument("--healthcheck", action="store_true",
                        help="Validate production version without creating data")
    parser.add_argument("--port", type=int, default=20777)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("port must be 1..65535")

    # Frozen onedir data files live in PyInstaller _MEIPASS, not beside the EXE.
    # A frozen standalone candidate stores version.json in _MEIPASS, but a
    # signed source update executed by the frozen Launcher lives under
    # versions/<key>. The Launcher's _MEIPASS is NOT the app version root.
    source_root = Path(__file__).resolve().parent
    if source_root.parent.name == "versions" and (source_root / "manifest.json").is_file():
        app_root = source_root
    else:
        app_root = Path(getattr(sys, "_MEIPASS", source_root))
    version = validate_version(app_root)
    if args.healthcheck:
        # The published Launcher 1.8.1 does not bundle every Python stdlib
        # package. An inexpensive version-only check previously passed even
        # though the real Replay host failed immediately on import.
        # Probe the COMPLETE production startup import graph without opening
        # Tk, binding UDP, or creating/modifying user Data.
        # Legacy storage.py creates a recordings directory at module import.
        # Isolate all import-time effects in an ephemeral directory so a
        # --healthcheck can never create/modify real LOCALAPPDATA user Data.
        from tempfile import TemporaryDirectory
        original_local = os.environ.get("LOCALAPPDATA")
        try:
            with TemporaryDirectory(prefix="ARE-090-startup-imports-") as tmp:
                os.environ["LOCALAPPDATA"] = tmp
                from profiles import ProfileStore
                from ui.onboarding import choose_profile
                from ui.qa_theme_090 import configure_qa_theme
                from g1_integrated_host_090 import G1IntegratedHost090
                if not all((ProfileStore, choose_profile,
                            configure_qa_theme, G1IntegratedHost090)):
                    raise RuntimeError("Production startup imports incomplete")
        finally:
            if original_local is None:
                os.environ.pop("LOCALAPPDATA", None)
            else:
                os.environ["LOCALAPPDATA"] = original_local
        print("ARE_090_PRODUCTION_BOOTSTRAP_OK", version)
        return 0
    if args.probe_ui:
        import tkinter as tk
        from ui.app_shell_090 import AppShell090
        root = tk.Tk()
        root.withdraw()
        try:
            shell = AppShell090(root, version="v" + version + " · UI smoke")
            shell.pack(fill="both", expand=True)
            root.update_idletasks()
            keys = tuple(key for key, _ in shell.sections)
            if not keys or keys[0] != "live_race" or "overview" not in keys:
                raise RuntimeError("LIVE RACE and Overview navigation missing")
            for section in ("live_race", "overview", "live_race"):
                shell.select(section)
                root.update_idletasks()
                if shell.current_section != section or not shell.content.winfo_children():
                    raise RuntimeError("Navigation failed to render: " + section)
            print("ARE_090_FROZEN_UI_OK", version)
            return 0
        finally:
            root.destroy()
    if args.probe_imports:
        # Exercise frozen dependency collection without creating a Tk root,
        # importing storage (which writes Data), or binding a UDP socket.
        import tkinter
        import PIL
        import live_protocol_090
        import recording_sink_090
        print("ARE_090_FROZEN_IMPORTS_OK", version)
        return 0

    # No QA command-line data override, CI auto-profile or QA toolbar.
    # Preserve original LOCALAPPDATA so feedback, screenshots and profile
    # storage resolve consistently. A migration into this directory must be
    # separately approved and implemented, never performed on first launch.
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        raise RuntimeError("LOCALAPPDATA is required for the Windows application")
    destination = data_directory(base)
    if destination.is_symlink() or any(p.is_symlink() for p in destination.parents):
        raise RuntimeError("Unsafe profile data directory")

    # Existing signed 0.8.4 modules derive their paths from LOCALAPPDATA.
    # Scope the override to this unreleased candidate process only; do not
    # change their bytes or 0.8.4 version.json hashes. This is a temporary
    # bootstrap contract, not a migration of installed data.
    os.environ["LOCALAPPDATA"] = str(destination.parent.parent)

    if args.probe_host:
        import tkinter as tk
        from profiles import ProfileStore
        from g1_integrated_host_090 import G1IntegratedHost090
        store = ProfileStore(destination)
        identity = store.create("Smoke Pilot", "Smoke Engineer", profile_title="Candidate Smoke")
        identity = store.choose(identity.profile_id)
        root = tk.Tk()
        root.withdraw()
        host = None
        try:
            host = G1IntegratedHost090(root, store=store, identity=identity,
                                       app_version="v" + version, shell_label="HOST smoke")
            root.update_idletasks()
            if host.shell.current_section != "live_race" or host.live is not None:
                raise RuntimeError("Candidate host failed to mount offline LIVE RACE")
            print("ARE_090_FROZEN_HOST_OK", version)
            return 0
        finally:
            try:
                if host is not None:
                    host.close()
            finally:
                root.destroy()

    if args.probe_startup_imports:
        from profiles import ProfileStore
        from ui.onboarding import choose_profile
        from ui.qa_theme_090 import configure_qa_theme
        from g1_integrated_host_090 import G1IntegratedHost090
        if not all((ProfileStore, choose_profile, configure_qa_theme, G1IntegratedHost090)):
            raise RuntimeError("Candidate startup dependencies missing")
        print("ARE_090_FROZEN_STARTUP_IMPORTS_OK", version)
        return 0

    if args.probe_profiles:
        from profiles import ProfileStore
        store = ProfileStore(destination)
        if store.data_root != destination or not store.db_path.is_file():
            raise RuntimeError("Candidate profile registry not initialized in isolated Data")
        if store.list_profiles() is None:
            raise RuntimeError("Candidate profile registry cannot be read")
        print("ARE_090_FROZEN_PROFILES_OK", version)
        return 0

    import tkinter as tk
    from tkinter import messagebox
    from profiles import ProfileError, ProfileStore
    from ui.onboarding import choose_profile
    from ui.qa_theme_090 import configure_qa_theme
    from g1_integrated_host_090 import G1IntegratedHost090

    root = tk.Tk()
    host = None
    terminated = False

    def close():
        nonlocal terminated
        if terminated:
            return
        if host is not None:
            host.close()  # fail closed: do not destroy Tk if writer join fails
        terminated = True
        root.destroy()

    try:
        configure_qa_theme(root)  # shared style adapter; not QA controls
        root.withdraw()
        root.geometry("1400x850")
        try:
            store = ProfileStore(destination)
            identity = choose_profile(root, store, initial=True)
        except (ProfileError, OSError) as exc:
            messagebox.showerror("Профили", str(exc), parent=root)
            return 1
        if identity is None:
            return 0
        host = G1IntegratedHost090(
            root, store=store, identity=identity,
            app_version="v" + version, shell_label="LIVE RACE")
        root.protocol("WM_DELETE_WINDOW", close)
        host.start_live(host="0.0.0.0", port=args.port, completed_only=True)
        root.title("AI Race Engineer " + version)
        root.deiconify()
        root.mainloop()
        return 0
    finally:
        close()


if __name__ == "__main__":
    raise SystemExit(main())
