"""ARE 0.9 Race Control — approved visual composition, verified data only.

Five modular panels, premium flat navy/graphite UI. This renderer is a pure
Tk view of an already checked Replay view-model: never accesses ProfileStore,
SQLite, sockets, user Data/, or invents racing values from the concept image.
"""
import tkinter as tk
from ui.design_system import PALETTE
from ui.overview_presentation_090 import build_chart_geometry, read_overview

BG = PALETTE["canvas"]
SURFACE = PALETTE["surface"]
BORDER = PALETTE["divider"]
TEXT = PALETTE["text"]
MUTED = PALETTE["muted"]
ACCENT = PALETTE["accent"]
GRID = "#2c3848"


def _label(parent, text, *, size=10, fg=TEXT, bold=False, bg=SURFACE, **kwargs):
    return tk.Label(parent, text=text, fg=fg, bg=bg,
                    font=("Segoe UI", size, "bold" if bold else "normal"),
                    **kwargs)


class _Card(tk.Frame):
    """Reusable flat card; header, divider and content container."""
    def __init__(self, master, title, *, subtitle=None):
        super().__init__(master, bg=SURFACE, bd=0, highlightthickness=1,
                         highlightbackground="#303c4d")
        self.header = tk.Frame(self, bg=SURFACE)
        self.header.pack(fill="x", padx=16, pady=(11, 6))
        _label(self.header, title, size=14, bold=True, anchor="w").pack(
            side="left", fill="x", expand=True)
        if subtitle:
            _label(self, subtitle, size=9, fg=MUTED, anchor="w").pack(
                fill="x", padx=16, pady=(0, 3))
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=16, pady=(1, 0))
        self.body = tk.Frame(self, bg=SURFACE)
        self.body.pack(fill="both", expand=True, padx=16, pady=(8, 10))


def _empty(parent, message, *, top=10):
    _label(parent, message, size=10, fg=MUTED, justify="left",
           anchor="nw", wraplength=205).pack(
               fill="both", expand=True, pady=(top, 0))


