"""Opt-in ARE 0.9 dashboard widget for measured Replay lap trends.

The host supplies a completed, read-only overview model from a worker.
This renderer does not load archives, call build_overview, fetch network data,
start threads, or make up placeholders resembling real telemetry.
"""
import tkinter as tk
from ui.design_system import PALETTE, TYPE_SCALE
from ui.dashboard_090 import RaceDashboard090
from ui.overview_presentation_090 import build_chart_geometry, read_overview


class ReplayOverview090(tk.Frame):
    def __init__(self, master, model=None):
        super().__init__(master, bg=PALETTE["canvas"])
        self._prepared = read_overview(model)
        self._build()

    def _build(self):
        state = self._prepared
        if state["status"] != "ready":
            tk.Label(self, text=state["message"],
                     bg=PALETTE["canvas"], fg=PALETTE["muted"],
                     anchor="w", justify="left",
                     font=("Segoe UI", TYPE_SCALE["body"])).pack(fill="x", pady=12)
            return

        top = tk.Frame(self, bg=PALETTE["surface"])
        top.pack(fill="x", pady=(0, 14))
        tk.Label(top, text="ТЕМП ПО КРУГАМ", bg=PALETTE["surface"],
                 fg=PALETTE["muted"], anchor="w",
                 font=("Segoe UI", TYPE_SCALE["caption"], "bold")).pack(
                     fill="x", padx=18, pady=(15, 6))
        row = tk.Frame(top, bg=PALETTE["surface"])
        row.pack(fill="x", padx=18, pady=(0, 16))
        tk.Label(row, text=state["best"], bg=PALETTE["surface"],
                 fg=PALETTE["text"],
                 font=("Segoe UI", TYPE_SCALE["title"], "bold")).pack(side="left")
        tk.Label(row, text=f"  лучший круг · {state['count']} измерено",
                 bg=PALETTE["surface"], fg=PALETTE["muted"],
                 font=("Segoe UI", TYPE_SCALE["body"])).pack(side="left")

        tk.Label(self, text="Время круга · меньше — быстрее",
                 bg=PALETTE["canvas"], fg=PALETTE["muted"],
                 anchor="w", font=("Segoe UI", TYPE_SCALE["label"])).pack(
                     fill="x", pady=(0, 7))
        self.canvas = tk.Canvas(self, bg=PALETTE["surface"],
                                highlightthickness=0, bd=0,
                                height=245)
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", self._redraw_chart)

        tk.Label(self, text="Линии соединяют только последовательные измеренные круги. "
                            "Неизвестные и отменённые круги не дорисовываются.",
                 bg=PALETTE["canvas"], fg=PALETTE["muted"],
                 justify="left", anchor="w",
                 wraplength=640, font=("Segoe UI", TYPE_SCALE["caption"])).pack(
                     fill="x", pady=(9, 14))
        if state["comparison"] is not None:
            comp = tk.Frame(self, bg=PALETTE["surface"])
            comp.pack(fill="x")
            tk.Label(comp, text="СРАВНЕНИЕ ЗАВЕРШЁННЫХ КРУГОВ",
                     bg=PALETTE["surface"], fg=PALETTE["muted"],
                     anchor="w", font=("Segoe UI", TYPE_SCALE["caption"], "bold")).pack(
                         fill="x", padx=18, pady=(15, 5))
            tk.Label(comp, text=state["comparison"],
                     bg=PALETTE["surface"], fg=PALETTE["text"],
                     anchor="w", font=("Segoe UI", TYPE_SCALE["body"])).pack(
                         fill="x", padx=18, pady=(0, 16))
        tk.Label(self, text=state["source_label"], bg=PALETTE["canvas"],
                 fg=PALETTE["muted"], anchor="w",
                 font=("Segoe UI", TYPE_SCALE["caption"])).pack(fill="x", pady=10)

    def _redraw_chart(self, event):
        if event.widget is not self.canvas:
            return
        width = max(60, int(event.width))
        height = max(60, int(event.height))
        # The bounded geometry model is regenerated for the actual visible
        # canvas width; do not infer a fixed window resolution.
        source_points = self._prepared["chart"]["points"]
        geometry = build_chart_geometry(source_points, width=width,
                                        height=height, padding=22)
        self.canvas.delete("all")
        for coords in geometry["segments"]:
            flattened = [coordinate for point in coords for coordinate in point]
            self.canvas.create_line(*flattened, fill=PALETTE["accent"],
                                    width=2, smooth=False)
        for point in geometry["points"]:
            x, y = point["x"], point["y"]
            self.canvas.create_oval(x - 2.5, y - 2.5, x + 2.5, y + 2.5,
                                    fill=PALETTE["accent"], outline="")


def register_replay_overview(shell, model):
    """Explicit opt-in; registration never reads files or starts work."""
    if read_overview(model)["status"] != "ready":
        raise ValueError("Нет подтверждённой Replay-аналитики для подключения")
    shell.register_screen("overview", lambda parent: RaceDashboard090(parent, model))
