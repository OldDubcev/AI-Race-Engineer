"""G3.3: one read-only synchronized Tk chart, never its own Replay player.

All points come from the already authorized CleanReplayTransport090 worker.
Canvas drawing is chart geometry only; branding/buttons stay approved PNGs.
"""
import math
import tkinter as tk

from ui.design_system import PALETTE

CHANNELS = (
    ("speed", "СКОРОСТЬ", "км/ч", 500.0, PALETTE["accent"]),
    ("throttle", "ГАЗ", "%", 100.0, PALETTE["success"]),
    ("brake", "ТОРМОЗ", "%", 100.0, PALETTE["error"]),
)


def segments_090(points, channel):
    """Split at missing samples or discontinuous original RAW chronology."""
    segments, current = [], []
    previous = None
    for sample in points:
        value = sample.get(channel)
        good = type(value) in (int, float) and math.isfinite(value)
        if not good:
            if current:
                segments.append(tuple(current))
            current, previous = [], None
            continue
        if previous is not None and (
                sample.get("break_before", False)
                or sample["seconds"] - previous["seconds"] > 1.5
                or sample["seconds"] <= previous["seconds"]
                or sample["sequence"] <= previous["sequence"]
                or sample["sequence"] - previous["sequence"] > 2048):
            if current:
                segments.append(tuple(current))
            current = []
        current.append(sample)
        previous = sample
    if current:
        segments.append(tuple(current))
    return tuple(segments)