class RaceDashboard090(tk.Frame):
    """Approved five-card overview, with truthful Replay-only presentation."""

    def __init__(self, master, model=None, *, demo=False):
        super().__init__(master, bg=BG)
        self.preview_demo = demo is True
        self.prepared = read_overview(model)
        self._build()

    def _build(self):
        # The Overview is Replay analysis, NEVER the LIVE RACE car screen.
        # The old placeholder lap A/B and "Telemetry (comparison)" cards
        # are not a real analytical feature and must not be visible.
        for row, weight, minimum in ((0, 5, 226), (1, 2, 158)):
            self.rowconfigure(row, weight=weight, minsize=minimum)
        for column in range(12):
            self.columnconfigure(column, weight=1, uniform="dashboard")

        self.pace = _Card(self, "Темп по кругам", subtitle="Время круга, мин:сек")
        self.session = _Card(self, "Текущая сессия")
        self.debrief = _Card(self, "Разбор гонки")
        self.tyres = _Card(self, "Шины — тренд")
        self.summary = _Card(self, "Сводка телеметрии")

        self.pace.grid(row=0, column=0, columnspan=8, sticky="nsew",
                       padx=(0, 6), pady=(0, 11))
        self.session.grid(row=0, column=8, columnspan=4, sticky="nsew",
                          padx=(6, 0), pady=(0, 11))
        self.debrief.grid(row=1, column=0, columnspan=4, sticky="nsew",
                          padx=(0, 6))
        self.tyres.grid(row=1, column=4, columnspan=4, sticky="nsew",
                        padx=(6, 6))
        self.summary.grid(row=1, column=8, columnspan=4, sticky="nsew",
                          padx=(6, 0))

        self._pace()
        self._session()
        self._compact(self.debrief, "Разбор по фактам станет доступен\n"
                      "после проверки записи гонки.")
        self._compact(self.tyres, "Нет подтверждённых данных\n"
                      "об износе шин.")
        self._compact(self.summary, "Показатели скорости и торможения\n"
                      "пока недоступны.")

    def _pace(self):
        state = self.prepared
        bar = tk.Frame(self.pace.body, bg=SURFACE)
        bar.pack(fill="x")
        _label(bar, "ВРЕМЯ КРУГА", fg=MUTED, size=9, bold=True).pack(side="left")
        # A plain descriptor, not a clickable selector with no implementation.
        _label(bar, "ДЕМО · синтетика" if self.preview_demo else "Измеренные круги",
               size=9, fg=MUTED,
               anchor="e").pack(side="right")
        self.chart = tk.Canvas(
            self.pace.body, bg=SURFACE, height=132, bd=0,
            highlightthickness=0)
        self.chart.pack(fill="both", expand=True, pady=(5, 1))
        self.chart.bind("<Configure>", self._draw_pace)
        legend = tk.Frame(self.pace.body, bg=SURFACE)
        legend.pack(fill="x", pady=(1, 0))
        if state["status"] == "ready":
            marker = tk.Canvas(legend, width=31, height=12,
                               bg=SURFACE, highlightthickness=0)
            marker.pack(side="left", padx=(0, 7))
            marker.create_line(1, 6, 29, 6, fill=ACCENT, width=3)
            _label(legend, f"Мой темп · {state['count']} завершённых кругов",
                   fg=MUTED, size=9, anchor="w").pack(side="left")
        else:
            _label(legend, "Источник Replay не подключён", fg=MUTED,
                   size=9, anchor="w").pack(side="left")

    def _draw_pace(self, event):
        if event.widget is not self.chart:
            return
        c = self.chart
        c.delete("all")
        width, height = max(120, event.width), max(90, event.height)
        left, right, top, bottom = 52, width-14, 14, height-28
        for n in range(5):
            y = top + (bottom-top)*n/4
            c.create_line(left, y, right, y, fill=GRID, width=1)
        for n in range(9):
            x = left + (right-left)*n/8
            c.create_line(x, top, x, bottom, fill=GRID, width=1)
        c.create_line(left, bottom, right, bottom, fill="#647185")
        state = self.prepared
        if state["status"] != "ready":
            c.create_text((left+right)/2, (top+bottom)/2,
                          text="Нет подтверждённых кругов\nОткройте запись Replay",
                          fill=MUTED, justify="center", font=("Segoe UI", 10))
            return

        points = state["chart"]["points"]
        if not points:
            return
        # Reproject validated model geometry into this canvas' plot region.
        # Both dots and line segments use the *same* transformation, so
        # resizing cannot put measured values outside labeled axes.
        geometry = build_chart_geometry(points, width=width,
                                        height=height, padding=38)
        low, high = geometry["range_ms"]
        lo_lap, hi_lap = geometry["lap_range"]
        span_lap = max(1, hi_lap - lo_lap)
        span_time = max(1, high - low)
        def x_at(lap):
            return left + (lap - lo_lap) * (right-left) / span_lap
        def y_at(ms):
            return top + (high - ms) * (bottom-top) / span_time
        # Real axis values only, calculated from retained completed-lap data.
        from ui.overview_presentation_090 import format_lap_ms
        for n in range(5):
            ms = high - round((high-low)*n/4)
            y = top + (bottom-top)*n/4
            c.create_text(left-7, y, text=format_lap_ms(ms),
                          fill=MUTED, anchor="e", font=("Segoe UI", 8))
        for n in range(5):
            lap = lo_lap + round((hi_lap-lo_lap)*n/4)
            x = left + (right-left)*n/4
            c.create_text(x, bottom+14, text=str(lap), fill=MUTED,
                          font=("Segoe UI", 8))
        # Adjacent measured laps only. Gaps explicitly break the polyline.
        run = []
        last_lap = None
        for point in geometry["points"]:
            if last_lap is not None and point["lap"] != last_lap + 1:
                if len(run) > 1:
                    c.create_line(*run, fill=ACCENT, width=2, smooth=False)
                run = []
            run.extend((x_at(point["lap"]), y_at(point["time_ms"])))
            last_lap = point["lap"]
        if len(run) > 2:
            c.create_line(*run, fill=ACCENT, width=2, smooth=False)
        for point in geometry["points"]:
            x, y = x_at(point["lap"]), y_at(point["time_ms"])
            c.create_oval(x-2, y-2, x+2, y+2, fill=ACCENT, outline="")
        c.create_text(right-3, 9, text=f"Лучший: {state['best']}",
                      anchor="ne", fill=ACCENT, font=("Segoe UI", 10, "bold"))

    def _session(self):
        # The approved illustration contains session/lap/pilot/car details
        # that are NOT present in the current verified model. Do not copy them.
        rows = (("Трасса", "Нет данных"), ("Сессия", "Нет данных"),
                ("Пилот", "Не выбран"), ("Болид", "Нет данных"),
                ("Источник", "ДЕМО" if self.preview_demo else
                 ("Replay" if self.prepared["status"] == "ready"
                  else "Не подключён")))
        for left, right in rows:
            row = tk.Frame(self.session.body, bg=SURFACE)
            row.pack(fill="x", pady=(4, 5))
            _label(row, left, size=10, fg=MUTED).pack(side="left")
            _label(row, right, size=10, anchor="e").pack(side="right")
            tk.Frame(self.session.body, height=1, bg=GRID).pack(fill="x")

    @staticmethod
    def _compact(card, text):
        _empty(card.body, text, top=5)
