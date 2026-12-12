"""Scalable, source-agnostic 0.9 Race Control car schematic.

This is a native Tk interim vector fallback for the approved photoreal car
asset. Only the four validated telemetry corners enter the drawing; unknown
values stay unknown. No user Data, socket, network or filesystem operations.
"""
import tkinter as tk

from ui.design_system import PALETTE

BG = "#101c29"
CYAN = PALETTE["accent"]
BORDER = PALETTE["divider"]
FG = PALETTE["text"]
MUTED = PALETTE["muted"]

# F1 packets use rear-left, rear-right, front-left, front-right order.
# Visual order follows the on-screen labels instead of packet array order.
WHEELS = (("ПЛ", 2), ("ПП", 3), ("ЗЛ", 0), ("ЗП", 1))


def wheel_fields(car):
    """Provide front/rear view order; malformed data cannot be indexed."""
    result = []
    for label, packet_index in WHEELS:
        def at(field):
            values = car.get(field)
            return (values[packet_index]
                    if isinstance(values, (tuple, list)) and len(values) == 4
                    else None)
        result.append(dict(
            label=label, wear=at("wear"), surface=at("surface"),
            inner=at("inner"), compound=car.get("compound"),
            age=car.get("age")))
    return tuple(result)


def text_value(value, *, places=1, suffix=""):
    if value is None:
        return "—"
    if type(value) not in (int, float):
        return "—"
    return f"{value:.{places}f}{suffix}" if isinstance(value, float) else f"{value}{suffix}"


class CarSchematic090(tk.Canvas):
    """Responsive engineered car visualization; renders at <= host 4 Hz."""

    def __init__(self, master):
        super().__init__(master, bg=BG, bd=0, highlightthickness=1,
                         highlightbackground=BORDER)
        self.car = {}
        self.bind("<Configure>", lambda _: self._draw())

    def render(self, car):
        new_car = dict(car) if isinstance(car, dict) else {}
        if new_car != self.car:
            self.car = new_car
            self._draw()

    def _draw(self):
        self.delete("all")
        width, height = self.winfo_width(), self.winfo_height()
        if width < 280 or height < 300:
            return
        x, y = width / 2, height / 2
        scale = min(height / 700, width / 690)
        def poly(coords, **kw):
            self.create_polygon(*(v * scale + (x if i % 2 == 0 else y)
                                  for i, v in enumerate(coords)), **kw)
        def line(coords, **kw):
            self.create_line(*(v * scale + (x if i % 2 == 0 else y)
                               for i, v in enumerate(coords)), **kw)
        def oval(dx, dy, rx, ry, **kw):
            self.create_oval(x + (dx-rx)*scale, y + (dy-ry)*scale,
                             x + (dx+rx)*scale, y + (dy+ry)*scale, **kw)
        def label(dx, dy, value, size=10, color=FG, bold=False, anchor="center"):
            self.create_text(x + dx*scale, y + dy*scale, text=value, fill=color,
                             anchor=anchor,
                             font=("Segoe UI", max(8, int(size * scale)),
                                   "bold" if bold else "normal"))
        # Reticle geometry stays behind the car, never hides the data.
        for r in (160, 205, 244):
            oval(0, 0, r, r, outline="#1c4051", width=1)
        line((-250, 0, 250, 0), fill="#1c4051")
        line((0, -320, 0, 320), fill="#1c4051")
        for i in range(-4, 5):
            n = i * 44
            line((n, -244, n, -238), fill="#2a6175")
            line((n, 238, n, 244), fill="#2a6175")

        # Rear aerodynamic structure and floor.
        poly((-90, 225, -98, 280, 98, 280, 90, 225),
             fill="#0b121d", outline=CYAN, width=2)
        poly((-76, -105, -112, 78, -70, 239, 70, 239, 112, 78, 76, -105),
             fill="#172535", outline="#375e75", width=2)
        poly((-70, -155, -95, 10, -70, 172, -32, 220, 32, 220,
              70, 172, 95, 10, 70, -155),
             fill="#26394a", outline="#62b8db", width=2)
        # Wing, nose, front carbon suspension and thin cyan surfaces.
        poly((-115, -280, -115, -244, 115, -244, 115, -280),
             fill="#091019", outline=CYAN, width=2)
        poly((-21, -267, -13, -35, -28, 62, 28, 62, 13, -35, 21, -267),
             fill="#d2dde8", outline="#6ad0f2", width=2)
        poly((-17, -210, -30, -94, -13, -75, 13, -75, 30, -94, 17, -210),
             fill="#eff3f9", outline="#4faac6")
        poly((-17, 90, -29, 222, 29, 222, 17, 90),
             fill="#e1e9f4", outline="#5cbbdb")
        # Cockpit and halo.
        oval(0, -4, 33, 75, fill="#07111b", outline="#70d7f8", width=2)
        oval(0, 6, 16, 43, fill="#0d1b29", outline="#8cc6dd")
        line((-35, -38, -20, -75, 20, -75, 35, -38),
             fill="#dbe9f5", width=max(2,int(6*scale)), smooth=True)
        for side in (-1, 1):
            # Two independent wishbones at each axle.
            for yy in (-151, 190):
                line((side*17, yy-16, side*94, yy-38), fill="#8199a9", width=3)
                line((side*17, yy+16, side*94, yy+38), fill="#718a9f", width=3)
            # tyre dimensions match front/rear widths.
            for yy, half_h in ((-151, 61), (190, 65)):
                cx = side*126
                poly((cx-29, yy-half_h, cx+29, yy-half_h,
                      cx+29, yy+half_h, cx-29, yy+half_h),
                     fill="#090d13", outline="#738b9f", width=1)
                line((cx+side*24, yy-half_h+3, cx+side*24, yy+half_h-3),
                     fill="#f3c84a", width=3)
                for d in (-17, 0, 17):
                    line((cx+d, yy-half_h+8, cx+d, yy+half_h-8),
                         fill="#192530", width=1)
        label(0, -204, "ARE", size=15, color="#126782", bold=True)
        label(0, 253, "ARE", size=17, color=CYAN, bold=True)
        # Wheel data are true readouts, anchored in the four corners.
        for index, info in enumerate(wheel_fields(self.car)):
            col, row = index % 2, index // 2
            bx = -315 if col == 0 else 186
            by = -267 if row == 0 else 125
            label(bx, by, info["label"], size=12, color=CYAN, bold=True, anchor="w")
            label(bx, by+25,
                  f'{info["compound"] or "—"} · {text_value(info["age"], places=0)} кр.',
                  size=10, anchor="w")
            label(bx, by+48,
                  f'Износ {text_value(info["wear"], suffix="%")}',
                  size=10, anchor="w")
            label(bx, by+70,
                  f'T пов. {text_value(info["surface"], places=0, suffix="°C")}',
                  size=10, anchor="w")
            label(bx, by+92,
                  f'T внутр. {text_value(info["inner"], places=0, suffix="°C")}',
                  size=10, anchor="w")
            wheel_y = -151 if row == 0 else 190
            wheel_x = -151 if col == 0 else 151
            edge_x = bx+170 if col == 0 else bx-14
            edge_y = by+60
            line((edge_x, edge_y, wheel_x, wheel_y),
                 fill="#39aaca", width=1)
            oval(wheel_x, wheel_y, 3, 3, fill=CYAN, outline="")
