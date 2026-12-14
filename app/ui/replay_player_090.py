"""G3-B opt-in Replay transport UI (capture time, not Flashback-corrected).

All file reads run in ReplayTransport090's worker. Tk event thread only
sets controls and polls completed results; never opens a SQLite connection.
"""
import tkinter as tk
from tkinter import ttk
from time import monotonic

from ui.design_system import PALETTE
from ui.assets_090 import asset_file
from ui.replay_transport_090 import ReplayTransport090
from ui.replay_clean_transport_090 import CleanReplayTransport090
from replay_events_090 import EVENT_LABELS_090
from ui.replay_timeline_090 import EventTimeline090
from ui.replay_charts_090 import ReplayCharts090


def _clock(t):
    t = max(0, int(t))
    return f"{t // 60:02d}:{t % 60:02d}"


class ReplayPlayerPanel090(tk.Frame):
    """Child of the existing Replay screen, not an additional app/window."""

    def __init__(self, parent, *, path, profile_id, authorize, on_back,
                 clean=False, session=None):
        super().__init__(parent, bg=PALETTE["canvas"])
        self.clean = bool(clean)
        self._shared_session = session
        if session is not None:
            if session.clean != self.clean or session.profile_id != profile_id or session.path != path:
                raise ValueError("Replay view/session identity mismatch")
            self.transport = session
        else:
            # Backward-compatible standalone QA panel; production G3.2 host
            # always supplies a shared, host-owned transport.
            transport_type = CleanReplayTransport090 if self.clean else ReplayTransport090
            self.transport = transport_type(
                path, profile_id=profile_id, authorize=authorize)
        self._closed = False
        self._after = None
        self._ready = False
        self._last_tick = monotonic()
        self._seeking = False
        self._last_message = None

        tk.Label(self, text=("REPLAY STUDIO" if self.clean
                             else "REPLAY / ДИАГНОСТИКА RAW"),
                 bg=PALETTE["canvas"], fg=PALETTE["text"],
                 font=("Segoe UI", 18, "bold"), anchor="w").pack(
                     fill="x", pady=(8, 8))
        tk.Label(self, text=("G3 QA · игровое время · отменённые Flashback-ветки исключены"
                             if self.clean else
                             "G3 QA · время захвата · отменённые ветки видны"),
                 bg=PALETTE["canvas"], fg=PALETTE["muted"],
                 anchor="w").pack(fill="x", pady=(0, 15))
        self.info = tk.Label(self, text="Проверка записи…",
                             bg=PALETTE["canvas"], fg=PALETTE["text"], anchor="w")
        self.info.pack(fill="x")
        self._timeline_model = None
        self._timeline_position = 0.0
        self._timeline_width = 0
        if self.clean:
            strip = tk.Frame(
                self, bg=PALETTE["surface"],
                highlightbackground=PALETTE["divider"], highlightthickness=1)
            strip.pack(fill="x", pady=(10, 0))
            tk.Label(
                strip, text="СОБЫТИЯ ГОНКИ · НАЖМИТЕ ДЛЯ ПЕРЕМОТКИ",
                bg=PALETTE["surface"], fg=PALETTE["muted"],
                anchor="w", font=("Segoe UI", 9, "bold")
            ).pack(fill="x", padx=12, pady=(8, 2))
            self.timeline = tk.Canvas(
                strip, height=38, bg=PALETTE["surface"],
                highlightthickness=0, bd=0, cursor="hand2")
            self.timeline.pack(fill="x", padx=10, pady=(0, 6))
            self.timeline.bind("<Configure>", self._timeline_resize)
            self.timeline.bind("<Button-1>", self._timeline_click)
        self.scale = ttk.Scale(self, from_=0, to=1, orient="horizontal")
        self.scale.pack(fill="x", pady=(12, 8))
        self.scale.bind("<ButtonPress-1>", self._drag_begin)
        self.scale.bind("<ButtonRelease-1>", self._drag_end)
        buttons = tk.Frame(self, bg=PALETTE["canvas"])
        buttons.pack(fill="x", pady=(4, 12))
        # Original external PNG asset, cropped once on Tk initialization.
        # No Canvas drawing / runtime generation. PhotoImage references
        # stay alive as long as this Replay panel exists.
        self._control_atlas = tk.PhotoImage(
            master=self, file=str(asset_file("replay_controls")))
        self._control_images = {}
        for name, x in (("play", 0), ("pause", 48)):
            img = tk.PhotoImage(master=self, width=48, height=48)
            self.tk.call(str(img), "copy", str(self._control_atlas),
                         "-from", x, 0, x + 48, 48, "-to", 0, 0)
            self._control_images[name] = img
        self.play_button = tk.Button(
            buttons, text=" Пуск", image=self._control_images["play"],
            compound="left", command=self._toggle, state="disabled",
            bg=PALETTE["canvas"], fg=PALETTE["text"],
            activebackground=PALETTE["surface_raised"],
            activeforeground=PALETTE["text"], relief="flat",
            bd=0, highlightthickness=0, cursor="hand2",
            font=("Segoe UI", 11, "bold"))
        self.play_button.pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="◀ К списку", command=on_back).pack(side="left")
        tk.Label(buttons, text="Скорость:", bg=PALETTE["canvas"],
                 fg=PALETTE["muted"]).pack(side="left", padx=(22, 7))
        self.speed = ttk.Combobox(buttons, state="readonly", width=5,
                                  values=("0.5×", "1×", "2×", "4×"))
        playback_speeds = (0.5, 1.0, 2.0, 4.0)
        self.speed.current(playback_speeds.index(self.transport.clock.speed))
        self.speed.pack(side="left")
        self.speed.bind("<<ComboboxSelected>>", self._change_speed)
        # One scrollable workspace keeps controls/timeline visible even at
        # 125–150% DPI. Charts and event rail share the same Replay worker.
        container = tk.Frame(self, bg=PALETTE["canvas"])
        container.pack(fill="both", expand=True)
        self.workspace_canvas = tk.Canvas(
            container, bg=PALETTE["canvas"], bd=0, highlightthickness=0)
        scrollbar = ttk.Scrollbar(
            container, orient="vertical", command=self.workspace_canvas.yview)
        self.workspace_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.workspace_canvas.pack(side="left", fill="both", expand=True)
        self.workspace_frame = tk.Frame(
            self.workspace_canvas, bg=PALETTE["canvas"])
        self._workspace_id = self.workspace_canvas.create_window(
            (0, 0), window=self.workspace_frame, anchor="nw")
        self.workspace_frame.bind(
            "<Configure>", lambda _e: self.workspace_canvas.configure(
                scrollregion=self.workspace_canvas.bbox("all")))
        self.workspace_canvas.bind("<Configure>", self._workspace_resize)
        self._main_column = tk.Frame(
            self.workspace_frame, bg=PALETTE["canvas"])
        self._side_column = tk.Frame(
            self.workspace_frame, bg=PALETTE["canvas"])
        self.workspace_frame.grid_columnconfigure(0, weight=1)
        self._main_column.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self._side_column.grid(row=0, column=1, sticky="nsew")
        self._narrow_layout = False
        self.chart = None
        if self.clean:
            self.chart = ReplayCharts090(
                self._main_column,
                on_seek=lambda second: self._request_seek(
                    second, reason="выбор момента на графике"))
            self.chart.pack(fill="x", pady=(1, 8))
        self.event = tk.Label(
            self._side_column, text="Ожидание исходного RAW-потока",
            fg=PALETTE["muted"], bg=PALETTE["surface"],
            anchor="w", padx=12, pady=12)
        self.event.pack(fill="x", pady=(6, 8))
        self.race_event = tk.Label(
            self._side_column, text="События гонки: —", bg=PALETTE["surface"],
            fg=PALETTE["muted"], anchor="w", padx=12, pady=10)
        self.race_event.pack(fill="x", pady=(0, 8))
        self._event_catalog = None
        self._event_page = 0
        self._event_origin = 0.0
        self._visible_event_rows = ()
        self._event_filter_codes = (None,) + tuple(EVENT_LABELS_090)
        if self.clean:
            event_panel = tk.Frame(
                self._side_column, bg=PALETTE["surface"],
                highlightbackground=PALETTE["divider"],
                highlightthickness=1)
            event_panel.pack(fill="x", pady=(0, 8))
            event_header = tk.Frame(event_panel, bg=PALETTE["surface"])
            event_header.pack(fill="x", padx=12, pady=(8, 3))
            tk.Label(
                event_header, text="СОБЫТИЯ ГОНКИ · ПЕРЕХОД ПО ВРЕМЕНИ",
                bg=PALETTE["surface"], fg=PALETTE["accent"],
                font=("Segoe UI", 10, "bold")
            ).pack(side="left")
            self.event_filter = ttk.Combobox(
                event_header, state="readonly", width=16,
                values=("Все сообщения",) + tuple(EVENT_LABELS_090))
            self.event_filter.current(0)
            self.event_filter.pack(side="right")
            self.event_filter.bind("<<ComboboxSelected>>", self._filter_events)
            self.event_list = tk.Listbox(
                event_panel, height=5, width=30,
                bg=PALETTE["surface"], fg=PALETTE["text"],
                selectbackground=PALETTE["accent"],
                selectforeground=PALETTE["canvas"],
                font=("Segoe UI", 10), relief="flat",
                bd=0, highlightthickness=0, exportselection=False,
                activestyle="none", cursor="hand2")
            self.event_list.pack(fill="x", padx=12, pady=(2, 6))
            self.event_list.bind("<Double-Button-1>", self._jump_event)
            self.event_list.bind("<Return>", self._jump_event)
            event_footer = tk.Frame(event_panel, bg=PALETTE["surface"])
            event_footer.pack(fill="x", padx=12, pady=(0, 10))
            self.event_page_info = tk.Label(
                event_footer, text="События ещё загружаются…",
                bg=PALETTE["surface"], fg=PALETTE["muted"],
                anchor="w", font=("Segoe UI", 9))
            self.event_page_info.pack(side="left")
            self.event_next = tk.Button(
                event_footer, text="След. ›", command=lambda: self._event_turn(1),
                bg=PALETTE["surface_raised"], fg=PALETTE["text"],
                activebackground=PALETTE["accent"],
                relief="flat", bd=0, padx=10, pady=4)
            self.event_next.pack(side="right", padx=(6, 0))
            self.event_prev = tk.Button(
                event_footer, text="‹ Пред.", command=lambda: self._event_turn(-1),
                bg=PALETTE["surface_raised"], fg=PALETTE["text"],
                activebackground=PALETTE["accent"],
                relief="flat", bd=0, padx=10, pady=4)
            self.event_prev.pack(side="right")
        aero_card = tk.Frame(
            self._side_column, bg=PALETTE["surface"],
            highlightthickness=1, highlightbackground=PALETTE["divider"])
        aero_card.pack(fill="x", pady=(2, 8))
        tk.Label(aero_card, text="ACTIVE AERO  /  2026",
                 bg=PALETTE["surface"], fg=PALETTE["accent"],
                 font=("Segoe UI", 10, "bold"), anchor="w").pack(
                     fill="x", padx=12, pady=(10, 4))
        self.aero_status = tk.Label(
            aero_card, text="—", bg=PALETTE["surface"],
            fg=PALETTE["text"], font=("Segoe UI", 13, "bold"), anchor="w")
        self.aero_status.pack(fill="x", padx=12, pady=(0, 10))
        self.aero_switch = tk.Label(
            aero_card, text="Переключения режима: нет наблюдений",
            bg=PALETTE["surface"], fg=PALETTE["muted"],
            font=("Segoe UI", 10), anchor="w")
        self.aero_switch.pack(fill="x", padx=12, pady=(0, 10))
        # Measured data only. The actual controls may later be replaced
        # with original graphic assets without altering this domain model.
        self.metrics = tk.Frame(self._main_column, bg=PALETTE["canvas"])
        self.metrics.pack(fill="x", pady=(6, 8))
        self.readouts = {}
        for index, (key, title, unit) in enumerate((
                ("speed", "СКОРОСТЬ", "км/ч"),
                ("gear", "ПЕРЕДАЧА", ""),
                ("rpm", "ОБОРОТЫ", "об/мин"),
                ("lap", "КРУГ", ""),
                ("fuel", "ТОПЛИВО", "кг"),
                ("ers", "ERS", "%"),
                ("throttle", "ГАЗ", "%"),
                ("brake", "ТОРМОЗ", "%"))):
            col = index % 4
            row = index // 4
            self.metrics.columnconfigure(col, weight=1, uniform="replay")
            cell = tk.Frame(self.metrics, bg=PALETTE["surface"],
                            highlightbackground=PALETTE["divider"],
                            highlightthickness=1)
            cell.grid(row=row, column=col, sticky="nsew", padx=4, pady=4)
            tk.Label(cell, text=title, bg=PALETTE["surface"],
                     fg=PALETTE["muted"], font=("Segoe UI", 9),
                     anchor="w").pack(fill="x", padx=12, pady=(10, 4))
            value = tk.Label(cell, text="—", bg=PALETTE["surface"],
                             fg=PALETTE["text"],
                             font=("Segoe UI", 17, "bold"),
                             anchor="w")
            value.pack(fill="x", padx=12, pady=(0, 10))
            self.readouts[key] = (value, unit)
        self.bind("<Destroy>", self._on_destroy, add="+")
        try:
            self.transport.start()
        except RuntimeError:
            self.info.configure(text="Не удалось начать чтение записи")
        self._schedule()

    def _workspace_resize(self, event):
        if self._closed:
            return
        self.workspace_canvas.itemconfigure(
            self._workspace_id, width=max(1, event.width))
        narrow = event.width < 950
        if narrow != self._narrow_layout:
            self._narrow_layout = narrow
            self._side_column.grid_forget()
            self._main_column.grid_forget()
            if narrow:
                self._main_column.grid(row=0, column=0, sticky="ew")
                self._side_column.grid(row=1, column=0, sticky="ew", pady=(8, 0))
            else:
                self._main_column.grid(
                    row=0, column=0, sticky="nsew", padx=(0, 8))
                self._side_column.grid(
                    row=0, column=1, sticky="nsew")

    def _drag_begin(self, _event):
        if self._ready:
            self._seeking = True
            self.transport.clock.playing = False

    def _drag_end(self, _event):
        if not self._ready:
            return
        self._seeking = False
        self._request_seek(float(self.scale.get()))

    def _change_speed(self, _event):
        option = self.speed.get().replace("×", "")
        self.transport.clock.set_speed(float(option))

    def _toggle(self):
        if not self._ready:
            return
        self.transport.clock.playing = not self.transport.clock.playing
        self._last_tick = monotonic()
        self.play_button.configure(
            image=self._control_images["pause"] if self.transport.clock.playing
                  else self._control_images["play"],
            text=" Пауза" if self.transport.clock.playing else " Пуск")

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
                    if self.clean:
                        self._event_catalog = result.get("event_catalog")
                        self._event_origin = result.get("game_origin", 0.0)
                        self._event_page = 0
                        self._display_event_page()
                        if self._event_catalog is not None and duration > 0:
                            self._timeline_model = EventTimeline090(
                                self._event_catalog.markers,
                                origin_seconds=self._event_origin,
                                duration_seconds=duration)
                            self._timeline_draw()
                    self.scale.configure(to=max(0.001, duration))
                    if self.chart is not None:
                        if result.get("trace") is not None:
                            self.chart.set_data(result["trace"])
                        self.chart.set_cursor(self.transport.clock.seconds)
                    self.play_button.configure(state="normal")
                    timing = result.get("load_timings_ms")
                    timing_text = ""
                    if self.clean and timing:
                        # Display only bounded elapsed timings, not a path or
                        # session identifier. First-load user QA measures how
                        # much of a slow Bahrain open is index vs event work.
                        timing_text = (
                            f" · загрузка {timing['total_ms'] / 1000:.1f} с"
                            f" (индекс {timing['index_ms'] / 1000:.1f} с,"
                            f" события {timing['events_ms'] / 1000:.1f} с)")
                    restored = bool(result.get("session_restored"))
                    self.info.configure(
                        text=(f"{_clock(self.transport.clock.seconds)} / "
                              f"{_clock(duration)} · {result['count']:,} пакетов")
                             + (" · SESSION RESUME · без повторной индексации"
                                if restored else timing_text
                                + (" · CACHE " + result["cache_status"]
                                   if self.clean and result.get("cache_status") else "")))
                if "position" in result:
                    seconds = result["position"]
                    if self.clean:
                        self._timeline_position = seconds
                        self._timeline_draw()
                    if not self._seeking:
                        self.scale.set(seconds)
                    self.info.configure(
                        text=f"{_clock(seconds)} / {_clock(self.transport.duration_seconds)}"
                             f" · {self.transport.packet_count:,} пакетов" +
                             (" · SESSION RESUME" if result.get("session_restored") else "") +
                             (" · ограниченная предыстория" if result.get("seek_partial") else ""))
                    if self.chart is not None:
                        if result.get("trace") is not None:
                            self.chart.set_data(result["trace"])
                        self.chart.set_cursor(seconds)
                    self._render_measured(result.get("car", {}))
                    self._render_event_messages(result.get("events", ()))
                    self._render_aero(result.get("aero"), result.get("aero_transitions", ()))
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
            self._render_measured({})
            if self.chart is not None:
                self.chart.clear()
            self._render_aero(None, ())
            self._render_event_messages(())
            # An invalid/revoked session must not leave the previous owner's
            # event labels, measured playhead or clickable timeline visible.
            self._event_catalog = None
            self._timeline_model = None
            self._visible_event_rows = ()
            self._timeline_position = 0.0
            self.scale.set(0.0)
            if self.clean:
                self.event_list.delete(0, tk.END)
                self.event_page_info.configure(text="Запись недоступна")
                self.timeline.delete("all")
        self._schedule()

    def _filter_events(self, _event):
        self._event_page = 0
        self._display_event_page()

    def _event_turn(self, direction):
        if self._event_catalog is None:
            return
        candidate = self._event_page + direction
        code = self._event_filter_codes[self.event_filter.current()]
        try:
            self._event_catalog.page(code=code, page=candidate)
        except ValueError:
            return
        self._event_page = candidate
        self._display_event_page()

    def _display_event_page(self):
        if not self.clean or self._event_catalog is None:
            return
        code = self._event_filter_codes[self.event_filter.current()]
        page = self._event_catalog.page(code=code, page=self._event_page)
        self._visible_event_rows = page["items"]
        self.event_list.delete(0, tk.END)
        for marker in self._visible_event_rows:
            self.event_list.insert(
                tk.END, f"{_clock(marker.game_seconds)}    {marker.code}  ·  {marker.label}")
        self.event_page_info.configure(
            text=f"{page['total']:,} сообщений · стр. {page['page'] + 1}/{page['page_count']}")
        self.event_prev.configure(
            state="normal" if page["page"] > 0 else "disabled")
        self.event_next.configure(
            state="normal" if page["page"] + 1 < page["page_count"] else "disabled")

    def _jump_event(self, _event=None):
        if not self.clean or not self._ready:
            return
        selected = self.event_list.curselection()
        if not selected or selected[0] >= len(self._visible_event_rows):
            return
        marker = self._visible_event_rows[selected[0]]
        target = marker.game_seconds - self._event_origin
        self._request_seek(
            target, reason=f"{marker.code} · {_clock(marker.game_seconds)}")

    def _request_seek(self, seconds, *, reason=None):
        """One truthful UI action shared by scrub, event list and strip."""
        if not self._ready:
            return False
        self.transport.clock.playing = False
        self.play_button.configure(
            image=self._control_images["play"], text=" Пуск")
        if self.transport.seek(seconds):
            self._last_tick = monotonic()
            self.event.configure(
                text="Перемотка: " + (reason or _clock(seconds)) + "…")
            return True
        self.event.configure(text="Чтение занято · повторите переход")
        return False

    def _timeline_resize(self, event):
        self._timeline_width = event.width
        self._timeline_draw()

    def _timeline_click(self, event):
        if not self.clean or self._timeline_model is None or not self._ready:
            return
        width = self._timeline_width
        if width < 40:
            return
        fraction = min(1., max(0., (event.x - 6) / max(1, width - 12)))
        self._request_seek(self._timeline_model.seconds_at_fraction(fraction))

    def _timeline_draw(self):
        if not self.clean or self._timeline_model is None:
            return
        width = self._timeline_width
        if width < 40:
            return
        self.timeline.delete("all")
        left, right, baseline = 6, width - 6, 32
        span = right - left
        self.timeline.create_rectangle(
            left, baseline - 3, right, baseline - 1,
            fill=PALETTE["divider"], width=0)
        model = self._timeline_model
        maximum = max(1, model.maximum)
        for bucket in model.buckets:
            if not bucket.count:
                continue
            x = left + span * ((bucket.index + .5) / model.bins)
            high = 4 + 22 * (bucket.count / maximum) ** .5
            color = (PALETTE["warning"] if bucket.dominant_code in
                     ("PENA", "COLL", "SCAR", "RTMT")
                     else PALETTE["accent"])
            self.timeline.create_rectangle(
                x - 1.1, baseline - high, x + 1.1, baseline,
                fill=color, width=0)
        cursor = left + span * min(
            1., max(0., self._timeline_position / model.duration_seconds))
        self.timeline.create_rectangle(
            cursor - 1, 2, cursor + 1, baseline + 2,
            fill=PALETTE["text"], width=0)

    def _render_measured(self, car):
        for key, (label, unit) in self.readouts.items():
            value = car.get(key) if isinstance(car, dict) else None
            if value is None:
                label.configure(text="—")
            elif key in ("throttle", "brake"):
                label.configure(text=f"{value * 100:.0f} {unit}")
            elif key in ("fuel", "ers"):
                label.configure(text=f"{value:.1f} {unit}")
            else:
                label.configure(text=f"{value} {unit}".strip())

    def _render_event_messages(self, events):
        # Each line is a verified RAW message, not a counted incident.
        if not events:
            self.race_event.configure(text="События гонки: нет подтверждённых сообщений рядом")
            return
        recent = events[-2:]
        self.race_event.configure(
            text=" · ".join(f"{e.code} {_clock(e.game_seconds)}"
                            for e in recent))

    def _render_aero(self, aero, transitions):
        if not isinstance(aero, dict) or aero.get("mode") not in ("corner", "straight"):
            self.aero_status.configure(text="Нет подтверждённых данных",
                                       fg=PALETTE["muted"])
        else:
            title = "STRAIGHT MODE" if aero["mode"] == "straight" else "CORNER MODE"
            avail = aero.get("available")
            title += (" · доступно" if avail is True
                      else " · недоступно" if avail is False else "")
            self.aero_status.configure(
                text=title, fg=PALETTE["accent"] if aero["mode"] == "straight"
                else PALETTE["text"])
        if transitions:
            edge = transitions[-1]
            self.aero_switch.configure(
                text="Переключение: " + edge.previous_mode.upper() +
                     " → " + edge.current_mode.upper() + " · " +
                     _clock(edge.capture_seconds))
        else:
            self.aero_switch.configure(text="Переключения: нет новых наблюдений")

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
        if self._shared_session is not None:
            self._shared_session.detach()
        else:
            self.transport.close()
        # Explicitly release native Tcl PhotoImage assets on the Tk/UI
        # thread. Deferred Python GC on the Replay worker must never
        # invoke a PhotoImage destructor after Tk has been torn down.
        controls = getattr(self, "_control_images", None)
        if controls is not None:
            try:
                self.play_button.configure(image="")
            except tk.TclError:
                pass
            for photo in tuple(controls.values()):
                try:
                    self.tk.call("image", "delete", str(photo))
                except tk.TclError:
                    pass
            controls.clear()
        atlas = getattr(self, "_control_atlas", None)
        if atlas is not None:
            try:
                self.tk.call("image", "delete", str(atlas))
            except tk.TclError:
                pass
            self._control_atlas = None
