"""G3-B opt-in Replay transport UI (capture time, not Flashback-corrected).

All file reads run in ReplayTransport090's worker. Tk event thread only
sets controls and polls completed results; never opens a SQLite connection.
"""
import tkinter as tk
from tkinter import ttk
from time import monotonic

from ui.design_system import PALETTE
from ui.replay_transport_090 import ReplayTransport090


def _clock(t):
    t = max(0, int(t))
    return f"{t // 60:02d}:{t % 60:02d}"


class ReplayPlayerPanel090(tk.Frame):
    """Child of the existing Replay screen, not an additional app/window."""

    def __init__(self, parent, *, path, profile_id, authorize, on_back):
        super().__init__(parent, bg=PALETTE["canvas"])
        self.transport = ReplayTransport090(
            path, profile_id=profile_id, authorize=authorize)
        self._closed = False
        self._after = None
        self._ready = False
        self._last_tick = monotonic()
        self._seeking = False
        self._last_message = None

        tk.Label(self, text="REPLAY  /  ВОСПРОИЗВЕДЕНИЕ RAW",
                 bg=PALETTE["canvas"], fg=PALETTE["text"],
                 font=("Segoe UI", 18, "bold"), anchor="w").pack(
                     fill="x", pady=(8, 8))
        tk.Label(self, text="G3 QA · время захвата · Flashback-коррекция появится в G3-C",
                 bg=PALETTE["canvas"], fg=PALETTE["muted"],
                 anchor="w").pack(fill="x", pady=(0, 15))
        self.info = tk.Label(self, text="Проверка записи…",
                             bg=PALETTE["canvas"], fg=PALETTE["text"], anchor="w")
        self.info.pack(fill="x")
        self.scale = ttk.Scale(self, from_=0, to=1, orient="horizontal")
        self.scale.pack(fill="x", pady=(12, 8))
        self.scale.bind("<ButtonPress-1>", self._drag_begin)
        self.scale.bind("<ButtonRelease-1>", self._drag_end)
        buttons = tk.Frame(self, bg=PALETTE["canvas"])
        buttons.pack(fill="x", pady=(4, 12))
        self.play_button = ttk.Button(buttons, text="▶ Пуск", command=self._toggle,
                                      state="disabled")
        self.play_button.pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="◀ К списку", command=on_back).pack(side="left")
        tk.Label(buttons, text="Скорость:", bg=PALETTE["canvas"],
                 fg=PALETTE["muted"]).pack(side="left", padx=(22, 7))
        self.speed = ttk.Combobox(buttons, state="readonly", width=5,
                                  values=("0.5×", "1×", "2×", "4×"))
        self.speed.current(1)
        self.speed.pack(side="left")
        self.speed.bind("<<ComboboxSelected>>", self._change_speed)
        self.event = tk.Label(
            self, text="Ожидание исходного RAW-потока",
            fg=PALETTE["muted"], bg=PALETTE["surface"],
            anchor="w", padx=12, pady=12)
        self.event.pack(fill="x", pady=(6, 8))
        self.bind("<Destroy>", self._on_destroy, add="+")
        try:
            self.transport.start()
        except RuntimeError:
            self.info.configure(text="Не удалось начать чтение записи")
        self._schedule()

    def _drag_begin(self, _event):
        if self._ready:
            self._seeking = True
            self.transport.clock.playing = False

    def _drag_end(self, _event):
        if not self._ready:
            return
        self._seeking = False
        self.transport.seek(float(self.scale.get()))
        self.play_button.configure(text="▶ Пуск")
        self.event.configure(text="Поиск кадра…")

    def _change_speed(self, _event):
        option = self.speed.get().replace("×", "")
        self.transport.clock.set_speed(float(option))

    def _toggle(self):
        if not self._ready:
            return
        self.transport.clock.playing = not self.transport.clock.playing
        self._last_tick = monotonic()
        self.play_button.configure(
            text="Ⅱ Пауза" if self.transport.clock.playing else "▶ Пуск")

    def _schedule(self):
        if not self._closed:
            self._after = self.after(100, self._poll)

    def _poll(self):
        self._after = None
        if self._closed:
            return
        now = monotonic()
        dt = min(0.5, max(0.0, now - self._last_tick))
        self._last_tick = now
        try:
            result = self.transport.poll()
            if isinstance(result, dict):
                if "duration" in result:
                    self._ready = True
                    duration = result["duration"]
                    self.scale.configure(to=max(0.001, duration))
                    self.play_button.configure(state="normal")
                    self.info.configure(
                        text=f"00:00 / {_clock(duration)} · {result['count']:,} RAW-пакетов")
                if "position" in result:
                    seconds = result["position"]
                    if not self._seeking:
                        self.scale.set(seconds)
                    self.info.configure(
                        text=f"{_clock(seconds)} / {_clock(self.transport.duration_seconds)}"
                             f" · {self.transport.packet_count:,} RAW-пакетов")
                    frame = result.get("frame")
                    if frame is not None:
                        self.event.configure(
                            text=f"Последний пакет: ID {frame.packet[6]} · "
                                 f"время захвата {_clock(frame.capture_seconds)}")
                    elif result.get("consumed") == 0:
                        self.event.configure(text="В этом интервале пакетов нет")
                    if result.get("end"):
                        self.transport.clock.playing = False
                        self.play_button.configure(text="▶ Пуск")
            if self._ready and self.transport.clock.playing:
                self.transport.tick(dt)
        except Exception:
            self.transport.clock.playing = False
            self._ready = False
            self.play_button.configure(state="disabled")
            self.info.configure(text="Ошибка чтения / доступ к записи отозван")
            self.event.configure(text="Запись недоступна")
        self._schedule()

    def _on_destroy(self, event):
        if event.widget is self:
            self.close()

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._after is not None:
            self.after_cancel(self._after)
            self._after = None
        self.transport.close()
