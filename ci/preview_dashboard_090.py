"""Opt-in ARE 0.9 Tk dashboard preview, no user's SQLite/profile/PS5 data.

Default: neutral, truthful empty view.
--demo: deterministic in-memory synthetic lap times, explicitly labeled DEMO.
Run from repo root: .\\.venv\\Scripts\\python.exe ci\\preview_dashboard_090.py --demo

This script is NOT packaged with the production application or Launcher.
"""
import argparse
import pathlib
import sys
import tkinter as tk

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from ui.app_shell_090 import AppShell090
from ui.dashboard_090 import RaceDashboard090
from ui.overview_model import build_overview


def synthetic_preview_model():
    """Generate fictional but internally consistent complete lap measurements.

    None of these readings comes from real games or saved recordings. Keep
    these numbers isolated in the preview CLI; NEVER import them into ARE.
    """
    frames = [(0, {"data": {"lap": 1, "lastlap": 0}})]
    for lap in range(1, 57):
        ms = 81000 - round(3350 * (lap / 56)) + (lap * 19) % 310
        frames.append((lap, {"data": {"lap": lap + 1, "lastlap": int(ms)}}))
    return build_overview(frames, selected_laps=(24, 34))


def main(argv=None):
    parser = argparse.ArgumentParser(description="ARE 0.9 safe visual preview")
    parser.add_argument("--demo", action="store_true",
                        help="Show clearly marked synthetic lap times (never real telemetry)")
    args = parser.parse_args(argv)
    root = tk.Tk()
    root.title("AI Race Engineer 0.9.0 · " +
               ("DEMO / synthetic laps" if args.demo else "Visual Preview"))
    width = min(1480, max(940, root.winfo_screenwidth() - 70))
    height = min(860, max(680, root.winfo_screenheight() - 85))
    root.geometry(f"{width}x{height}")
    root.minsize(940, 640)
    shell = AppShell090(root)
    shell.pack(fill="both", expand=True)
    if args.demo:
        # CLI-only injection through the same screen factory contract as
        # future real Replay. It does NOT affect ReplayOverviewController.
        model = synthetic_preview_model()
        shell.register_screen(
            "overview", lambda parent: RaceDashboard090(parent, model, demo=True))
        shell.set_source_status("ДЕМО · синтетические времена кругов")
    root.mainloop()


if __name__ == "__main__":
    main()
