"""Trust-preserving Launcher v2 adapter over the already-signed manager.

Run manager.py as a *non-main* module to reuse its verified application
operations, without showing its legacy Tk UI or editing signed source files.
"""
from __future__ import annotations
import pathlib
import os
import runpy
import subprocess
import sys

from launcher_binary_update import (
    embedded_trust, fetch_public_release_index, pick_newer_release,
    prepare_user_update, verified_candidate,
)
from launcher_v2_ui import UpdateState


class SignedManagerBridge:
    def __init__(self, host):
        self.host = host
        self.base = host.BASE
        host._installed_modules()
        path = self.base / "manager.py"
        if not path.is_file():
            raise RuntimeError("Отсутствует установленный подписанный менеджер")
        self.api = runpy.run_path(str(path), run_name="are_launcher_v2_signed_backend")
        self._cache_version = None
        self._app_offer = None
        self._launcher_offer = None

    def _fn(self, name):
        value = self.api.get(name)
        if not callable(value):
            raise RuntimeError("Несовместимый менеджер: " + name)
        return value

    def current_launcher_version(self):
        version = self.host._launcher_183_identity()
        if not version:
            raise RuntimeError("Версия установленного Launcher не подтверждена")
        return version

    def _active_key(self):
        key = (self.base / "active-version.txt").read_text(encoding="ascii").strip()
        if len(key) != 20 or any(c not in "0123456789abcdef" for c in key):
            raise RuntimeError("Ключ основной версии ARE неверен")
        return key

    def current_app_version(self):
        key = self._active_key()
        if self._cache_version and self._cache_version[0] == key:
            return self._cache_version[1]
        result = self._fn("verify")(self.api["LIB"] / key)
        version = self._fn("display")(result["version"])
        self._cache_version = (key, version)
        return version

    def check_both(self):
        """Separate faults must not produce a false 'all up to date'."""
        app_ver = self.current_app_version().removeprefix("v")
        try:
            offer = self._fn("find_update")(app_ver, "stable")
            self._app_offer = offer
            app = (UpdateState("current") if offer is None else
                   UpdateState("available", offer["tag"].removeprefix("v")))
        except Exception:
            self._app_offer = None
            app = UpdateState("error")
        try:
            trusted = embedded_trust(self.host.packaged_source("release-public.json"))
            latest = pick_newer_release(self.current_launcher_version(),
                                        fetch_public_release_index())
            if latest is None:
                self._launcher_offer = None
                binary = UpdateState("current")
            else:
                signed, url = verified_candidate(latest, trusted)
                self._launcher_offer = (signed, url)
                binary = UpdateState("available", signed["tag"].removeprefix("launcher-v"))
        except Exception:
            self._launcher_offer = None
            binary = UpdateState("error")
        return app, binary

    def launch_app(self):
        return self._fn("launch")(self._active_key())

    def launch_archived(self, key):
        return self._fn("launch")(key)

    def archive_versions(self):
        active = self._active_key()
        found = []
        for folder in self.api["LIB"].iterdir():
            if not folder.is_dir() or folder.name == active:
                continue
            try:
                data = self._fn("verify")(folder)
                found.append({"key": folder.name,
                              "version": self._fn("display")(data["version"])})
            except (OSError, ValueError, KeyError):
                continue
        return sorted(found, key=lambda row: self._fn("sortkey")(row["version"]),
                      reverse=True)

    def promote(self, key):
        self._fn("activate")(key)
        self._fn("log")("Launcher 2.0: назначена совместимая основная версия")
        self._cache_version = None

    def release_notes(self, key):
        return self._fn("release_notes")(key)

    def current_release_notes(self):
        return self._fn("release_notes")(self._active_key())

    def diagnostics(self):
        return self._fn("health")()

    def operations_log(self):
        path = self.base / "operations.log"
        return path.read_text(encoding="utf-8")[-25000:] if path.exists() else "Журнал пуст"

    def export_diagnostics(self, parent):
        from tkinter import filedialog
        selected = filedialog.asksaveasfilename(
            parent=parent, defaultextension=".txt", initialfile="ARE_diagnostics.txt",
            filetypes=[("Текстовый отчёт", "*.txt")],
        )
        if selected:
            pathlib.Path(selected).write_text(
                self.diagnostics() + "\n\nЖурнал операций:\n" + self.operations_log(),
                encoding="utf-8",
            )

    def restore_shortcut(self):
        return self._fn("shortcut")()

    def import_update(self, path):
        key = self._fn("package")(path)
        self._fn("activate")(key)
        self._fn("log")("Launcher 2.0: импорт обновления")
        self._cache_version = None

    def install_app(self):
        if self._app_offer is None:
            raise RuntimeError("Нет проверенной версии приложения")
        tag = self._app_offer["tag"]
        package, manifest = self._fn("stage_download")(tag, self.base)
        return package, manifest, tag

    def install_launcher(self):
        # Approve only the exact signed version presented before the click.
        if self._launcher_offer is None:
            raise RuntimeError("Нет проверенного выпуска Launcher")
        approved = self._launcher_offer[0]["tag"].removeprefix("launcher-v")
        return prepare_user_update(
            self.current_launcher_version(),
            self.host.packaged_source("release-public.json"),
            self.base / "launcher-runtimes",
            confirm=lambda version, notes: version == approved,
        )

    def activate_app_update(self, package, manifest, tag):
        return subprocess.Popen(
            [sys.executable, "--update-worker", "--apply",
             str(self.base), str(package), str(manifest), tag],
            cwd=self.base, close_fds=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
        )

    def rollback_app(self):
        return subprocess.Popen(
            [sys.executable, "--update-worker", "--rollback", str(self.base)],
            cwd=self.base, close_fds=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
        )
