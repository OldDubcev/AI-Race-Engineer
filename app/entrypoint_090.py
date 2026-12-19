"""ARE v0.9 production entrypoint foundation — G1 offline acceptance.

This is the future single top-level app entrypoint, NOT the published 0.9
release. G1-only invocation explicitly requires a disposable --data-root;
it does not import storage or create any user files before validation.
LIVE+recording, full Replay and signed distribution are later G2–G5 gates.
Never use the independent UDP Preview as the production entrypoint.
"""
import argparse
import os
from pathlib import Path
import sys
import tkinter as tk
from tkinter import messagebox


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="ARE 0.9 G1 production-host acceptance")
    parser.add_argument("--g1-acceptance", action="store_true",
                        help="Explicit G1 offline acceptance mode, NOT a release")
    parser.add_argument("--data-root", type=Path,
                        help="Explicit existing QA directory, never default user Data")
    parser.add_argument("--g2-live", action="store_true",
                        help="Explicit G2 QA UDP + actual original recording")
    parser.add_argument("--bind", default="127.0.0.1",
                        choices=("127.0.0.1", "0.0.0.0"),
                        help="Loopback QA by default; 0.0.0.0 enables PS5 LAN")
    parser.add_argument("--port", type=int, default=20777,
                        help="UDP port for isolated QA, default F1 25 20777")
    args = parser.parse_args(argv)
    if not args.g1_acceptance or args.data_root is None:
        parser.error("G1 requires --g1-acceptance and --data-root")
    if not 1 <= args.port <= 65535:
        parser.error("UDP port must be 1..65535")
    if args.bind != "127.0.0.1" and not args.g2_live:
        parser.error("--bind 0.0.0.0 requires --g2-live")
    if not args.data_root.is_dir() or args.data_root.is_symlink():
        parser.error("--data-root must be an existing safe QA directory")
    folder = args.data_root.resolve(strict=True)
    # Deliberately disallow the live installed user directory. The dedicated
    # QA CLI must not be used to mutate production ProfileStore.
    installed = Path(
        os.environ.get("LOCALAPPDATA", str(Path.home()))
    ).resolve() / "AI Race Engineer" / "Data"
    if folder == installed or folder == installed.parent:
        parser.error("G1 acceptance cannot open installed user Data")
    if folder.name != "Data" or folder.parent.name != "AI Race Engineer":
        parser.error("--data-root must end in 'AI Race Engineer/Data'")
    # Avoid installed user path even when user supplies a symlink ancestor.
    if any(part.is_symlink() for part in args.data_root.absolute().parents):
        parser.error("G1 acceptance refuses symlinked parent directories")
    args.data_root = folder
    return args


def run(argv=None, *, root_factory=tk.Tk, qa_controls=False, qa_auto_profile=False,
        qa_on_live_ready=None):
    """One Tk owner, one ProfileStore, one host; no UDP listener in G1."""
    args = parse_args(argv)
    # Legacy storage.py eagerly creates ROOT/recordings on import. Route ALL
    # legacy service paths (including original bug-report outbox) to the
    # explicit QA data tree BEFORE importing any application module.
    os.environ["LOCALAPPDATA"] = str(args.data_root.parent.parent)
    from profiles import ProfileStore, ProfileError
    # G4 QA creates pilots using the 0.9.1 blank-name policy.
    if qa_controls:
        from ui.onboarding_091 import choose_profile
    else:
        from ui.onboarding import choose_profile
    from g1_integrated_host_090 import G1IntegratedHost090

    root = root_factory()
    # Legacy onboarding relies on pre-configured ttk Primary/Ghost buttons;
    # G2 entrypoint formerly missed this, causing native white Win7 buttons.
    from ui.qa_theme_090 import configure_qa_theme
    configure_qa_theme(root)
    root.withdraw()
    root.title("ARE v0.9.0-dev · G1 ACCEPTANCE · NO LIVE")
    root.geometry("1400x850")
    host = None
    terminated = False

    def stop():
        nonlocal terminated
        if terminated:
            return
        # A failed worker join MUST NOT destroy Tk and orphan the
        # active SQLite writer. Keep the window alive to retry closing.
        if host is not None:
            host.close()
        terminated = True
        try:
            root.destroy()
        except tk.TclError:
            pass

    try:
        try:
            store = ProfileStore(args.data_root)
            if qa_auto_profile:
                # Only the CI smoke wrapper requests this: no unattended
                # creation of user-visible profiles in normal QA launches.
                identities = store.list_profiles()
                identity = store.choose(identities[0].profile_id) if identities else (
                    store.create("G2 CI QA PILOT", "G2 CI QA ENGINEER"))
            else:
                identity = choose_profile(root, store, initial=True)
        except (ProfileError, OSError) as exc:
            messagebox.showerror("Профили", "Открыть профиль нельзя.\n" + str(exc))
            return 1
        if identity is None:
            return 0
        host = G1IntegratedHost090(
            root, store=store, identity=identity,
            shell_label="G4 QA · НЕ РЕЛИЗ" if qa_controls
                        else "G1 ИНТЕГРАЦИЯ")
        root.protocol("WM_DELETE_WINDOW", stop)
        if qa_controls:
            import tkinter.ttk as ttk
            toolbar = tk.Frame(host.shell.topbar, bg="#17243a")
            toolbar.pack(side="right", padx=(6, 14))
            def reveal():
                active = store.active()
                if active is None:
                    messagebox.showerror("QA-записи", "Активный пилот не выбран", parent=root)
                    return
                folder = store.recording_dir(active.profile_id, create=True)
                if sys.platform == "win32":
                    os.startfile(str(folder))
                else:
                    messagebox.showinfo("QA-записи", str(folder), parent=root)
            # Recording is AUTOMATIC: no start/stop controls. This
            # toolbar only exposes the separately owned QA archive.
            ttk.Button(toolbar, text="Папка QA-записей",
                       style="Ghost.TButton",command=reveal).pack(
                side="left", padx=6)
            tk.Label(toolbar, text="G4 QA · АВТОЗАПИСЬ",
                     fg="#f0c77a", bg="#17243a").pack(side="left", padx=6)
        if args.g2_live:
            # One receiver/Archive writer under the same authoritative G1
            # context. Explicit opt-in; G1 starts offline by default.
            host.start_live(host=args.bind, port=args.port,
                            completed_only=qa_controls)
            root.title("ARE v0.9.0-dev · G4 QA · LIVE/REPLAY · НЕ РЕЛИЗ")
            if qa_controls and args.bind == "127.0.0.1" and qa_on_live_ready:
                qa_on_live_ready(host)
        root.deiconify()
        root.mainloop()
        return 0
    finally:
        stop()


if __name__ == "__main__":
    sys.exit(run())
