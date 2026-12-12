"""Approved ARE 0.9 Race Control dashboard layout — real UI, not an image.

Visual structure matches the user-approved 12 Dec 2026 concept: broad pace chart
and session card, lap comparison and telemetry, three compact bottom cards.
Only CONFIRMED Replay measurements can produce numerical values or chart lines.
Missing providers have explicit honest empty states, never simulated readings.
"""
import tkinter as tk

from ui.design_system import PALETTE
from ui.overview_presentation_090 import build_chart_geometry, read_overview

_BG = PALETTE["canvas"]
_SURFACE = PALETTE["surface"]
_LINE = PALETTE["divider"]
_TEXT = PALETTE["text"]
_MUTED = PALETTE["muted"]
_ACCENT = PALETTE["accent"]


def _label(parent, text, *, size=10, color=_TEXT, weight="normal", bg=_SURFACE, **kw):
    return tk.Label(parent, text=text, bg=bg, fg=color,
                    font=("Segoe UI", size, weight), **kw)


class _Card(tk.Frame):
    """Reusable flat panel with stable header and optional body."""
    def __init__(self, master, title, *, subtitle=None):
        super().__init__(master, bg=_SURFACE, highlightthickness=1,
                         highlightbackground="#303c4d", bd=0)
        head = tk.Frame(self, bg=_SURFACE)
        head.pack(fill="x", padx=16, pady=(13, 6))
        _label(head, title, size=15, weight="bold", anchor="w").pack(fill="x")
        if subtitle:
            _label(head, subtitle, size=9, color=_MUTED, anchor="w").pack(fill="x", pady=(1, 0))
        self.body = tk.Frame(self, bg=_SURFACE)
        self.body.pack(fill="both", expand=True, padx=16, pady=(3, 12))


def _empty(parent, message):
    _label(parent, message, size=10, color=_MUTED,
           justify="left", anchor="nw", wraplength=320).pack(
               fill="both", expand=True, pady=9)


