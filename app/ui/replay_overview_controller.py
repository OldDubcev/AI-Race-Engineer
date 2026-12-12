"""Opt-in Tk-thread coordinator for the ARE 0.9 Replay overview.

The host controls profile/recording selection and supplies an ownership guard;
no recording browser or original ARE 0.8.4 UX is replaced by this module.
"""
from ui.overview_screen_090 import register_replay_overview
from ui.replay_overview_worker import ReplayOverviewWorker


class ReplayOverviewController:
    """UI callbacks are invoked only via host Tk .after on its own thread."""

    def __init__(self, shell, validate_access, *, worker=None, interval_ms=100):
        if type(interval_ms) is not int or not 20 <= interval_ms <= 1000:
            raise ValueError("Недопустимый период проверки Replay")
        self.shell = shell
        self.worker = worker if worker is not None else ReplayOverviewWorker(validate_access)
        self.interval_ms = interval_ms
        self._scheduled = None
        self._active = False
        self._closed = False

    def open(self, profile_id, recording_path, selected_laps=None):
        """Start read-only processing; immediately show a neutral status."""
        if self._closed:
            raise RuntimeError("Контроллер Replay закрыт")
        self.worker.request(profile_id, recording_path, selected_laps=selected_laps)
        # Even within one pilot, the previous recording must not remain
        # visible while a new selection is being verified in the worker.
        self.shell.unregister_screen("overview")
        self._active = True
        self.shell.set_source_status("REPLAY · загрузка проверенной записи…")
        if self._scheduled is None:
            self._scheduled = self.shell.after(self.interval_ms, self._poll)

    def _poll(self):
        """Executed only on Tk thread, never inside the worker."""
        self._scheduled = None
        if self._closed or not self._active:
            return
        item = self.worker.poll()
        if item is None:
            self._scheduled = self.shell.after(self.interval_ms, self._poll)
            return
        self._active = False
        kind, result = item
        if kind == "ready":
            try:
                register_replay_overview(self.shell, result)
            except (TypeError, ValueError):
                self.shell.set_source_status("REPLAY · недостаточно подтверждённых данных")
            else:
                self.shell.set_source_status("REPLAY · измеренные времена кругов")
        else:
            self.shell.set_source_status("REPLAY · не удалось открыть запись")

    def invalidate(self):
        """Call synchronously before changing profile/recording identity."""
        if self._closed:
            return
        self.worker.invalidate()
        self._active = False
        if self._scheduled is not None:
            self.shell.after_cancel(self._scheduled)
            self._scheduled = None
        # Drop the widget and retained model before changing the active pilot.
        self.shell.unregister_screen("overview")
        self.shell.set_source_status("Источник не подключён")

    def close(self):
        if self._closed:
            return
        self.invalidate()
        self._closed = True
        self.worker.close()
