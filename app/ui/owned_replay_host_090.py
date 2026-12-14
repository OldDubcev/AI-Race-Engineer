"""Opt-in ARE 0.9 owned Replay browser -> async controller bridge.

The actual ProfileStore is authoritative. Only session ledger rows for the
currently active pilot are offered, and the worker independently checks them.
No SQLite reading, hashing, profile mutation, telemetry work, or threads on
Tk callbacks. The host MUST supply a real active-writer predicate and call
before_profile_change() synchronously before switching the selected pilot.

Legacy archives intentionally remain outside this first browser stage;
they require separate explicitly-owned, bounded async enumeration.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk, filedialog

from ui.replay_import_090 import register_existing_qa_recording_090

from ui.design_system import PALETTE
from ui.replay_access_guard_090 import ReplayAccessGuard
from ui.replay_overview_controller import ReplayOverviewController
from ui.replay_player_090 import ReplayPlayerPanel090
from ui.replay_session_090 import ReplaySession090


class OwnedReplayHost090:
    """Bind the existing shell's screen registry to an authorized Replay worker."""

    def __init__(self, shell, store, *, is_recording_active, controller=None):
        if not callable(is_recording_active):
            raise TypeError("Требуется проверка незавершённой записи Replay")
        for method in ("register_screen", "unregister_screen", "set_source_status", "select"):
            if not callable(getattr(shell, method, None)):
                raise TypeError("Требуется совместимый AppShell090")
        if not callable(getattr(store, "active", None)) or not callable(
                getattr(store, "sessions", None)):
            raise TypeError("Требуется ProfileStore с реестром сессий")
        self.shell = shell
        self.store = store
        self._closed = False
        self._is_recording_active = is_recording_active
        self._paths = ()
        self._player_choice = None
        self._session = None  # G3.2 host-owned; never owned by a Tk screen
        self._import_executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="ARE-G3-import")
        self._import_future = None
        self._import_epoch = 0
        self.guard = ReplayAccessGuard(
            store, is_recording_active=is_recording_active)
        self.controller = controller or ReplayOverviewController(shell, self.guard)
        self.shell.register_screen("replay", self._build_browser)

    def sources(self):
        """Return bounded active pilot session labels; no unowned file scanning.

        This runs only when opening the browser (small ledger query); actual
        reading and access checking happen in ReplayOverviewWorker.
        """
        if self._closed:
            raise RuntimeError("Replay host закрыт")
        try:
            active = self.store.active()
            if active is None:
                return ()
            root = Path(self.store.data_root)
            home = Path(self.store.recording_dir(active.profile_id, create=False))
            if root.is_symlink() or home.is_symlink():
                return ()
            records = self.store.sessions(active.profile_id)
            if len(records) > 500:
                # Not silently truncating active profile data (security/UX):
                # fail closed until the library supports pagination.
                return ()
            result = []
            for (relative,) in records:
                if not isinstance(relative, str):
                    continue
                path = root / relative
                if (path.suffix.lower() == ".sqlite" and not path.is_symlink()
                        and path.is_file() and path.parent.resolve() == home.resolve()
                        and not any(p.is_symlink() for p in path.parents)
                        and self._is_recording_active(path.resolve()) is False):
                    result.append((path.name, path))
            return tuple(result)
        except (OSError, RuntimeError, TypeError, ValueError):
            return ()

    def _build_browser(self, parent):
        if self._player_choice is not None and self._session is not None:
            if not self._session.closed:
                profile_id, path, clean = self._player_choice
                return ReplayPlayerPanel090(
                    parent, path=path, profile_id=profile_id,
                    authorize=self.guard, on_back=self._back_to_browser,
                    clean=clean, session=self._session)
            # A revoked session may never be resurrected on tab return.
            self._release_session()
            self._player_choice = None
        frame = tk.Frame(parent, bg=PALETTE["canvas"])
        tk.Label(frame, text="Мои записи Replay",
                 bg=PALETTE["canvas"], fg=PALETTE["text"],
                 font=("Segoe UI", 18, "bold"), anchor="w").pack(
                     fill="x", pady=(8, 8))
        tk.Label(frame,
                 text="Только завершённые записи текущего профиля. "
                      "Legacy-архив подключается отдельно.",
                 bg=PALETTE["canvas"], fg=PALETTE["muted"],
                 font=("Segoe UI", 10), anchor="w").pack(
                     fill="x", pady=(0, 16))
        sources = self.sources()
        self._paths = tuple(path for _, path in sources)
        choices = [f"{i + 1:02d} / {title}" for i, (title, _) in enumerate(sources)]
        # Keep selection owned by the Combobox itself. An unreferenced
        # temporary StringVar would be garbage-collected when this factory
        # returns, unset its Tcl variable and silently reset current() to -1
        # (observed on real Windows Tk); the Open button would do nothing.
        dropdown = ttk.Combobox(frame, values=choices,
                                state="readonly", width=64)
        dropdown.pack(fill="x", pady=(0, 12))
        if choices:
            dropdown.current(0)
        else:
            tk.Label(frame, text="Доступных завершённых записей нет.",
                     bg=PALETTE["canvas"], fg=PALETTE["muted"],
                     anchor="w").pack(fill="x", pady=(0, 12))

        def open_selected():
            index = dropdown.current()
            if self._closed or index < 0 or index >= len(self._paths):
                return
            try:
                active = self.store.active()
                if active is None:
                    return
                # A profile change after the list was drawn is rejected by
                # worker guard, not inherited from the earlier combobox.
                self.controller.open(active.profile_id, self._paths[index])
            except (OSError, RuntimeError, TypeError, ValueError):
                self.shell.set_source_status("REPLAY · не удалось открыть запись")
                return
            self.shell.select("overview")

        button = ttk.Button(frame, text="Открыть Replay", command=open_selected,
                            state="normal" if choices else "disabled")
        button.pack(anchor="w")

        def play_selected(clean=False):
            index = dropdown.current()
            if self._closed or index < 0 or index >= len(self._paths):
                return
            active = self.store.active()
            if active is None:
                return
            # Actual writer/identity verification is performed by the worker;
            # never open SQLite or decode RAW on this Tk callback.
            self.controller.invalidate()
            self._release_session()
            self._session = ReplaySession090(
                self._paths[index], profile_id=active.profile_id,
                authorize=self.guard, clean=clean)
            self._player_choice = (active.profile_id, self._paths[index], clean)
            self.shell.select("replay")

        ttk.Button(frame, text="▶ Проиграть RAW (G3 QA)",
                   command=lambda: play_selected(False),
                   state="normal" if choices else "disabled").pack(
                       anchor="w", pady=(8, 0))
        ttk.Button(frame, text="▶ Очищенный Replay (G3 QA)",
                   command=lambda: play_selected(True),
                   state="normal" if choices else "disabled").pack(
                       anchor="w", pady=(8, 0))
        status = tk.Label(
            frame, text="",
            bg=PALETTE["canvas"], fg=PALETTE["muted"],
            anchor="w", justify="left")
        status.pack(fill="x", pady=(12, 4))
        import_button = ttk.Button(
            frame, text="Подключить существующий SQLite (G3 QA)")
        import_button.pack(anchor="w", pady=(4, 0))

        def poll_import(epoch, future):
            if self._closed or epoch != self._import_epoch:
                return
            if not frame.winfo_exists():
                return
            if not future.done():
                frame.after(150, lambda: poll_import(epoch, future))
                return
            import_button.configure(state="normal")
            try:
                future.result()
            except Exception as exc:
                status.configure(text=str(exc), fg=PALETTE["error"])
                return
            status.configure(text="Запись подключена к текущему QA-профилю",
                             fg=PALETTE["success"])
            self._player_choice = None
            self.shell.select("replay")

        def choose_existing():
            if self._closed or (self._import_future is not None
                                    and not self._import_future.done()):
                return
            active = self.store.active()
            if active is None:
                status.configure(text="Сначала выберите профиль")
                return
            directory = self.store.recording_dir(active.profile_id, create=False)
            selected = filedialog.askopenfilename(
                parent=frame.winfo_toplevel(), initialdir=str(directory),
                title="Выберите SQLite в recordings этого QA-профиля",
                filetypes=(("AI Race Engineer SQLite", "*.sqlite"),))
            if not selected:
                return
            status.configure(text="Проверяю SQLite в фоне…",
                             fg=PALETTE["muted"])
            import_button.configure(state="disabled")
            self._import_epoch += 1
            epoch = self._import_epoch
            self._import_future = self._import_executor.submit(
                register_existing_qa_recording_090, self.store,
                active.profile_id, Path(selected),
                is_recording_active=self._is_recording_active)
            frame.after(150, lambda: poll_import(epoch, self._import_future))

        import_button.configure(command=choose_existing)
        return frame

    def _release_session(self):
        session, self._session = self._session, None
        if session is not None:
            session.close()

    def _back_to_browser(self):
        self._release_session()
        self._player_choice = None
        if not self._closed:
            self.shell.select("replay")

    def before_profile_change(self):
        """MUST run before the host calls ProfileStore.choose()/deletes a profile."""
        if self._closed:
            return
        self._import_epoch += 1
        self.controller.invalidate()
        self._release_session()
        self._paths = ()
        self._player_choice = None
        # The old panel may still contain previous-pilot measurements: remove
        # them immediately, before the profile dialog changes store ownership.
        if getattr(self.shell, "current_section", None) == "replay":
            # Never reconstruct the previous pilot's library while a nested
            # profile modal is being opened.
            self.shell.select("live_race")

    def close(self):
        if self._closed:
            return
        self._closed = True
        self._import_epoch += 1
        self._paths = ()
        self._player_choice = None
        self._release_session()
        self._import_executor.shutdown(wait=False, cancel_futures=True)
        self.controller.close()
        self.shell.unregister_screen("replay")
