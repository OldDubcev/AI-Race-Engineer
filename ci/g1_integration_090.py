"""Explicit G1 Windows integration sandbox, NEVER an installed ARE release.

Starts the REAL ProfileStore/onboarding/bug-report UI through the 0.9 shell,
but all identities and SQLite files live in a disposable TemporaryDirectory.
No actual user Data/, socket listener, recording or launcher modification.
Invoke only with --sandbox to avoid confusion with production.
"""
import argparse
import os
from pathlib import Path
import sys
import tempfile
import tkinter as tk

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))

# Do NOT import any ARE modules at module import time. Legacy storage.py
# creates Data/recordings immediately on import, even without ProfileStore.
# LOCALAPPDATA must first point at the disposable sandbox.


def sandbox_services(home):
    """Import legacy app only after redirecting eager Data/ and feedback."""
    home=Path(home).resolve()
    if not home.is_dir():
        raise ValueError("Sandbox directory must already exist")
    os.environ["LOCALAPPDATA"]=str(home)
    from profiles import ProfileStore
    from g1_integrated_host_090 import G1IntegratedHost090
    store=ProfileStore(home/"AI Race Engineer"/"Data")
    return store, G1IntegratedHost090


def main(argv=None):
    parser=argparse.ArgumentParser(description="ARE 0.9 G1 OFFLINE INTEGRATION SANDBOX")
    parser.add_argument("--sandbox",action="store_true",
                        help="Explicit consent to use disposable temporary test profiles")
    args=parser.parse_args(argv)
    if not args.sandbox:
        parser.error("G1 only supports --sandbox; production 0.9 is not ready")
    with tempfile.TemporaryDirectory(prefix="ARE-090-G1-SANDBOX-") as home:
        store, G1IntegratedHost090 = sandbox_services(home)
        first=store.create("G1 ТЕСТОВЫЙ ПИЛОТ","G1 Инженер")
        store.create("G1 ВТОРОЙ ПИЛОТ","G1 Второй инженер")
        store.choose(first.profile_id)
        root=tk.Tk()
        root.title("ARE 0.9 · G1 ПЕСОЧНИЦА · НЕ РЕЛИЗ")
        root.geometry("1400x850")
        root.minsize(940,640)
        host=None
        destroyed=False

        def shutdown():
            nonlocal destroyed
            if destroyed:
                return
            destroyed=True
            try:
                if host is not None:
                    host.close()
            finally:
                try:
                    root.destroy()
                except tk.TclError:
                    pass

        try:
            host=G1IntegratedHost090(
                root,store=store,identity=first,
                app_version="v0.9.0-dev G1-SANDBOX")
            root.protocol("WM_DELETE_WINDOW",shutdown)
            root.mainloop()
        finally:
            shutdown()


if __name__=="__main__":
    main()
