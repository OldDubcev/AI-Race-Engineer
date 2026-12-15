"""Scalable, source-agnostic 0.9 Race Control car schematic.

This is a native Tk interim vector fallback for the approved photoreal car
asset. Only the four validated telemetry corners enter the drawing; unknown
values stay unknown. No user Data, socket, network or filesystem operations.
"""
import tkinter as tk

from ui.design_system import PALETTE
from ui.assets_090 import asset_file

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
        self.focused_wheel = None
        self.on_selection = None
        self._hit_regions = {}
        self._wheel_regions = {}
        self._car_asset = None
        self._car_photo = None
        self._photo_size = None
        self._hud_asset = None
        self._hud_photo = None
        self._hud_size = None
        self._resize_after = None
        self._preview_after = None
        self._load_car_asset()
        # Tk fires <Configure> for every pixel of a native window drag.
        # Rendering a full RGBA car/HUD at each pixel blocks the Tk event
        # loop and makes the window frame itself stutter on Windows.
        self.bind("<Configure>", self._queue_resize)
        self.bind("<Destroy>", self._cancel_resize)
        self.bind("<Button-1>", self._click_wheel)

    RESIZE_SETTLE_MS = 150
    RESIZE_PREVIEW_MS = 45

    def _queue_resize(self, _event=None):
        """At most one cheap drag preview per frame plus a final sharp render.

        Configure storms only update the deadline; the fast preview is throttled
        rather than repeatedly postponed, so the car follows the window.
        """
        if self._preview_after is None:
            self._preview_after = self.after(self.RESIZE_PREVIEW_MS,
                                             self._flush_preview)
        if self._resize_after is not None:
            self.after_cancel(self._resize_after)
        self._resize_after = self.after(self.RESIZE_SETTLE_MS, self._flush_resize)

    def _flush_preview(self):
        self._preview_after = None
        if self._resize_after is not None:
            self._draw(preview=True)

    def _flush_resize(self):
        self._resize_after = None
        if self._preview_after is not None:
            self.after_cancel(self._preview_after)
            self._preview_after = None
        self._draw()

    def _cancel_resize(self, event=None):
        # A child widget's destroy event must not cancel the parent Canvas.
        if event is not None and event.widget is not self:
            return
        for attribute in ("_resize_after", "_preview_after"):
            timer = getattr(self, attribute)
            if timer is not None:
                try:
                    self.after_cancel(timer)
                except tk.TclError:
                    pass
                setattr(self, attribute, None)

    def _load_car_asset(self):
        """Load bundled PNG layers, without any user/network path probing."""
        try:
            from PIL import Image
        except ImportError:
            return
        for kind, attribute in (("race_car_top", "_car_asset"),
                                ("race_hud", "_hud_asset")):
            try:
                with Image.open(asset_file(kind)) as source:
                    if not 1 <= source.width <= 4096 or not 1 <= source.height <= 4096:
                        continue
                    rgba = source.convert("RGBA")
                    # ImageGen textures may have very asymmetrical transparent
                    # margins. Trim them ONCE, not during every resize. This
                    # keeps the visible artwork centered and makes car scale
                    # proportional to the viewport rather than empty pixels.
                    alpha = rgba.getchannel("A")
                    bbox = alpha.point(lambda a: 255 if a > 24 else 0).getbbox()
                    if bbox:
                        pad = max(4, int(min(bbox[2]-bbox[0], bbox[3]-bbox[1])*0.035))
                        bounds = (max(0, bbox[0]-pad), max(0, bbox[1]-pad),
                                  min(rgba.width, bbox[2]+pad),
                                  min(rgba.height, bbox[3]+pad))
                        rgba = rgba.crop(bounds)
                    setattr(self, attribute, rgba)
            except (FileNotFoundError, OSError, ValueError):
                continue

    def _place_hud_asset(self, x, y, scale, *, preview=False):
        """Always behind the car; never contains or obscures telemetry text."""
        if self._hud_asset is None:
            return False
        from PIL import Image, ImageTk
        side = max(1, int(625 * scale))
        # Never stretch a cropped non-square HUD; preserve aspect ratio.
        target = (max(1, int(side * self._hud_asset.width
                             / max(self._hud_asset.width, self._hud_asset.height))),
                  max(1, int(side * self._hud_asset.height
                             / max(self._hud_asset.width, self._hud_asset.height))))
        if preview:
            target = tuple(max(1, (n + 8) // 16 * 16) for n in target)
        key = (target, bool(preview))
        if key != self._hud_size:
            quality = Image.Resampling.BILINEAR if preview else Image.Resampling.LANCZOS
            resampled = self._hud_asset.resize(target, quality)
            self._hud_photo = ImageTk.PhotoImage(resampled, master=self)
            self._hud_size = key
        self.create_image(x, y, image=self._hud_photo, anchor="center")
        return True

    def _place_car_asset(self, x, y, scale, *, preview=False):
        """Reuse the resized photo at every telemetry tick."""
        if self._car_asset is None:
            return False
        from PIL import Image, ImageTk
        target_h = max(1, int(620 * scale))
        target_w = max(1, int(target_h * self._car_asset.width
                             / self._car_asset.height))
        size = target_w, target_h
        if preview:
            size = tuple(max(1, (n + 8) // 16 * 16) for n in size)
        key = (size, bool(preview))
        if key != self._photo_size:
            quality = Image.Resampling.BILINEAR if preview else Image.Resampling.LANCZOS
            scaled = self._car_asset.resize(size, quality)
            self._car_photo = ImageTk.PhotoImage(scaled, master=self)
            self._photo_size = key
        self.create_image(x, y, image=self._car_photo, anchor="center")
        return True

    def render(self, car):
        new_car = dict(car) if isinstance(car, dict) else {}
        if new_car != self.car:
            self.car = new_car
            # Keep the latest telemetry while the user is resizing. Do not
            # rebuild the image at each incoming UDP update mid-drag.
            if self._resize_after is None:
                self._draw()

    def _click_wheel(self, event):
        # Do not merge by label: card and wheel share the same logical
        # label but have TWO independent clickable rectangles. A dict union
        # discards the card rectangle in favour of the wheel rectangle.
        for label, (left, top, right, bottom) in (
                *self._hit_regions.items(), *self._wheel_regions.items()):
            if left <= event.x <= right and top <= event.y <= bottom:
                self.select_wheel(label)
                if callable(self.on_selection):
                    self.on_selection(label)
                break

    def select_wheel(self, label):
        if label is not None and label not in dict(WHEELS):
            raise ValueError("Неизвестное колесо")
        if label != self.focused_wheel:
            self.focused_wheel = label
            if self._resize_after is None:
                self._draw()

    def _draw(self, *, preview=False):
        self.delete("all")
        # Replace hit-region maps instead of clearing them in place. GUI tests
        # and event consumers can hold a previous layout snapshot while a
        # click triggers a synchronous redraw.
        self._hit_regions = {}
        self._wheel_regions = {}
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

        self._place_hud_asset(x, y, scale, preview=preview)
        if not self._place_car_asset(x, y, scale, preview=preview):
            # Native vector fallback when external PNG isn't packaged.
            self._draw_vector_car(x, y, scale, poly, line, oval, label)
        # The four tire callouts are independent Canvas items. Their readouts
        # update without re-decoding or modifying any image data.
        self._draw_wheel_callouts(x, y, scale, line, oval, label)

    def _draw_vector_car(self, x, y, scale, poly, line, oval, label):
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
    def _draw_wheel_callouts(self, x, y, scale, line, oval, label):
        # Four independently interactive callouts; numeric fields remain live
        # and are never painted into any static illustration asset.
        for index, info in enumerate(wheel_fields(self.car)):
            col, row = index % 2, index // 2
            bx = -320 if col == 0 else 172
            by = -278 if row == 0 else 111
            active = info["label"] == self.focused_wheel
            def point(dx, dy):
                return x + dx*scale, y + dy*scale
            x0, y0 = point(bx, by)
            x1, y1 = point(bx + 148, by + 153)
            self.create_rectangle(x0, y0, x1, y1,
                                  fill="#102532" if active else "#13202d",
                                  outline=CYAN if active else "#386b82",
                                  width=2 if active else 1)
            self._hit_regions[info["label"]] = (x0, y0, x1, y1)
            label(bx+9, by+17, info["label"], size=12,
                  color=CYAN, bold=True, anchor="w")
            label(bx+9, by+43, 
                  f'{info["compound"] or "—"} · {text_value(info["age"], places=0)} кр.',
                  size=10, anchor="w")
            label(bx+9, by+68,
                  f'Износ: {text_value(info["wear"], suffix="%")}',
                  size=10, anchor="w")
            # Linear wear track, with a disabled state if no packet is known.
            track_left, track_top = point(bx+9, by+82)
            track_right, track_bottom = point(bx+138, by+88)
            self.create_rectangle(track_left, track_top,
                                  track_right, track_bottom, fill="#304658",
                                  outline="")
            wear = info["wear"]
            if type(wear) in (int, float) and 0 <= wear <= 100:
                self.create_rectangle(track_left, track_top,
                                      track_left+(track_right-track_left)*(wear/100),
                                      track_bottom, fill=CYAN, outline="")
            label(bx+9, by+111,
                  f'Поверхность: {text_value(info["surface"], places=0, suffix="°C")}',
                  size=9, anchor="w")
            label(bx+9, by+135,
                  f'Внутри: {text_value(info["inner"], places=0, suffix="°C")}',
                  size=9, anchor="w")
            wheel_y = -151 if row == 0 else 190
            wheel_x = -151 if col == 0 else 151
            edge_x = bx+148 if col == 0 else bx
            edge_y = by+76
            line((edge_x, edge_y, wheel_x, wheel_y),
                 fill=CYAN if active else "#39aaca", width=2 if active else 1)
            oval(wheel_x, wheel_y, 4 if active else 3,
                 4 if active else 3, fill=CYAN, outline="")
            # Clickable tire area on the car graphic as well as the callout.
            cx, cy = point(wheel_x, wheel_y)
            self._wheel_regions[info["label"]] = (
                cx - 35*scale, cy - 68*scale,
                cx + 35*scale, cy + 68*scale)
