"""Tiny monochrome navigation icons rendered by Tk, no OS glyph dependencies.

Use geometric vector strokes instead of Unicode icons whose appearance varies
across Windows fonts and DPI settings. No Canvas/image is created on import.
"""
import tkinter as tk

from ui.design_system import PALETTE


def draw_navigation_icon(canvas, key, *, active=False, size=22):
    """Draw a coherent 22-unit icon on a reusable Tk Canvas."""
    canvas.delete("all")
    ink = PALETTE["text"] if active else PALETTE["muted"]
    scale = size / 22.0

    def points(*coords):
        return [v * scale for v in coords]

    def line(*coords, **kwargs):
        canvas.create_line(*points(*coords), fill=ink, width=max(1.5, 1.65 * scale),
                           joinstyle="round", capstyle="round", **kwargs)

    def rectangle(x1, y1, x2, y2, **kwargs):
        canvas.create_rectangle(*points(x1, y1, x2, y2),
                                outline=ink, width=max(1.5, 1.5 * scale), **kwargs)

    if key == "overview":
        line(3, 10, 11, 3, 19, 10)
        line(5, 9, 5, 19, 17, 19, 17, 9)
    elif key == "pace":
        for x, top in ((5, 12), (11, 8), (17, 3)):
            line(x, 19, x, top)
    elif key == "compare":
        line(3, 7, 19, 7)
        line(15, 3, 19, 7, 15, 11)
        line(19, 16, 3, 16)
        line(7, 12, 3, 16, 7, 20)
    elif key == "debrief":
        line(5, 3, 5, 20)
        line(5, 4, 17, 4, 17, 14, 5, 14)
        line(8, 7, 11, 7, 11, 10, 14, 10)
    elif key == "tyres":
        canvas.create_oval(*points(3, 3, 19, 19), outline=ink, width=1.6 * scale)
        canvas.create_oval(*points(8, 8, 14, 14), outline=ink, width=1.6 * scale)
        line(11, 3, 11, 6)
        line(11, 16, 11, 19)
    elif key == "replay":
        line(6, 3, 6, 19, 19, 11, 6, 3)
    elif key == "profiles":
        canvas.create_oval(*points(7, 3, 15, 11), outline=ink, width=1.6 * scale)
        line(3, 20, 4, 16, 7, 13, 15, 13, 18, 16, 19, 20)
    else:
        rectangle(5, 5, 17, 17)


def navigation_icon(master, key, *, active=False, size=22):
    color = PALETTE["surface_raised"] if active else PALETTE["sidebar"]
    canvas = tk.Canvas(master, bg=color, width=size, height=size,
                       bd=0, highlightthickness=0, takefocus=0)
    draw_navigation_icon(canvas, key, active=active, size=size)
    return canvas
