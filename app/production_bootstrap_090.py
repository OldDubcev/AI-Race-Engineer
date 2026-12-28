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


def _validated_metadata(root):
    metadata = json.loads((Path(root) / "version.json").read_text("utf-8"))
    version = metadata.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"0\.9\.\d+", version):
        raise RuntimeError("ARE 0.9 production bootstrap requires 0.9.x metadata")
    if metadata.get("product") != "AI Race Engineer":
        raise RuntimeError("Unexpected application product")
    return metadata


def validate_version(root):
    """Reject old signed-version metadata before touching profiles or Tk."""
    return _validated_metadata(root)["version"]


def data_directory(localappdata):
    """One canonical Data directory shared with the verified Launcher root."""
    return Path(localappdata) / "AI Race Engineer" / "Data"


def legacy_data_directory(localappdata):
    """Location used by the already released 0.9.0 bootstrap."""
    return Path(localappdata) / "AI Race Engineer 0.9" / "AI Race Engineer" / "Data"


def select_data_directory(localappdata):
    """Keep 0.9.0 user recordings in place; use one root on fresh installs.

    Never silently merge or migrate two possibly different profile registries.
    Legacy wins when it contains *anything*: a registry, recording or recovery
    artifact. Empty legacy scaffolding does not redirect a fresh 0.9.1 install.
    """
    legacy = legacy_data_directory(localappdata)
    if legacy.is_symlink() or any(parent.is_symlink() for parent in legacy.parents):
        raise RuntimeError("Unsafe legacy profile data directory")
    if legacy.exists():
        if not legacy.is_dir():
            raise RuntimeError("Legacy profile storage is not a directory")
        if any(legacy.iterdir()):
            return legacy
    return data_directory(localappdata)


def _probe_voice_component(*,practice=False):
    from engineer_voice import PiperClient, PRACTICE_SYNTH_TIMEOUT
    from voice_component import provision
    command = provision(None, lambda *_: None, offline=True)
    client = PiperClient(command)
    try:
        client.start()
        reply = client.request("synth", text="Инженер на связи. Работаем.", timeout=15)
        if not 0.1 <= reply["duration_s"] <= 20:
            raise RuntimeError("Ruslan component synthesis failed")
        client.request("discard")
        if practice:
            # Test the representative numerical analytical call, not just
            # the short greeting; real pinned Piper IPC, no speaker access.
            reply=client.request("synth",text="Лучший из последних замеренных кругов — 1 мин. 24.10 сек. Разброс времени — 1.35 сек. Повтори точки торможения.",
                                 timeout=PRACTICE_SYNTH_TIMEOUT)
            if not .1<=reply["duration_s"]<=20 or not 0<reply["synthesis_s"]<=PRACTICE_SYNTH_TIMEOUT:
                raise RuntimeError("Ruslan practice-report synthesis failed")
            client.request("discard")
            print("ARE_095_PRACTICE_VOICE_SYNTH_PASS")
    finally:
        client.stop()
    print("ARE_093_INSTALLED_VOICE_COMPONENT_PASS")


def main(argv=None):
    parser = argparse.ArgumentParser(description="ARE 0.9 integrated candidate")
    parser.add_argument("--probe-voice-component", action="store_true",
                        help="Verify and synthesize with the installed voice, without downloading or playing audio")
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
    metadata = _validated_metadata(app_root)
    version = metadata["version"]
    if args.probe_voice_component:
        _probe_voice_component(practice=version=="0.9.5")
        return 0
    if args.healthcheck:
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

    # The published 0.9.0 used an isolated prerelease Data directory.
    # Fresh 0.9.1 installs share the existing verified Launcher root; a
    # populated old 0.9.0 Data stays exactly where it is until a separately
    # authorized migration. Never create or overwrite either registry here.
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        raise RuntimeError("LOCALAPPDATA is required for the Windows application")
    if version in ("0.9.1", "0.9.4", "0.9.5") and metadata.get("candidate_only") is True:
        base = str(Path(base) / ("AI Race Engineer " + version + " QA"))
        # Scope legacy modules before they resolve paths at import time.
        os.environ["LOCALAPPDATA"] = base
    destination = select_data_directory(base)
    if destination.is_symlink() or any(p.is_symlink() for p in destination.parents):
        raise RuntimeError("Unsafe profile data directory")

    # Signed legacy modules derive storage paths from LOCALAPPDATA at import
    # time. Only an EXISTING legacy-0.9.0 data owner needs the old scoped
    # override. Fresh installs use the real LOCALAPPDATA and one common root.
    if destination == legacy_data_directory(base):
        os.environ["LOCALAPPDATA"] = str(destination.parent.parent)

    if args.probe_host:
        # Published Launcher 2.0.1 allows --probe-host, not new CLI flags.
        # Only isolated CI can opt into this offline additional probe.
        if os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("ARE_PROBE_VOICE_COMPONENT") == "1":
            _probe_voice_component()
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
            if version in ("0.9.4","0.9.5"):
                host.shell.select("setup_lab")
                panel=host.setup_lab.panel
                for tab in ("history","weekend","current"):
                    panel.show(tab)
                    root.update_idletasks()
                    if version=="0.9.5" and tab=="weekend":
                        panel._generate_briefing()
                        if "подтверждённом LIVE" not in panel.briefing_text.cget("text"):
                            raise RuntimeError("SETUP LAB offline briefing guard failed")
                if len(panel.values)!=20:
                    raise RuntimeError("SETUP LAB frozen view incomplete")
                print("ARE_094_FROZEN_SETUP_LAB_OK")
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
        from ui.onboarding_091 import choose_profile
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
    from ui.onboarding_091 import choose_profile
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
        # Only real application startup provisions the voice package. CI probes
        # and previews must not initiate network traffic.
        from voice_component import enable_runtime
        from ai_component import enable_runtime as enable_ai_runtime
        enable_runtime(base)
        enable_ai_runtime(base)
        host = G1IntegratedHost090(
            root, store=store, identity=identity,
            app_version="v" + version, shell_label="LIVE RACE")
        root.protocol("WM_DELETE_WINDOW", close)
        host.start_live(host="0.0.0.0", port=args.port, completed_only=True)
        root.title("AI Race Engineer " + version + (" Candidate" if metadata.get("candidate_only") else ""))
        root.deiconify()
        root.mainloop()
        return 0
    finally:
        close()


if __name__ == "__main__":
    raise SystemExit(main())

