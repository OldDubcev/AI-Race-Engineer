"""Original ARE Precision Monogram for source-run Tk and Windows taskbar.

Pure Tk vector drawing; window icon is built in memory. No external fonts,
network, writes to Data/, import-time Tk root or release binary modification.
The shipped EXE's embedded icon remains a separate packaging acceptance gate.
"""
import tkinter as tk

from ui.design_system import PALETTE

# Shared vector silhouette for the header, sidebar, and small in-memory icon.
# A / R / E are recognizable at compact sizes, without neon or glow.
PARTS = (
    ("accent", ((28,352),(117,145),(167,145),(243,352),(194,352),(142,213),(80,352))),
    ("text", ((103,303),(181,303),(166,265),(119,265))),
    ("text", ((238,145),(285,145),(285,352),(238,352))),
    ("text", ((279,145),(329,145),(373,160),(390,201),(386,234),(352,259),
              (286,261),(286,220),(326,220),(341,202),(326,186),(279,186))),
    ("text", ((310,252),(358,252),(411,352),(356,352))),
    ("text", ((403,145),(447,145),(447,352),(403,352))),
    ("text", ((403,145),(492,145),(492,185),(403,185))),
    ("text", ((403,225),(474,225),(474,264),(403,264))),
    ("text", ((403,312),(492,312),(492,352),(403,352))),
)


def draw_mark(canvas, width=118, height=48):
    """Render the same original silhouette at any Tk logical size."""
    canvas.configure(width=width, height=height, highlightthickness=0, borderwidth=0)
    for name, vertices in PARTS:
        coords = []
        for x, y in vertices:
            coords.extend((6 + x * (width - 12) / 512,
                           3 + (y - 125) * (height - 6) / 260))
        canvas.create_polygon(*coords, fill=PALETTE["accent"] if name == "accent"
                              else PALETTE["text"], outline="", smooth=False)


def install_window_icon(window):
    """Assign a real, reproducible ARE icon to a Tk window, including on Windows.

    This call belongs to the top-level Tk host; the image reference must be
    retained. On Windows the binary EXE icon is distinct and remains gated by
    the PyInstaller build pipeline.
    """
    image = tk.PhotoImage(master=window, width=48, height=48)
    image.put(PALETTE["sidebar"], to=(0, 0, 48, 48))
    # Scan-convert the same vector without PIL or font dependencies.
    def inside(px, py, vertices):
        value = False
        previous = vertices[-1]
        for point in vertices:
            if (point[1] > py) != (previous[1] > py):
                cross = (point[0] + (previous[0] - point[0])
                         * (py - point[1]) / (previous[1] - point[1]))
                if px < cross:
                    value = not value
            previous = point
        return value

    for y in range(48):
        colors = []
        for x in range(48):
            model_x = (x - 3) * 512 / 42
            model_y = 125 + (y - 11) * 260 / 26
            color = PALETTE["sidebar"]
            for name, points in PARTS:
                if inside(model_x, model_y, points):
                    color = PALETTE["accent"] if name == "accent" else PALETTE["text"]
            colors.append(color)
        image.put("{" + " ".join(colors) + "}", to=(0, y))
    window.iconphoto(True, image)
    window._are_icon_090 = image
    return image
