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
import threading
import tkinter as tk
from tkinter import ttk, filedialog

from ui.replay_import_090 import register_existing_qa_recording_090

from ui.design_system import PALETTE
from ui.replay_access_guard_090 import ReplayAccessGuard
from ui.replay_overview_controller import ReplayOverviewController
from ui.replay_player_090 import ReplayPlayerPanel090
from ui.replay_session_090 import ReplaySession090


class _ImportTask090:
    """Single background import, using only frozen Launcher 1.8.1 stdlib.

    Unlike concurrent.futures (not bundled in the already-published launcher),
    threading is a known trusted module in the original frozen host. Tk owns
    the polling callback; the worker never touches a Tk widget.
    """

    def __init__(self, func, *args, **kwargs):
        self._done = threading.Event()
        self._exception = None
        self._result = None

        def run():
            try:
                self._result = func(*args, **kwargs)
            except Exception as exc:
                self._exception = exc
            finally:
                self._done.set()

        # Match ThreadPoolExecutor's non-daemon worker lifetime; a source
        # registration may already be updating the SQLite ledger.
        self._thread = threading.Thread(
            target=run, name="ARE-G3-import", daemon=False)
        self._thread.start()

    def done(self):
        return self._done.is_set()

    def result(self):
        if not self.done():
            raise RuntimeError("Import is not finished")
        if self._exception is not None:
            raise self._exception
        return self._result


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
        tk.Label(frame, text="REPLAY STUDIO",
                 bg=PALETTE["canvas"], fg=PALETTE["text"],
                 font=("Segoe UI", 22, "bold"), anchor="w").pack(
                     fill="x", pady=(8, 3))
        tk.Label(frame, text="МОИ ГОНКИ  /  БИБЛИОТЕКА ЗАПИСЕЙ",
                 bg=PALETTE["canvas"], fg=PALETTE["accent"],
                 font=("Segoe UI", 10, "bold"), anchor="w").pack(
                     fill="x", pady=(1, 4))
        tk.Label(frame,
                 text="Одна история гонки с учётом Flashback. "
                      "Только завершённые записи текущего пилота.",
                 bg=PALETTE["canvas"], fg=PALETTE["muted"],
                 font=("Segoe UI", 10), anchor="w").pack(
                     fill="x", pady=(0, 18))
        sources = self.sources()
        self._paths = tuple(path for _, path in sources)

        card = tk.Frame(frame, bg=PALETTE["surface"],
                        highlightbackground=PALETTE["divider"],
                        highlightthickness=1)
        card.pack(fill="x", pady=(0, 13))
        tk.Label(card, text="Выберите гонку",
                 bg=PALETTE["surface"], fg=PALETTE["text"],
                 font=("Segoe UI", 13, "bold"), anchor="w").pack(
                     fill="x", padx=18, pady=(16, 2))
        tk.Label(card, text="Источники проверяются по профилю и состоянию записи.",
                 bg=PALETTE["surface"], fg=PALETTE["muted"],
                 font=("Segoe UI", 9), anchor="w").pack(
                     fill="x", padx=18, pady=(0, 9))
        chooser = tk.Frame(card, bg=PALETTE["surface"])
        chooser.pack(fill="x", padx=18, pady=(0, 13))
        race_list = tk.Listbox(
            chooser, height=min(7, max(2, len(sources))),
            bg=PALETTE["canvas"], fg=PALETTE["text"],
            selectbackground=PALETTE["accent_soft"],
            selectforeground=PALETTE["text"],
            highlightthickness=1, highlightbackground=PALETTE["divider"],
            highlightcolor=PALETTE["accent"], relief="flat",
            font=("Segoe UI", 11), activestyle="none",
            exportselection=False, cursor="hand2")
        race_scroll = ttk.Scrollbar(chooser, orient="vertical",
                                    command=race_list.yview)
        race_list.configure(yscrollcommand=race_scroll.set)
        race_scroll.pack(side="right", fill="y")
        race_list.pack(side="left", fill="x", expand=True)
        for i, (filename, _) in enumerate(sources):
            # The archive has no trusted race/date metadata in its ledger.
            # Do not invent track, date, number of laps or classification.
            race_list.insert("end", f"  {i + 1:02d}    Запись гонки   ·   {filename}")
        if sources:
            race_list.selection_set(0)
            race_list.activate(0)
        else:
            race_list.insert("end", "  Завершённых гонок пока нет")

        def selected_index():
            selected = race_list.curselection()
            return selected[0] if selected else -1

        def open_in_studio(_event=None):
            index = selected_index()
            if self._closed or index < 0 or index >= len(self._paths):
                return
            active = self.store.active()
            if active is None:
                return
            # One canonical cleaned history; the raw archive remains on disk
            # for provenance/diagnostics and is never a user-visible option.
            self.controller.invalidate()
            self._release_session()
            self._session = ReplaySession090(
                self._paths[index], profile_id=active.profile_id,
                authorize=self.guard, clean=True)
            self._player_choice = (active.profile_id, self._paths[index], True)
            self.shell.select("replay")

        open_button = tk.Button(
            frame, text="Открыть в Replay Studio", command=open_in_studio,
            state="normal" if sources else "disabled",
            bg=PALETTE["accent_soft"], fg=PALETTE["text"],
            activebackground=PALETTE["accent"], activeforeground=PALETTE["canvas"],
            disabledforeground=PALETTE["muted"],
            font=("Segoe UI", 11, "bold"), bd=0, relief="flat",
            padx=18, pady=11, cursor="hand2")
        open_button.pack(anchor="w", pady=(0, 15))
        race_list.bind("<Double-Button-1>", open_in_studio)
        race_list.bind("<Return>", open_in_studio)

        status = tk.Label(
            frame, text="", bg=PALETTE["canvas"], fg=PALETTE["muted"],
            anchor="w", justify="left")
        status.pack(fill="x", pady=(1, 5))
        import_button = tk.Button(
            frame, text="Подключить существующий SQLite…",
            bg=PALETTE["surface"], fg=PALETTE["muted"],
            activebackground=PALETTE["surface_raised"],
            activeforeground=PALETTE["text"],
            font=("Segoe UI", 10), bd=0, relief="flat",
            padx=16, pady=9, cursor="hand2")
        import_button.pack(anchor="w", pady=(2, 0))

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
            self._import_future = _ImportTask090(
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
        # A running import can finish its SQLite transaction. Never block
        # the Tk thread or attempt to terminate it halfway through a write.
        self._import_future = None
        self.controller.close()
        self.shell.unregister_screen("replay")
