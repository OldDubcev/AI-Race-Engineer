"""Explicit, read-only ARE 0.9 LIVE hardware preview.

The installed v0.8.4 / Launcher and their signed files are untouched.
No ProfileStore, SQLite, Archive or recorder is imported here. Running
the preview must never register a new session or create user folders.
Close the installed ARE first so UDP 20777 has one consumer.
"""
import argparse
from pathlib import Path
import sys
import tkinter as tk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from live_service_090 import LiveTelemetryService090
from ui.app_shell_090 import AppShell090
from ui.live_screens_090 import LiveScreens090


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="ARE 0.9 read-only LIVE preview")
    parser.add_argument("--listen", action="store_true",
                        help="Enable UDP 20777 after stopping ARE 0.8.4")
    parser.add_argument("--bind", default="0.0.0.0",
                        choices=("0.0.0.0", "127.0.0.1"),
                        help="0.0.0.0 for PS5 LAN, 127.0.0.1 for loopback")
    parser.add_argument("--simulation", action="store_true",
                        help="ONLY receive synthetic packets on loopback; UI shows SIMULATION")
    args = parser.parse_args(argv)
    if args.simulation and args.bind != "127.0.0.1":
        parser.error("--simulation requires --bind 127.0.0.1 (loopback only)")
    if args.simulation and not args.listen:
        parser.error("--simulation requires explicit --listen")
    return args


class LivePreviewHost090:
    """One host controls the source, Tk refresh, stop and status lifecycle."""

    def __init__(self, root, *, service=None, shell=None,
                 screens=None, simulation=False):
        self.root = root
        self.simulation = bool(simulation)
        self.service = service or LiveTelemetryService090()
        self.shell = shell or AppShell090(
            root, version=("0.9.0-dev · СИМУЛЯЦИЯ"
                           if self.simulation else "0.9.0-dev · LIVE ПРОВЕРКА"))
        if shell is None:
            self.shell.pack(fill="both", expand=True)
        self.screens = screens or LiveScreens090(
            self.shell, self.service, simulation=self.simulation)
        self._closed = False
        self._started = False
        self._listening = False
        self._status_after = None
        self.shell.set_source_status(
            "СИМУЛЯЦИЯ · ожидание тестового UDP"
            if self.simulation else "LIVE · ожидаем подключение UDP")
        self.shell.select("race_control")

    def start(self, *, listen=True):
        if self._closed or self._started:
            raise RuntimeError("LIVE preview already started/closed")
        # Double-click starts a read-only dashboard. Binding UDP is ONLY
        # permitted after the user explicitly passes --listen.
        if listen:
            self.service.start()
        self._listening = bool(listen)
        self._started = True
        self.screens.start()
        self._update_status()

    def _update_status(self):
        self._status_after = None
        if self._closed:
            return
        try:
            if not self._listening:
                self.shell.set_source_status("ПРОСМОТР · UDP отключён · используйте --listen для подключения")
                return
            if self.service.error:
                label = "LIVE · ошибка UDP-приёмника"
            else:
                snap = self.service.latest()
                if snap.status == "LIVE":
                    label = f"LIVE · F1 25 · UDP 20777 · {snap.packet_rate:.0f} пак/с"
                elif snap.status == "СИГНАЛ ПОТЕРЯН":
                    label = "LIVE · сигнал потерян"
                else:
                    label = "LIVE · ожидание UDP 20777"
            if self.simulation:
                label = "СИМУЛЯЦИЯ · " + label.replace("LIVE · ", "", 1)
            self.shell.set_source_status(label)
        except (RuntimeError, ValueError, tk.TclError):
            self.shell.set_source_status(
                "СИМУЛЯЦИЯ · источник недоступен"
                if self.simulation else "LIVE · источник недоступен")
        if not self._closed:
            self._status_after = self.root.after(500, self._update_status)

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._status_after is not None:
            self.root.after_cancel(self._status_after)
            self._status_after = None
        self.screens.close()
        self.service.close()


def main(argv=None):
    args = parse_args(argv)
    root = tk.Tk()
    root.title("AI Race Engineer · 0.9.0-dev · " +
               ("СИМУЛЯЦИЯ UDP" if args.simulation else
                "LIVE ПРОВЕРКА" if args.listen else "ПРОСМОТР"))
    root.geometry("1400x850")
    root.minsize(940, 640)
    service = LiveTelemetryService090(host=args.bind, port=20777)
    host = LivePreviewHost090(root, service=service,
                              simulation=args.simulation)
    window_closed = False

    def shutdown():
        # WM_DELETE_WINDOW destroys Tk commands. Calling winfo_exists()
        # afterwards raises TclError ("application has been destroyed").
        # One idempotent shutdown path handles both WM close and finally.
        nonlocal window_closed
        if window_closed:
            return
        window_closed = True
        try:
            host.close()
        finally:
            try:
                root.destroy()
            except tk.TclError:
                # The native window may already have been destroyed by Tk
                # (for example during an external shutdown).
                pass

    root.protocol("WM_DELETE_WINDOW", shutdown)
    try:
        try:
            host.start(listen=args.listen)
        except OSError as exc:
            raise RuntimeError(
                "Нельзя открыть UDP 20777. Закройте ARE 0.8.4, "
                "другие приёмники телеметрии и проверьте брандмауэр."
            ) from exc
        root.mainloop()
    finally:
        shutdown()


if __name__ == "__main__":
    main()