class ReplayCharts090(tk.Frame):
    """Read-only speed/throttle/brake plot and one shared game-time cursor."""

    def __init__(self, parent, *, on_seek):
        super().__init__(parent, bg=PALETTE["surface"],
                         highlightbackground=PALETTE["divider"],
                         highlightthickness=1)
        self._on_seek = on_seek
        self._model = None
        self._seconds = 0.0
        self._enabled = False
        self._width = 0
        self._height = 260
        header = tk.Frame(self, bg=PALETTE["surface"])
        header.pack(fill="x", padx=16, pady=(13, 7))
        tk.Label(header, text="ТЕЛЕМЕТРИЯ АВТОМОБИЛЯ",
                 bg=PALETTE["surface"], fg=PALETTE["accent"],
                 font=("Segoe UI", 12, "bold"), anchor="w").pack(side="left")
        self.hover_label = tk.Label(
            header, text="Подтверждённые данные · игровое время",
            bg=PALETTE["surface"], fg=PALETTE["muted"],
            font=("Segoe UI", 9))
        self.hover_label.pack(side="right")
        self.canvas = tk.Canvas(
            self, height=self._height, bg=PALETTE["surface"],
            highlightthickness=0, bd=0, cursor="crosshair")
        self.canvas.pack(fill="x", padx=14, pady=(0, 1))
        self.canvas.bind("<Configure>", self._resize)
        self.canvas.bind("<Button-1>", self._clicked)
        self.canvas.bind("<Motion>", self._hover)
        self.canvas.bind("<Leave>", self._leave)
        legend = tk.Frame(self, bg=PALETTE["surface"])
        legend.pack(fill="x", padx=16, pady=(0, 12))
        for title, color in (("●  Скорость", PALETTE["accent"]),
                             ("●  Газ", PALETTE["success"]),
                             ("●  Тормоз", PALETTE["error"])):
            tk.Label(legend, text=title, bg=PALETTE["surface"], fg=color,
                     font=("Segoe UI", 9)).pack(side="left", padx=(0, 18))
        self._draw()

    def set_data(self, model):
        """Called only on Tk thread, with worker-verified trace snapshot."""
        if model is self._model:
            return
        self._model = model if isinstance(model, dict) else None
        self._enabled = self._model is not None
        self._draw()

    def set_cursor(self, seconds):
        if type(seconds) not in (int, float) or not math.isfinite(seconds):
            return
        self._seconds = float(seconds)
        self._cursor()

    def clear(self):
        self._model = None
        self._enabled = False
        self._seconds = 0.0
        self._draw()

    def _resize(self, event):
        self._width = event.width
        self._draw()

    @staticmethod
    def _clock(seconds):
        t = max(0, int(seconds))
        return f"{t // 60:02d}:{t % 60:02d}"

    def _limits(self):
        w = max(1, self._width)
        return 84, max(85, w - 12)

    def _x(self, seconds):
        a, b = self._limits()
        model = self._model
        if not model or model["end"] <= model["start"]:
            return a
        portion = (seconds - model["start"]) / (model["end"] - model["start"])
        return a + (b - a) * max(0., min(1., portion))

    def _clicked(self, event):
        if not self._enabled or not self._model:
            return
        left, right = self._limits()
        if event.x < left or event.x > right:
            return
        start, end = self._model["start"], self._model["end"]
        if end > start:
            fraction = (event.x - left) / (right - left)
            self._on_seek(start + fraction * (end - start))

    def _speed_bounds(self):
        points = self._model.get("points", ()) if self._model else ()
        values = [p.get("speed") for p in points
                  if type(p.get("speed")) is int and 0 <= p["speed"] <= 500]
        if not values:
            return 0.0, 500.0
        # The axis is labelled: autoscaling improves visibility without
        # altering a single measured speed value.
        low = max(0., float((min(values) // 20 - 1) * 20))
        high = min(500., float((max(values) // 20 + 2) * 20))
        if high-low < 60:
            high = min(500., low+60)
        return low, high

    def _draw(self):
        c = self.canvas
        c.delete("all")
        left, right = self._limits()
        if self._width < 180:
            return
        model = self._model
        for row, (key, title, unit, maximum, color) in enumerate(CHANNELS):
            top = 8 + row * 78
            bottom = top + 60
            low, high = self._speed_bounds() if key == "speed" else (0., maximum)
            c.create_rectangle(left, top, right, bottom,
                               fill=PALETTE["canvas"], outline="")
            for fraction in (0.25, 0.5, 0.75):
                gx = left + fraction * (right-left)
                c.create_line(gx, top, gx, bottom,
                              fill=PALETTE["divider"], dash=(2, 6))
            c.create_line(left, bottom, right, bottom,
                          fill=PALETTE["divider"])
            c.create_text(4, top+11, text=title, fill=color,
                          anchor="w", font=("Segoe UI", 9, "bold"))
            c.create_text(4, top+29, text=(f"{int(low)}–{int(high)} {unit}"
                                          if key == "speed" else unit),
                          fill=PALETTE["muted"], anchor="w",
                          font=("Segoe UI", 8))
            if not model or not model.get("points"):
                c.create_text((left+right)/2, top+29,
                              text="Нет подтверждённых измерений",
                              fill=PALETTE["muted"], font=("Segoe UI", 10))
                continue
            has_valid = False
            for line in segments_090(model["points"], key):
                coords = []
                for p in line:
                    value = p[key]
                    if not low <= value <= high:
                        continue
                    has_valid = True
                    coords.extend((self._x(p["seconds"]),
                                   bottom-5 - (value-low) / max(1., high-low) * 50))
                if len(coords) >= 4:
                    c.create_line(*coords, fill=color, width=2.3,
                                  capstyle="round", joinstyle="round")
                elif len(coords) == 2:
                    x, y = coords
                    c.create_oval(x-2, y-2, x+2, y+2,
                                  fill=color, outline="")
            if not has_valid:
                c.create_text((left+right)/2, top+29,
                              text="Нет подтверждённых измерений",
                              fill=PALETTE["muted"], font=("Segoe UI", 10))
        if model:
            for fraction in (0, .25, .5, .75, 1):
                seconds = model["start"]+(model["end"]-model["start"])*fraction
                c.create_text(self._x(seconds), 252,
                              text=self._clock(seconds), fill=PALETTE["muted"],
                              anchor="s", font=("Segoe UI", 9))
        self._cursor()

    def _hover(self, event):
        c = self.canvas
        c.delete("hover")
        model = self._model
        if not model or self._width < 180:
            return
        left, right = self._limits()
        if event.x < left or event.x > right:
            return
        fraction = (event.x-left) / max(1., right-left)
        seconds = model["start"]+fraction*(model["end"]-model["start"])
        c.create_line(event.x, 6, event.x, 244,
                      fill=PALETTE["muted"], dash=(3, 5), tags="hover")
        points = model.get("points", ())
        if not points:
            self.hover_label.configure(text=self._clock(seconds)+" · нет измерений")
            return
        point = min(points, key=lambda p: abs(p["seconds"]-seconds))
        if abs(point["seconds"]-seconds) > 1.0:
            self.hover_label.configure(text=self._clock(seconds)+" · нет измерений")
            return
        speed = (f'{point["speed"]} км/ч' if point["speed"] is not None
                 else "скорость —")
        self.hover_label.configure(text=f"{self._clock(point['seconds'])} · {speed}")

    def _leave(self, _event):
        self.canvas.delete("hover")
        self.hover_label.configure(
            text="Подтверждённые данные · игровое время")

    def _cursor(self):
        c = self.canvas
        c.delete("playhead")
        if not self._model or self._width < 180:
            return
        x = self._x(self._seconds)
        c.create_line(x, 6, x, 242, fill=PALETTE["text"],
                      width=1.5, tags="playhead")
        c.create_polygon(x-5, 4, x+5, 4, x, 11,
                         fill=PALETTE["text"], outline="", tags="playhead")