class RaceDashboard090(tk.Frame):
    """Source-independent dashboard. Optional measured Replay data only."""

    def __init__(self, master, model=None):
        super().__init__(master, bg=_BG)
        self.prepared = read_overview(model)
        self._build()

    def _build(self):
        for row, weight in ((0, 5), (1, 3), (2, 2)):
            self.rowconfigure(row, weight=weight, uniform="dashboard")
        for col in range(12):
            self.columnconfigure(col, weight=1, uniform="dashboard-columns")

        self.pace = _Card(self, "Темп по кругам", subtitle="Время круга, мин:сек")
        self.pace.grid(row=0, column=0, columnspan=8, sticky="nsew", padx=(0, 6), pady=(0, 10))
        self.session = _Card(self, "Текущая сессия")
        self.session.grid(row=0, column=8, columnspan=4, sticky="nsew", padx=(6, 0), pady=(0, 10))
        self.compare = _Card(self, "Сравнение кругов")
        self.compare.grid(row=1, column=0, columnspan=7, sticky="nsew", padx=(0, 6), pady=(0, 10))
        self.telemetry = _Card(self, "Телеметрия (сравнение)")
        self.telemetry.grid(row=1, column=7, columnspan=5, sticky="nsew", padx=(6, 0), pady=(0, 10))
        self.debrief = _Card(self, "Разбор гонки")
        self.debrief.grid(row=2, column=0, columnspan=4, sticky="nsew", padx=(0, 6))
        self.tyres = _Card(self, "Шины — тренд")
        self.tyres.grid(row=2, column=4, columnspan=4, sticky="nsew", padx=(6, 6))
        self.summary = _Card(self, "Сводка телеметрии")
        self.summary.grid(row=2, column=8, columnspan=4, sticky="nsew", padx=(6, 0))

        self.chart = tk.Canvas(self.pace.body, bg=_SURFACE,
                               highlightthickness=0, borderwidth=0,
                               height=240)
        self.chart.pack(fill="both", expand=True)
        self.chart.bind("<Configure>", self._draw_pace)
        self._make_session()
        self._make_compare()
        _empty(self.telemetry.body, "Нет подтверждённых каналов скорости, газа и тормоза.\n"
                                  "График по дистанции появится после внедрения.")
        _empty(self.debrief.body, "Разбор будет построен только по проверенной записи гонки.")
        _empty(self.tyres.body, "Данные об износе шин пока недоступны.")
        _empty(self.summary.body, "Нет подтверждённых показателей для сводки.")
        self.bind("<Configure>", self._on_resize)

    def _make_session(self):
        # The approved mock has circuit, pilot and session rows; the current
        # model does not provide verified metadata, so show the true source.
        rows = (("Трасса", "Нет данных"),
                ("Сессия", "Нет данных"),
                ("Пилот", "Не выбран"),
                ("Болид", "Нет данных"),
                ("Источник", "Replay" if self.prepared["status"] == "ready" else "Не подключён"))
        for left, right in rows:
            frame = tk.Frame(self.session.body, bg=_SURFACE)
            frame.pack(fill="x", pady=6)
            _label(frame, left, color=_MUTED, anchor="w", size=10).pack(side="left")
            _label(frame, right, anchor="e", size=10).pack(side="right")
            tk.Frame(self.session.body, bg=_LINE, height=1).pack(fill="x")

    def _make_compare(self):
        comparison = self.prepared.get("comparison")
        if comparison:
            _label(self.compare.body, comparison, color=_ACCENT,
                   size=17, weight="bold", anchor="w", wraplength=500,
                   justify="left").pack(fill="x", pady=(14, 8))
            _label(self.compare.body, "Сравнение только измеренных полных времён. "
                   "Данных по секторам пока нет.", color=_MUTED,
                   size=9, justify="left", anchor="w", wraplength=500).pack(fill="x")
        else:
            _empty(self.compare.body, "Выберите два завершённых круга в Replay.\n"
                                     "До загрузки измерений разница неизвестна.")

    def _draw_pace(self, event):
        if event.widget is not self.chart:
            return
        c = self.chart
        c.delete("all")
        width, height = max(80, event.width), max(75, event.height)
        # Clear graph is intentional: never show the two screenshot example
        # lines, PIT marks or fabricated x-axis values without telemetry.
        for n in range(1, 5):
            y = height * n / 5
            c.create_line(32, y, width - 18, y, fill="#303c4d")
        for n in range(1, 8):
            x = 32 + (width - 50) * n / 8
            c.create_line(x, 15, x, height - 23, fill="#283443")
        if self.prepared["status"] != "ready":
            c.create_text(width / 2, height / 2,
                          text="Нет подтверждённых кругов\nОткройте запись Replay",
                          fill=_MUTED, justify="center",
                          font=("Segoe UI", 12))
            return
        points = self.prepared["chart"]["points"]
        if not points:
            return
        geo = build_chart_geometry(points, width=width, height=height, padding=32)
        for seg in geo["segments"]:
            coords = [n for pair in seg for n in pair]
            c.create_line(*coords, fill=_ACCENT, width=2, smooth=False)
        for point in geo["points"]:
            x, y = point["x"], point["y"]
            c.create_oval(x-2, y-2, x+2, y+2, fill=_ACCENT, outline="")
        c.create_text(35, height-10, text="Круг", anchor="w",
                      fill=_MUTED, font=("Segoe UI", 9))
        c.create_text(width-16, 8, text=f"Лучший: {self.prepared['best']}",
                      anchor="ne", fill=_ACCENT, font=("Segoe UI", 10, "bold"))

    def _on_resize(self, event):
        # Grid card layout is valid on laptops; avoid recursive calls by only
        # adjusting plain text wrapping and leaving native Tk grid to resize.
        if event.widget is self:
            pass
