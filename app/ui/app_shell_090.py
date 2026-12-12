"""Opt-in ARE 0.9 Tk shell: navigation, responsive content and renderer factories.

This module DOES NOT create a Tk root, start a mainloop, read telemetry or
alter existing 0.8.4 widgets. Host application owns the Tk root and lifecycle.
Panel renderers are registered explicitly and always called on Tk main thread.
"""
import tkinter as tk

from ui.design_system import PALETTE, RESPONSIVE, TYPE_SCALE, BRAND
from ui.layout_contract import SECTIONS


class AppShell090(tk.Frame):
    """Reusable layout shell; no data fetching, replay, or hidden background work."""

    def __init__(self, master, version="0.9.0-dev", sections=SECTIONS):
        super().__init__(master, bg=PALETTE["canvas"])
        self.version = str(version)
        self.sections = tuple(sections)
        keys = [key for key, _ in self.sections]
        if len(set(keys)) != len(keys) or not keys:
            raise ValueError("Разделы интерфейса должны быть уникальными")
        self.renderers = {}
        self.current_section = None
        self.columns = 1
        self._nav_buttons = {}

        self.sidebar = tk.Frame(self, bg=PALETTE["sidebar"],
                                width=RESPONSIVE.sidebar_width)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand = tk.Frame(self.sidebar, bg=PALETTE["sidebar"])
        brand.pack(fill="x", padx=20, pady=(22, 24))
        tk.Label(brand, text=BRAND["mark"], bg=PALETTE["sidebar"],
                 fg=PALETTE["text"], anchor="w",
                 font=("Segoe UI", 23, "bold")).pack(fill="x")
        tk.Label(brand, text="AI RACE ENGINEER", bg=PALETTE["sidebar"],
                 fg=PALETTE["muted"], anchor="w",
                 font=("Segoe UI", 9)).pack(fill="x")

        for key, title in self.sections:
            button = tk.Button(self.sidebar, text=title,
                               command=lambda k=key: self.select(k),
                               bg=PALETTE["sidebar"], fg=PALETTE["muted"],
                               activebackground=PALETTE["surface"],
                               activeforeground=PALETTE["text"],
                               anchor="w", padx=19, pady=9,
                               borderwidth=0, relief="flat",
                               highlightthickness=0, takefocus=1,
                               font=("Segoe UI", TYPE_SCALE["body"]))
            button.pack(fill="x", padx=9, pady=1)
            button.bind("<Return>", lambda e, k=key: self.select(k))
            self._nav_buttons[key] = button

        self.main_area = tk.Frame(self, bg=PALETTE["canvas"])
        self.main_area.pack(side="left", fill="both", expand=True)

        self.header = tk.Frame(self.main_area, bg=PALETTE["canvas"])
        self.header.pack(fill="x", padx=24, pady=(18, 12))
        self.heading = tk.Label(self.header, text="", bg=PALETTE["canvas"],
                                fg=PALETTE["text"], anchor="w",
                                font=("Segoe UI", TYPE_SCALE["title"], "bold"))
        self.heading.pack(side="left", fill="x", expand=True)
        self.version_label = tk.Label(
            self.header, text=self.version, bg=PALETTE["canvas"],
            fg=PALETTE["muted"], font=("Segoe UI", TYPE_SCALE["caption"]))
        self.version_label.pack(side="right")

        self.rule = tk.Frame(self.main_area, bg=PALETTE["divider"], height=1)
        self.rule.pack(fill="x", padx=24)

        self.content = tk.Frame(self.main_area, bg=PALETTE["canvas"])
        self.content.pack(fill="both", expand=True, padx=24, pady=18)

        self.footer = tk.Label(self.main_area,
                               text="Локальные данные · Источник не подключён",
                               bg=PALETTE["canvas"], fg=PALETTE["muted"],
                               anchor="w", font=("Segoe UI", TYPE_SCALE["caption"]))
        self.footer.pack(fill="x", padx=24, pady=(0, 14))

        self.main_area.bind("<Configure>", self._on_main_resize)
        self.select(self.sections[0][0])

    def register_screen(self, section, factory):
        """Install a new screen without editing the central shell."""
        if section not in self._nav_buttons:
            raise ValueError("Раздел не зарегистрирован")
        if not callable(factory):
            raise TypeError("Фабрика экрана должна быть вызываемой")
        self.renderers[section] = factory
        if self.current_section == section:
            self.select(section)

    def unregister_screen(self, section):
        """Drop a screen factory and its retained model on profile change.

        If visible, rebuild its neutral empty state immediately, ensuring
        the previous pilot's Replay data is no longer shown.
        """
        if section not in self._nav_buttons:
            raise ValueError("Раздел не зарегистрирован")
        self.renderers.pop(section, None)
        if self.current_section == section:
            self.select(section)

    def select(self, section):
        """Switch panels; no synthetic chart data or premature feature states."""
        if section not in self._nav_buttons:
            raise ValueError("Неизвестный раздел")
        self.current_section = section
        self.heading.configure(text=dict(self.sections)[section])
        for key, button in self._nav_buttons.items():
            active = key == section
            button.configure(bg=PALETTE["surface"] if active else PALETTE["sidebar"],
                             fg=PALETTE["text"] if active else PALETTE["muted"])

        for child in tuple(self.content.winfo_children()):
            child.destroy()
        factory = self.renderers.get(section)
        if factory is None:
            tk.Label(self.content,
                     text="Раздел будет доступен после внедрения и проверки.",
                     bg=PALETTE["canvas"], fg=PALETTE["muted"],
                     font=("Segoe UI", TYPE_SCALE["body"]),
                     anchor="nw", justify="left").pack(fill="x")
            return

        widget = factory(self.content)
        if widget is not None:
            if not isinstance(widget, tk.Widget) or widget.master is not self.content:
                raise TypeError("Фабрика должна вернуть виджет в области контента")
            if not widget.winfo_manager():
                widget.pack(fill="both", expand=True)

    def set_source_status(self, message):
        """Host passes verified source state, not inferred LIVE claims."""
        if not isinstance(message, str) or len(message) > 160:
            raise ValueError("Некорректный статус источника")
        self.footer.configure(text=message)

    def _on_main_resize(self, event):
        if event.widget is self.main_area and event.width > 0:
            self.columns = RESPONSIVE.columns(event.width)
