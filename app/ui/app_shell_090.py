"""Opt-in ARE 0.9 Tk AppShell matching the user-approved dashboard composition.

No Tk root is created on import. The host owns the root and Replay lifecycle.
Default Overview shows honest unavailable cards; real Replay view models are
opt-in via register_screen(). Legacy production ARE 0.8.4 remains untouched.
"""
import tkinter as tk

from ui.brand_mark_090 import draw_mark, install_window_icon
from ui.dashboard_090 import RaceDashboard090
from ui.design_system import PALETTE, RESPONSIVE, TYPE_SCALE
from ui.layout_contract import SECTIONS

# Exactly the seven sections visible in the approved concept. Extra registry
# sections remain available through explicit injection without cluttering v0.9.
APPROVED_NAV = ("overview", "pace", "compare", "debrief",
                "tyres", "replay", "profiles")
NAV_SYMBOLS = {
    "overview": "⌂", "peloton": "≋", "pace": "▥",
    "compare": "⇄", "debrief": "⚑", "tyres": "◎",
    "replay": "▷", "profiles": "♙", "diagnostics": "◇",
}


class AppShell090(tk.Frame):
    """Reusable layout shell with signed-off navy/graphite UI principles."""

    def __init__(self, master, version="0.9.0-dev", sections=None):
        super().__init__(master, bg=PALETTE["canvas"])
        self.version = str(version)
        self.sections = tuple(sections) if sections is not None else tuple(
            (key, title) for key, title in SECTIONS if key in APPROVED_NAV)
        keys = [key for key, _ in self.sections]
        if len(set(keys)) != len(keys) or not keys:
            raise ValueError("Разделы интерфейса должны быть уникальными")
        self.renderers = {}
        self.current_section = None
        self.columns = 1
        self._nav_buttons = {}

        # One consistent real monogram in the application titlebar and
        # product header; the frozen EXE embedded icon has a separate gate.
        install_window_icon(self.winfo_toplevel())
        self.topbar = tk.Frame(self, bg=PALETTE["sidebar"], height=73)
        self.topbar.pack(fill="x")
        self.topbar.pack_propagate(False)
        brand = tk.Canvas(self.topbar, width=120, height=48,
                          bg=PALETTE["sidebar"], highlightthickness=0, bd=0)
        brand.pack(side="left", padx=(23, 10), pady=10)
        draw_mark(brand, 120, 48)
        tk.Frame(self.topbar, bg=PALETTE["divider"], width=1).pack(
            side="left", fill="y", pady=17, padx=(0, 20))
        tk.Label(self.topbar, text="AI RACE ENGINEER", fg=PALETTE["text"],
                 bg=PALETTE["sidebar"], font=("Segoe UI", 16, "bold")).pack(side="left")
        tk.Label(self.topbar, text=self.version, fg=PALETTE["muted"],
                 bg=PALETTE["sidebar"], font=("Segoe UI", 10)).pack(
                     side="left", padx=(16, 0), pady=(4, 0))
        self.top_status = tk.Label(
            self.topbar, text="Источник не подключён",
            fg=PALETTE["muted"], bg=PALETTE["surface"],
            font=("Segoe UI", 10), padx=15, pady=9)
        self.top_status.pack(side="right", padx=23)
        tk.Frame(self, bg=PALETTE["divider"], height=1).pack(fill="x")

        work = tk.Frame(self, bg=PALETTE["canvas"])
        work.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(work, bg=PALETTE["sidebar"],
                                width=RESPONSIVE.sidebar_width)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        tk.Frame(self.sidebar, bg=PALETTE["sidebar"], height=26).pack(fill="x")

        for key, title in self.sections:
            label = f"{NAV_SYMBOLS.get(key, '·')}    {title}"
            button = tk.Button(
                self.sidebar, text=label, command=lambda k=key: self.select(k),
                bg=PALETTE["sidebar"], fg=PALETTE["muted"],
                activebackground=PALETTE["surface_raised"],
                activeforeground=PALETTE["text"], anchor="w", padx=21,
                pady=11, borderwidth=0, relief="flat", highlightthickness=0,
                takefocus=1, font=("Segoe UI", TYPE_SCALE["body"]))
            button.pack(fill="x", pady=1)
            button.bind("<Return>", lambda e, k=key: self.select(k))
            self._nav_buttons[key] = button

        self.main_area = tk.Frame(work, bg=PALETTE["canvas"])
        self.main_area.pack(side="left", fill="both", expand=True)

        self.content = tk.Frame(self.main_area, bg=PALETTE["canvas"])
        self.content.pack(fill="both", expand=True, padx=16, pady=16)

        self.footer = tk.Label(
            self.main_area, text="Локальные данные · Источник не подключён",
            bg=PALETTE["canvas"], fg=PALETTE["muted"], anchor="w",
            font=("Segoe UI", TYPE_SCALE["caption"]))
        self.footer.pack(fill="x", padx=16, pady=(0, 8))
        self.main_area.bind("<Configure>", self._on_main_resize)
        self.select(self.sections[0][0])

    def register_screen(self, section, factory):
        """Install a new screen without changing the shell or navigation."""
        if section not in self._nav_buttons:
            raise ValueError("Раздел не зарегистрирован")
        if not callable(factory):
            raise TypeError("Фабрика экрана должна быть вызываемой")
        self.renderers[section] = factory
        if self.current_section == section:
            self.select(section)

    def unregister_screen(self, section):
        """Immediately discard retained Replay data on profile or race change."""
        if section not in self._nav_buttons:
            raise ValueError("Раздел не зарегистрирован")
        self.renderers.pop(section, None)
        if self.current_section == section:
            self.select(section)

    def select(self, section):
        if section not in self._nav_buttons:
            raise ValueError("Неизвестный раздел")
        self.current_section = section
        for key, button in self._nav_buttons.items():
            active = key == section
            button.configure(
                bg=PALETTE["surface_raised"] if active else PALETTE["sidebar"],
                fg=PALETTE["text"] if active else PALETTE["muted"],
                font=("Segoe UI", TYPE_SCALE["body"], "bold" if active else "normal"))
        for child in tuple(self.content.winfo_children()):
            child.destroy()
        factory = self.renderers.get(section)
        if factory is None and section == "overview":
            # Fully structured default layout, but not a single invented
            # speed, lap, PIT, track, pilot or competitor reading.
            factory = lambda parent: RaceDashboard090(parent)
        if factory is None:
            tk.Label(
                self.content, text=dict(self.sections)[section],
                bg=PALETTE["canvas"], fg=PALETTE["text"],
                font=("Segoe UI", TYPE_SCALE["title"], "bold"),
                anchor="w").pack(fill="x", pady=(8, 24))
            tk.Label(
                self.content,
                text="Раздел будет доступен после внедрения и проверки.",
                bg=PALETTE["canvas"], fg=PALETTE["muted"],
                font=("Segoe UI", TYPE_SCALE["body"]), anchor="nw",
                justify="left").pack(fill="x")
            return
        widget = factory(self.content)
        if widget is not None:
            if not isinstance(widget, tk.Widget) or widget.master is not self.content:
                raise TypeError("Фабрика должна вернуть виджет в области контента")
            if not widget.winfo_manager():
                widget.pack(fill="both", expand=True)

    def set_source_status(self, message):
        if not isinstance(message, str) or len(message) > 160:
            raise ValueError("Некорректный статус источника")
        self.footer.configure(text=message)
        self.top_status.configure(text=message)

    def _on_main_resize(self, event):
        if event.widget is self.main_area and event.width > 0:
            self.columns = RESPONSIVE.columns(event.width)
