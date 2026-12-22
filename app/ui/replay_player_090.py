"""G3-B opt-in Replay transport UI (capture time, not Flashback-corrected).

All file reads run in ReplayTransport090's worker. Tk event thread only
sets controls and polls completed results; never opens a SQLite connection.
"""
import json
import tkinter as tk
from tkinter import ttk
from time import monotonic

from ui.design_system import PALETTE
from ui.assets_090 import asset_file
from ui.replay_transport_090 import ReplayTransport090
from ui.replay_clean_transport_090 import CleanReplayTransport090
from replay_events_090 import EVENT_LABELS_090, JOURNAL_EVENT_CODES_090
from replay_qa_diagnostics_090 import build_qa_diagnostics_090
from ui.replay_timeline_090 import EventTimeline090
from ui.replay_studio_layout_090 import mount_replay_studio_090
from ui.replay_journal_090 import search_event_messages_090
from ui.replay_aero_presentation_090 import present_aero_090


def _clock(t):
    t = max(0, int(t))
    return f"{t // 60:02d}:{t % 60:02d}"


class ReplayPlayerPanel090(tk.Frame):
    """One view mounted in standalone REPLAY STUDIO, no second player."""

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
        self._radio_journal = None
        self._radio_window = None

        mount_replay_studio_090(self, on_back=on_back)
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
        narrow = event.width < 850
        if narrow != self._narrow_layout:
            self._narrow_layout = narrow
            for card in (self._main_column, self._side_column,
                         self.chronology_card, self.journal_card):
                card.grid_forget()
            if narrow:
                self._main_column.grid(
                    row=0, column=0, columnspan=2, sticky="ew")
                self._side_column.grid(
                    row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
                self.chronology_card.grid(
                    row=2, column=0, columnspan=2, sticky="ew", pady=(10, 0))
                self.journal_card.grid(
                    row=3, column=0, columnspan=2, sticky="ew", pady=(10, 16))
            else:
                self._main_column.grid(
                    row=0, column=0, sticky="new", padx=(0, 10))
                self._side_column.grid(row=0, column=1, sticky="new")
                self.chronology_card.grid(
                    row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
                self.journal_card.grid(
                    row=2, column=0, columnspan=2, sticky="ew", pady=(10, 16))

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
        self.speed_button.configure(text=f"{self.transport.clock.speed:g}×")

    def _cycle_speed(self):
        options = (0.5, 1.0, 2.0, 4.0)
        current = self.transport.clock.speed
        index = options.index(current) if current in options else 1
        chosen = options[(index + 1) % len(options)]
        self.transport.clock.set_speed(chosen)
        self.speed.current(options.index(chosen))
        self.speed_button.configure(text=f"{chosen:g}×")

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
                        self._event_signature = None
                        self._render_session_context(result.get("session_context"))
                        self._radio_journal = result.get("radio_journal", {"status": "unavailable", "entries": ()})
                        self.radio_button.configure(state="normal")
                        self._display_event_page()
                        if self._event_catalog is not None and duration > 0:
                            self._timeline_model = EventTimeline090(
                                self._event_catalog.journal_markers,
                                origin_seconds=self._event_origin,
                                duration_seconds=duration)
                            self._timeline_draw()
                    self.scale.configure(to=max(0.001, duration))
                    self.timeline_time.configure(
                        text=f"{_clock(self.transport.clock.seconds)} / {_clock(duration)}")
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
                        self._sync_event_feed(seconds)
                    if not self._seeking:
                        self.scale.set(seconds)
                    self.timeline_time.configure(
                        text=f"{_clock(seconds)} / {_clock(self.transport.duration_seconds)}")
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
                            text=f"Подтверждённая телеметрия · игровое время {_clock(seconds)}")
                    elif result.get("consumed") == 0:
                        self.event.configure(text="Нет подтверждённых измерений в интервале")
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
            self._radio_journal = None
            self.radio_button.configure(state="disabled")
            self._close_radio_journal()
            self._render_session_context(None)
            self._timeline_model = None
            self._visible_event_rows = ()
            self._timeline_position = 0.0
            self.scale.set(0.0)
            if self.clean:
                self.event_list.delete(0, tk.END)
                self.event_page_info.configure(text="Запись недоступна")
                self.timeline.delete("all")
        self._schedule()

    def _close_radio_journal(self):
        window, self._radio_window = self._radio_window, None
        if window is not None and window.winfo_exists():
            window.destroy()

    def _show_radio_journal(self):
        if self._closed or not self._ready or self._radio_journal is None:
            return
        if self._radio_window is not None and self._radio_window.winfo_exists():
            self._radio_window.lift()
            return
        # The existing verified Replay worker delivered the bounded model.
        # This window has no file access, and does not play past voice calls.
        self.transport.clock.playing = False
        self.play_button.configure(text=" Пуск", image=self._control_images["play"])
        window = tk.Toplevel(self)
        self._radio_window = window
        window.title("Радио инженера")
        window.geometry("760x480")
        window.minsize(420, 260)
        window.configure(bg=PALETTE["canvas"])
        window.transient(self.winfo_toplevel())
        window.protocol("WM_DELETE_WINDOW", self._close_radio_journal)
        tk.Label(window, text="Радио инженера", bg=PALETTE["canvas"], fg=PALETTE["text"],
                 font=("Segoe UI", 16, "bold"), anchor="w").pack(fill="x", padx=16, pady=(14, 5))
        tk.Label(window, text="Время формирования реплик, включая реплики до Flashback. "
                 "Озвучивание не гарантировано. Время не синхронизируется с очищенной гонкой.",
                 bg=PALETTE["canvas"], fg=PALETTE["muted"], wraplength=680,
                 justify="left", anchor="w").pack(fill="x", padx=16, pady=(0, 10))
        pane = tk.Frame(window, bg=PALETTE["surface"])
        pane.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        journal = tk.Text(pane, bg=PALETTE["surface"], fg=PALETTE["text"],
                          relief="flat", wrap="word", padx=12, pady=10,
                          font=("Segoe UI", 11), insertwidth=0)
        scrollbar = ttk.Scrollbar(pane, orient="vertical", command=journal.yview)
        journal.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        journal.pack(side="left", fill="both", expand=True)
        status = self._radio_journal["status"]
        if status != "available":
            journal.insert("end", {"unavailable": "В этой записи журнал радио не сохранён.",
                                  "empty": "В этой гонке сообщений инженера не было.",
                                  "invalid": "Журнал радио повреждён или недоступен."}.get(status, "Журнал недоступен."))
        else:
            for entry in self._radio_journal["entries"]:
                lap = f" · круг {entry.lap}" if entry.lap is not None else ""
                journal.insert("end", f"{_clock(entry.capture_seconds)}{lap}\n{entry.text}\n\n")
        journal.configure(state="disabled")

    def _copy_qa_diagnostics(self):
        """Redacted, opt-in and in-memory: never export personal names/UID."""
        if not self.clean or self._event_catalog is None:
            self.identity_status.configure(text="QA: запись ещё не загружена")
            return
        data = build_qa_diagnostics_090(
            self._session_context, self._event_catalog,
            origin=self._event_origin)
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        try:
            self.clipboard_clear()
            self.clipboard_append(payload)
            self.identity_status.configure(
                text="QA: обезличенная диагностика скопирована")
        except tk.TclError:
            self.identity_status.configure(
                text="QA: не удалось скопировать диагностику")

    def _render_session_context(self, context):
        data = context if isinstance(context, dict) else {}
        self._session_context = data
        self.session_heading.configure(
            text=f"{data.get('session_type', 'Не определено')} · "
                 f"{data.get('circuit', 'Не определено')}")
        self.driver_heading.configure(
            text=f"Пилот: {data.get('driver', 'Не определено')}")
        self.team_heading.configure(
            text=f"Команда: {data.get('team', 'Не определено')}")
        self.identity_status.configure(
            text=f"Участники: {data.get('participants_status', 'Данные не загружены')}")

    def _select_event_mode(self, mode):
        if mode not in ("last40", "important"):
            raise ValueError("Invalid Replay event feed mode")
        self._event_mode = mode
        self._journal_detail = False
        self._journal_search = ""
        self._journal_codes = None
        self._event_page = 0
        self._event_follow = True
        self._event_signature = None
        self.advanced_events.pack_forget()
        for widget in (self.event_next, self.event_prev, self.event_latest):
            widget.pack_forget()
        self.event_mode_last.configure(
            bg=PALETTE["accent_soft"] if mode == "last40"
            else PALETTE["surface_raised"])
        self.event_mode_important.configure(
            bg=PALETTE["accent_soft"] if mode == "important"
            else PALETTE["surface_raised"])
        self._display_event_page()

    def _journal_scroll(self, *args):
        self._manual_journal_scroll(None)
        self.event_list.yview(*args)

    def _manual_journal_scroll(self, _event):
        if self._journal_detail or self._event_catalog is None:
            return
        self._event_follow = False
        if not self.event_latest.winfo_manager():
            self.event_latest.pack(side="right")

    def _follow_latest_events(self):
        self._event_follow = True
        self._event_signature = None
        self.event_latest.pack_forget()
        self._display_event_page()

    def _sync_event_feed(self, seconds, *, force=False):
        if self._event_catalog is None or not self.clean:
            return
        if not isinstance(seconds, (int, float)):
            return
        moved_back = seconds < self._event_current_position - .005
        self._event_current_position = max(0., float(seconds))
        if self._journal_detail:
            return
        if moved_back:
            self._event_follow = True
            self.event_latest.pack_forget()
        self.journal_timestamp.configure(
            text=f"На момент {_clock(self._event_current_position)}")
        model = self._event_catalog.at(
            self._event_current_position,
            important=self._event_mode == "important", limit=40)
        signature = (self._event_mode, model["total"], model["last_sequence"])
        # No Tk row destruction/rebuild on clock ticks without new events.
        if not force and signature == self._event_signature:
            return
        if not self._event_follow and not force and not moved_back:
            if not self.event_latest.winfo_manager():
                self.event_latest.pack(side="right")
            return
        self._event_signature = signature
        self.event_list.delete(0, tk.END)
        self._visible_event_rows = model["items"]
        for marker in model["items"]:
            tone = ("error" if marker.code in ("PENA", "COLL")
                    else "warning" if marker.code in ("RTMT", "SCAR")
                    else "accent")
            index = self.event_list.size()
            self.event_list.insert(
                tk.END, f"{_clock(marker.game_seconds - self._event_origin)}"
                        f"     ● {marker.code}     {marker.label}")
            self.event_list.itemconfig(index, fg=PALETTE[tone])
        if not model["items"]:
            self.event_list.insert(
                tk.END, ("Важных событий до этого момента не обнаружено"
                         if self._event_mode == "important"
                         else "До этого момента событий нет"))
        self.event_page_info.configure(
            text=f"Последние {len(model['items'])} из {model['total']}"
                 f" сообщений на {_clock(seconds)}")
        self.event_list.yview_moveto(1.0)

    def _toggle_event_search(self):
        """Full verified message archive is a deliberate secondary view."""
        self._journal_detail = not self._journal_detail
        self._event_page = 0
        self.event_search_toggle.configure(
            text=("Скрыть поиск" if self._journal_detail
                  else "Поиск по всей истории"))
        if self._journal_detail:
            self.advanced_events.pack(fill="x", before=self.event_list.master)
            self.event_prev.pack(side="right", padx=(7, 0))
            self.event_next.pack(side="right", padx=(7, 0))
            self.event_latest.pack_forget()
        else:
            for widget in (self.advanced_events, self.event_prev, self.event_next):
                widget.pack_forget()
            self._event_signature = None
        self._display_event_page()

    def _select_event_category(self, codes, label):
        self._journal_codes = tuple(codes) if codes is not None else None
        self._journal_detail = True
        self._event_page = 0
        self.event_category.configure(text=label + " ▾")
        if codes is not None and len(codes) == 1:
            self.event_filter.current(1 + tuple(code for code in EVENT_LABELS_090 if code in JOURNAL_EVENT_CODES_090).index(codes[0]))
        else:
            self.event_filter.current(0)
        self._display_event_page()

    def _filter_events(self, _event):
        # Legacy QA entrypoint deliberately requests the full history.
        i = self.event_filter.current()
        self._journal_codes = (tuple(code for code in EVENT_LABELS_090 if code in JOURNAL_EVENT_CODES_090)[i-1],) if i > 0 else None
        self._journal_detail = True
        self._event_page = 0
        self._display_event_page()

    def _search_events(self, _event=None):
        self._journal_search = self.event_query.get().strip()[:80]
        self._journal_detail = True
        self._event_page = 0
        self._display_event_page()

    def _event_turn(self, direction):
        if self._event_catalog is None or not self._journal_detail:
            return
        candidate = self._event_page + direction
        if candidate < 0:
            return
        rows, _total = search_event_messages_090(
            self._event_catalog.markers, codes=self._journal_codes,
            text=self._journal_search, offset=candidate * 12)
        if candidate > 0 and not rows:
            return
        self._event_page = candidate
        self._display_event_page()

    def _display_event_page(self):
        if not self.clean or self._event_catalog is None:
            return
        if not self._journal_detail:
            self._sync_event_feed(self._event_current_position, force=True)
            return
        self.event_list.delete(0, tk.END)
        selected, total = search_event_messages_090(
            self._event_catalog.markers, codes=self._journal_codes,
            text=self._journal_search, offset=self._event_page * 12)
        self._visible_event_rows = selected
        for marker in selected:
            self.event_list.insert(
                tk.END, f"{_clock(marker.game_seconds - self._event_origin)}"
                        f"    {marker.label}    ·    {marker.code}")
        if not selected:
            self.event_list.insert(tk.END, "Подтверждённых сообщений не найдено")
        offset = self._event_page * 12
        self.event_page_info.configure(
            text=(f"Показано {offset+1}–{offset+len(selected)} из {total} сообщений"
                  if selected else f"Найдено {total} сообщений"))
        if self.event_prev.winfo_manager():
            self.event_prev.configure(
                state="normal" if offset else "disabled")
            self.event_next.configure(
                state="normal" if offset+len(selected) < total else "disabled")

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
            self._event_follow = True
            self._event_signature = None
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
        fraction = min(1., max(0., (event.x - 24) / max(1, width - 48)))
        self._request_seek(self._timeline_model.seconds_at_fraction(fraction))

    def _timeline_draw(self):
        """One calm scrub track; events live in the separate time-linked feed."""
        if not self.clean or self._timeline_model is None:
            return
        width = self._timeline_width
        if width < 70:
            return
        c = self.timeline
        c.delete("all")
        left, right, baseline = 24, width-24, 35
        span = right-left
        fraction = min(1., max(
            0., self._timeline_position /
            max(0.001, self._timeline_model.duration_seconds)))
        cursor = left + span * fraction
        c.create_line(left, baseline, right, baseline,
                      fill=PALETTE["divider"], width=8, capstyle="round")
        if cursor > left:
            c.create_line(left, baseline, cursor, baseline,
                          fill=PALETTE["accent"], width=6, capstyle="round")
        for tick in (0., .25, .5, .75, 1.):
            x = left + tick * span
            c.create_line(x, 29, x, 41, fill=PALETTE["muted"], width=1)
        c.create_line(cursor, 9, cursor, 52,
                      fill=PALETTE["text"], width=2)
        c.create_oval(cursor-5, baseline-5, cursor+5, baseline+5,
                      fill=PALETTE["text"], outline="")
        c.create_text(left, 66, text="СТАРТ", fill=PALETTE["muted"],
                      anchor="w", font=("Segoe UI", 9))
        c.create_text(right, 66, text="ФИНИШ", fill=PALETTE["muted"],
                      anchor="e", font=("Segoe UI", 9))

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
        """One compact vehicle readout. Unknown telemetry is NEVER OFF."""
        status = present_aero_090(aero)
        tone = (PALETTE["success"] if status.state == "ON"
                else PALETTE["text"] if status.state == "OFF"
                else PALETTE["muted"])
        self.aero_status.configure(text=status.state, fg=tone)
        self.aero_caption.configure(text=status.caption)
        self.aero_availability.configure(text=status.availability)

    def _on_destroy(self, event):
        if event.widget is self:
            self.close()

    def close(self):
        if self._closed:
            return
        self._closed = True
        self._close_radio_journal()
        self._radio_journal = None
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

