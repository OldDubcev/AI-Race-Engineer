"""FEAT-012/015: one-worker, non-blocking Replay overview lifecycle.

A host must pass an ownership/policy validator that checks both profile ID
and recording path. Validation runs again immediately before reading, and
must reject active recordings, unowned legacy paths and symlinks. The worker
never calls Tk; only the owner (main/UI thread) calls poll().
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Lock

from replay import load
from ui.overview_model import build_overview


class ReplayOverviewWorker:
    """Single-flight, generation-tagged read-only Replay computations."""

    def __init__(self, validate_access, loader=None, builder=build_overview):
        if loader is None:
            # Always use SQLite mode=ro for real game recordings.
            # Tests may still inject a deterministic fixture loader.
            loader = lambda path, clean=True: load(path, clean=clean, readonly=True)
        if not callable(validate_access) or not callable(loader) or not callable(builder):
            raise TypeError("Требуются проверка доступа, загрузчик и аналитика")
        self._validate = validate_access
        self._load = loader
        self._build = builder
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ARE-replay")
        self._queue = Queue(maxsize=1)
        self._lock = Lock()
        self._generation = 0
        self._closed = False
        self._future = None

    def request(self, profile_id, recording_path, selected_laps=None):
        """Queue at most one active operation; returns a generation token.

        Caller must invoke this on its UI thread. The new request invalidates
        an older result; already running sqlite reads cannot be interrupted.
        A second request is rejected while work is in progress to avoid
        unbounded queues and memory on repeated clicks.
        """
        with self._lock:
            if self._closed:
                raise RuntimeError("Загрузчик завершил работу")
            if self._future is not None and not self._future.done():
                raise RuntimeError("Предыдущая запись ещё загружается")
            if not isinstance(profile_id, str) or not profile_id.strip():
                raise ValueError("Идентификатор профиля не задан")
            path = Path(recording_path)
            if path.suffix.lower() != ".sqlite" or path.is_symlink():
                raise ValueError("Недопустимый путь Replay")
            self._generation += 1
            token = self._generation
            self._future = self._executor.submit(
                self._perform, token, profile_id, path, selected_laps)
            return token

    def _perform(self, token, profile_id, path, selected_laps):
        try:
            # Validator must verify live profile identity + ownership BEFORE
            # the loader touches the path. A revoked profile gets no data.
            if self._validate(profile_id, path) is not True:
                raise PermissionError("Запись недоступна выбранному профилю")
            result = self._build(self._load(path, clean=True),
                                 selected_laps=selected_laps)
            # Ownership and writer status may change while a large Replay is
            # being decoded. Never publish a model after authorization was
            # revoked midway through the read. The controller's generation
            # token independently discards old UI selections.
            if self._validate(profile_id, path) is not True:
                raise PermissionError("Доступ к Replay изменился при загрузке")
            message = ("ready", result)
        except Exception:
            # Never propagate exception details containing local file paths
            # or profile names into UI or bug-report screenshots.
            message = ("error", "Не удалось загрузить или проверить Replay")
        # Never retain multiple heavy Replay models when Tk polling stalls.
        try:
            self._queue.put_nowait((token, message))
        except Full:
            try:
                self._queue.get_nowait()
            except Empty:
                pass
            self._queue.put_nowait((token, message))

    def poll(self):
        """Call on UI thread only; returns latest event or None."""
        latest = None
        while True:
            try:
                token, event = self._queue.get_nowait()
            except Empty:
                break
            with self._lock:
                if not self._closed and token == self._generation:
                    latest = event
        return latest

    def invalidate(self):
        """Call when active profile/recording changes, before presenting data."""
        with self._lock:
            self._generation += 1
            return self._generation

    def close(self):
        """Invalidate results; do not wait for a running SQLite read on Tk."""
        with self._lock:
            self._generation += 1
            self._closed = True
        self._executor.shutdown(wait=False, cancel_futures=True)
