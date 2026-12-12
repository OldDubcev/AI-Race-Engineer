"""Manually preview the approved ARE 0.9 dashboard on Windows, without user data.

Run from repository root with:
    .\\.venv\\Scripts\\python.exe ci\\preview_dashboard_090.py

No PS5, network, SQLite, profile registry or updater is accessed here.
Numbers are deliberately unavailable until an owned Replay model is supplied.
"""
import pathlib
import sys
import tkinter as tk

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from ui.app_shell_090 import AppShell090


def main():
    root = tk.Tk()
    root.title("AI Race Engineer 0.9.0 · Visual Preview")
    width = min(1480, max(940, root.winfo_screenwidth() - 70))
    height = min(860, max(680, root.winfo_screenheight() - 85))
    root.geometry(f"{width}x{height}")
    root.minsize(940, 640)
    AppShell090(root).pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    main()
