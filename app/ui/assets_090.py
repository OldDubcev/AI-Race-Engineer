"""ARE 0.9 external graphical assets — immutable PNG files, no Canvas drawing.

The asset files are versioned in assets/ and resolved for source-run,
installed onedir, and PyInstaller onefile (_MEIPASS) locations. No network,
filesystem writes, profile reads or generated graphics at GUI runtime.
"""
from pathlib import Path
import sys
import tkinter as tk

_NAMES = {
    "logo": "branding/are-logo.png",
    "race_car_top": "race_control/car-top.png",
    "race_hud": "race_control/hud-radar.png",
    "window": "branding/are-window-icon.png",
    "overview": "icons/overview.png",
    "pace": "icons/pace.png",
    "compare": "icons/compare.png",
    "debrief": "icons/debrief.png",
    "tyres": "icons/tyres.png",
    "replay": "icons/replay.png",
    "replay_controls": "replay/controls-atlas-48.png",
    "profiles": "icons/profiles.png",
}


def asset_file(name):
    """Locate a bundled, versioned PNG; never read unknown user paths."""
    if name not in _NAMES:
        raise ValueError("Неизвестный графический ресурс")
    subpath = Path(_NAMES[name])
    # __file__: app/ui/assets_090.py -> project root = parents[2].
    roots = [Path(__file__).resolve().parents[2]]
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        roots.insert(0, Path(frozen_root))
    if getattr(sys, "frozen", False):
        roots.append(Path(sys.executable).resolve().parent)
    for root in roots:
        candidate = root / "assets" / subpath
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Графический ресурс ARE не найден: {name}")


def image(master, name, *, subsample=1):
    """Load a native Tk PNG, optionally downsample integer high-DPI source."""
    if type(subsample) is not int or subsample < 1:
        raise ValueError("Недопустимый масштаб PNG")
    photo = tk.PhotoImage(master=master, file=str(asset_file(name)))
    return photo.subsample(subsample) if subsample > 1 else photo


def install_window_icon(window):
    """Assign the same branded PNG to running Tk window, retaining reference.

    The EXE's embedded Explorer icon is a separate Windows packaging artifact.
    """
    img = image(window, "window")
    window.iconphoto(True, img)
    window._are_icon_090 = img
    return img
