"""Standalone G4 QA EXE bootstrap: one click, never installed v0.8.4 Data.

The frozen QA build is NOT a release, installer, updater or signed launcher.
It writes only to an explicitly separate QA root under LOCALAPPDATA.
"""
import argparse
import os
from pathlib import Path
import sys
import tkinter as tk
from tkinter import messagebox


def qa_root(base=None):
    base=Path(base if base is not None else os.environ.get(
        "LOCALAPPDATA",str(Path.home()))).resolve()
    # Keep historical G2 QA root so previous test recordings stay accessible.
    # The visible G4 name does not migrate or delete existing QA profiles.
    return base/"AI Race Engineer G2 QA"/"AI Race Engineer"/"Data"


def parse_args(argv=None):
    p=argparse.ArgumentParser(description="AI Race Engineer G4 QA · unsigned")
    p.add_argument("--healthcheck",action="store_true",
                   help="Verify packaged entrypoint without accessing Data")
    p.add_argument("--loopback",action="store_true",
                   help="QA synthetic UDP on 127.0.0.1 only")
    p.add_argument("--analytics-demo", action="store_true",
                   help="Run the 24-second LIVE ANALYTICS demo on loopback only")
    p.add_argument("--ci-smoke",action="store_true",
                   help="CI only: create a disposable test pilot without dialogs")
    args=p.parse_args(argv)
    if args.ci_smoke and os.environ.get("GITHUB_ACTIONS")!="true":
        p.error("--ci-smoke is available only in GitHub Actions")
    return args


def main(argv=None):
    args=parse_args(argv)
    if args.healthcheck:
        # No tkinter window, registry.sqlite or profile storage is touched.
        print("ARE_G4_QA_HEALTHCHECK_OK")
        return 0
    destination=qa_root()
    if destination.is_symlink() or any(
            x.is_symlink() for x in destination.parents):
        raise RuntimeError("QA Data path uses a symlink")
    destination.mkdir(parents=True,exist_ok=True)
    # Force absolute QA path and bypass all CLI user-provided data override.
    from entrypoint_090 import run
    demo = None
    if args.analytics_demo:
        from analytics_demo import start_demo
        demo = start_demo
        args.loopback = True
    flags=["--g1-acceptance","--data-root",str(destination),
           "--g2-live","--bind",
           "127.0.0.1" if args.loopback else "0.0.0.0",
           "--port","20777"]
    return run(flags,qa_controls=True,qa_auto_profile=args.ci_smoke,
               qa_on_live_ready=demo)


if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        # Frozen windowed exe has no console; make startup failures visible.
        try:
            root=tk.Tk()
            root.withdraw()
            messagebox.showerror("AI Race Engineer · G4 QA",str(exc),parent=root)
            root.destroy()
        except tk.TclError:
            pass
        raise
