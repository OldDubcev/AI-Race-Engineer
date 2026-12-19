"""Opt-in ARE 0.9 Race Control shell; matches approved desktop composition.

Presentation only. The Tk host owns root, Replay reading and profile lifecycle.
Contract methods are stable: register_screen, unregister_screen, select,
set_source_status, _on_main_resize. Production ARE 0.8.4 is untouched.
"""
import tkinter as tk

from ui.assets_090 import image, install_window_icon
from ui.dashboard_090 import RaceDashboard090
from ui.design_system import PALETTE, RESPONSIVE, TYPE_SCALE
from ui.layout_contract import SECTIONS
from ui.section_registry_090 import (Section090, SectionRegistry090,
                                     screen_factory, ICONS)

# LIVE RACE is first and has its own stable route. The Replay-enabled
# overview stays second; never overwrite it with an online screen.
# Standalone A/B lap comparison is intentionally absent.
APPROVED_NAV = ("live_race", "overview", "replay", "profiles")


class AppShell090(tk.Frame):
    """Reusable layout shell with explicit source status and modular screens."""

    def __init__(self, master, version="0.9.0-dev", sections=None):
        super().__init__(master, bg=PALETTE["canvas"])
        self.version = str(version)
        self.sections = tuple(sections) if sections is not None else tuple(
            (key, title) for key, title in SECTIONS if key in APPROVED_NAV)
        keys = [key for key, _ in self.sections]
        if len(set(keys)) != len(keys) or not keys:
            raise ValueError("Разделы интерфейса должны быть уникальными")
        self._section_registry = SectionRegistry090(
            Section090(key, title, icon=key if key in ICONS else "overview")
            for key, title in self.sections)
        self.renderers = {}
        self.current_section = None
        self.columns = 1
        self._nav_buttons = {}
        self._nav_rows = {}
        self._nav_icons = {}

        # Sets the icon of the *running Tk window*. Embedded Windows EXE and
        # shortcut icons still need their own packaging validation.
        install_window_icon(self.winfo_toplevel())

        self.topbar = tk.Frame(self, bg=PALETTE["sidebar"], height=72)
        self.topbar.pack(fill="x")
        self.topbar.pack_propagate(False)

        # Real external image, generated and committed as a PNG file.
        # Keep the PhotoImage alive for Tk's widget lifetime.
        self._logo_photo = image(self, "logo", subsample=2)
        brand = tk.Label(self.topbar, image=self._logo_photo,
                         bg=PALETTE["sidebar"], bd=0, highlightthickness=0)
        brand.pack(side="left", padx=(24, 18))
        tk.Frame(self.topbar, bg=PALETTE["divider"], width=1).pack(
            side="left", fill="y", pady=17, padx=(0, 22))
        tk.Label(self.topbar, text="AI RACE ENGINEER", fg=PALETTE["text"],
                 bg=PALETTE["sidebar"], font=("Segoe UI", 17, "bold")).pack(side="left")
        tk.Label(self.topbar, text=self.version, fg=PALETTE["muted"],
                 bg=PALETTE["sidebar"], font=("Segoe UI", 10)).pack(
                     side="left", padx=(20, 0), pady=(4, 0))

        # State is deliberately neutral. No fake live green indicator or
        # fictional session / lap counters before an actual provider exists.
        self.status_pill = tk.Frame(
            self.topbar, bg=PALETTE["surface"], highlightthickness=1,
            highlightbackground=PALETTE["divider"])
        self.status_pill.pack(side="right", padx=(0, 23), pady=16)
        self.status_dot = tk.Canvas(self.status_pill, width=14, height=14,
                                    bg=PALETTE["surface"], highlightthickness=0)
        self.status_dot.pack(side="left", padx=(13, 5))
        self.status_dot.create_oval(3, 3, 11, 11, fill=PALETTE["muted"], outline="")
        self.top_status = tk.Label(
            self.status_pill, text="Источник не подключён",
            fg=PALETTE["muted"], bg=PALETTE["surface"],
            font=("Segoe UI", 10), padx=4, pady=9)
        self.top_status.pack(side="left", padx=(0, 13))
        # Production-only legacy capabilities are mounted by the real
        # application host. The read-only UDP Preview deliberately has no
        # ProfileStore/feedback port, so it must not display dead buttons.
        self._production_actions = None
        self.identity_bar = None
        self.identity_text = None
        self.profile_button = None
        self.report_button = None
        self._top_divider = tk.Frame(self, bg=PALETTE["divider"], height=1)
        self._top_divider.pack(fill="x")

        work = tk.Frame(self, bg=PALETTE["canvas"])
        work.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(work, bg=PALETTE["sidebar"],
                                width=RESPONSIVE.sidebar_width)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        tk.Frame(self.sidebar, bg=PALETTE["sidebar"], height=32).pack(fill="x")
        for key, title in self.sections:
            self._mount_nav_section(key, title, key if key in ICONS else "overview")

        self.main_area = tk.Frame(work, bg=PALETTE["canvas"])
        self.main_area.pack(side="left", fill="both", expand=True)
        self.content = tk.Frame(self.main_area, bg=PALETTE["canvas"])
        self.content.pack(fill="both", expand=True, padx=16, pady=(17, 7))
        self.footer = tk.Label(
            self.main_area, text="Локальные данные · Источник не подключён",
            bg=PALETTE["canvas"], fg=PALETTE["muted"], anchor="w",
            font=("Segoe UI", TYPE_SCALE["caption"]))
        self.footer.pack(fill="x", padx=16, pady=(0, 7))
        self.main_area.bind("<Configure>", self._on_main_resize)
        # Native Tk image objects must be released on the Tk/UI thread,
        # not left for an unrelated SQLite worker's cyclic GC.
        self.bind("<Destroy>", self._cleanup_tk_images, add="+")
        self.select(self.sections[0][0])

    def install_production_actions(self, *, pilot, engineer,
                                   on_change_profile, on_report_bug):
        """Mount real v0.8.4-compatible commands supplied by the production host.

        This does NOT open ProfileStore, upload issues, or start LIVE on its
        own. An isolated Preview cannot pretend to support these actions.
        Calling twice is an error, preventing duplicate toolbar controls.
        """
        if self._production_actions is not None:
            raise RuntimeError("Production actions already installed")
        if not callable(on_change_profile) or not callable(on_report_bug):
            raise TypeError("Both production commands must be callable")
        if not isinstance(pilot, str) or not pilot.strip():
            raise ValueError("Missing pilot identity")
        if not isinstance(engineer, str) or not engineer.strip():
            raise ValueError("Missing engineer identity")
        self._production_actions = (on_change_profile, on_report_bug)
        ribbon = tk.Frame(self, bg=PALETTE["surface"], height=46)
        ribbon.pack(before=self._top_divider, fill="x")
        ribbon.pack_propagate(False)
        identity = tk.Label(
            ribbon, text=f"ПИЛОТ  {pilot}    /    ИНЖЕНЕР  {engineer}",
            bg=PALETTE["surface"], fg=PALETTE["text"],
            font=("Segoe UI", 10, "bold"), anchor="w")
        identity.pack(side="left", fill="x", expand=True, padx=20)
        report = tk.Button(
            ribbon, text="Сообщить об ошибке", command=on_report_bug,
            bg=PALETTE["surface_raised"], fg=PALETTE["text"],
            activebackground=PALETTE["accent_soft"],
            activeforeground=PALETTE["text"], relief="flat",
            font=("Segoe UI", 10, "bold"), padx=12)
        report.pack(side="right", padx=(4, 16), pady=7)
        switch = tk.Button(
            ribbon, text="Сменить профиль", command=on_change_profile,
            bg=PALETTE["surface_raised"], fg=PALETTE["text"],
            activebackground=PALETTE["accent_soft"],
            activeforeground=PALETTE["text"], relief="flat",
            font=("Segoe UI", 10, "bold"), padx=12)
        switch.pack(side="right", padx=4, pady=7)
        self.identity_bar = ribbon
        self.identity_text = identity
        self.profile_button = switch
        self.report_button = report

    def update_production_identity(self, *, pilot, engineer):
        """Only host-confirmed identity changes may update the ribbon."""
        if self._production_actions is None:
            raise RuntimeError("Production identity port not installed")
        if not isinstance(pilot, str) or not pilot.strip():
            raise ValueError("Missing pilot identity")
        if not isinstance(engineer, str) or not engineer.strip():
            raise ValueError("Missing engineer identity")
        self.identity_text.configure(
            text=f"ПИЛОТ  {pilot}    /    ИНЖЕНЕР  {engineer}")

    def _mount_nav_section(self, key, title, icon_name, *, before=None):
        row = tk.Frame(self.sidebar, bg=PALETTE["sidebar"], height=53)
        if before is None:
            row.pack(fill="x", pady=0)
        else:
            row.pack(fill="x", pady=0, before=before)
        row.pack_propagate(False)
        # Native Tk PhotoImage from versioned assets/icons/<key>.png.
        photo = image(self, icon_name, subsample=2)
        icon = tk.Label(row, image=photo, bg=PALETTE["sidebar"],
                        bd=0, highlightthickness=0)
        icon.image_ref = photo
        icon.pack(side="left", padx=(18, 12))
        button = tk.Button(
            row, text=title, command=lambda k=key: self.select(k),
            bg=PALETTE["sidebar"], fg=PALETTE["muted"],
            activebackground=PALETTE["surface_raised"],
            activeforeground=PALETTE["text"],
            anchor="w", padx=0, pady=0, borderwidth=0,
            relief="flat", highlightthickness=0, takefocus=1,
            font=("Segoe UI", TYPE_SCALE["body"]))
        button.pack(side="left", fill="both", expand=True)
        button.bind("<Return>", lambda e, k=key: self.select(k))
        row.bind("<Button-1>", lambda e, k=key: self.select(k))
        icon.bind("<Button-1>", lambda e, k=key: self.select(k))
        self._nav_buttons[key] = button
        self._nav_rows[key] = row
        self._nav_icons[key] = icon

    
    def add_section(self, spec, *, capabilities=(), position=None):
        """Register a new section without editing the central shell.

        The caller owns the feature's data source/lifecycle, supplies a
        separate Tk factory, and explicitly declares verified capabilities.
        A missing capability mounts a truthful placeholder, never fake data.
        """
        if not isinstance(spec, Section090):
            raise TypeError("Ожидается Section090")
        # Validate and prevent duplicate keys before changing any widgets.
        from ui.section_registry_090 import validate_section
        validate_section(spec)
        if spec.key in self._nav_buttons:
            raise ValueError("Раздел уже существует")
        if position is not None and (type(position) is not int
                                     or not 0 <= position <= len(self.sections)):
            raise ValueError("Недопустимая позиция раздела")
        target = len(self.sections) if position is None else position
        before = (self._nav_rows[self.sections[target][0]]
                  if target < len(self.sections) else None)
        self._section_registry.add(spec)
        self.sections = (self.sections[:target] + ((spec.key, spec.title),)
                         + self.sections[target:])
        self._mount_nav_section(spec.key, spec.title, spec.icon, before=before)
        factory = screen_factory(spec, capabilities)
        if factory is not None:
            self.renderers[spec.key] = factory
        return spec.key

    def register_screen(self, section, factory):
        """Install a new screen without changing the app shell."""
        if section not in self._nav_buttons:
            raise ValueError("Раздел не зарегистрирован")
        if not callable(factory):
            raise TypeError("Фабрика экрана должна быть вызываемой")
        self.renderers[section] = factory
        if self.current_section == section:
            self.select(section)

    def unregister_screen(self, section):
        """Remove retained Replay data immediately when a profile changes."""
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
            color = PALETTE["surface_raised"] if active else PALETTE["sidebar"]
            self._nav_rows[key].configure(bg=color)
            button.configure(
                bg=color, fg=PALETTE["text"] if active else PALETTE["muted"],
                activebackground=color,
                font=("Segoe UI", TYPE_SCALE["body"],
                      "bold" if active else "normal"))
            self._nav_icons[key].configure(bg=color)
        for child in tuple(self.content.winfo_children()):
            child.destroy()
        factory = self.renderers.get(section)
        if factory is None and section == "overview":
            factory = lambda parent: RaceDashboard090(parent)
        if factory is None:
            tk.Label(
                self.content, text=dict(self.sections)[section],
                bg=PALETTE["canvas"], fg=PALETTE["text"],
                font=("Segoe UI", TYPE_SCALE["title"], "bold"),
                anchor="w").pack(fill="x", pady=(8, 24))
            tk.Label(
                self.content, text="Раздел будет доступен после внедрения и проверки.",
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
        """Caller supplies verified state; does not infer a live connection."""
        if not isinstance(message, str) or len(message) > 160:
            raise ValueError("Некорректный статус источника")
        self.footer.configure(text=message)
        # Keep the original host/test stub contract compatible: older
        # integrations supply only a footer when no topbar has been built.
        top_status = getattr(self, "top_status", None)
        if top_status is not None:
            top_status.configure(text=message)

    def _cleanup_tk_images(self, event):
        if event.widget is not self:
            return
        photos = []
        if getattr(self, "_logo_photo", None) is not None:
            photos.append(self._logo_photo)
            self._logo_photo = None
        for icon in self._nav_icons.values():
            photo = getattr(icon, "image_ref", None)
            if photo is not None:
                photos.append(photo)
                icon.image_ref = None
        # The toplevel icon is released by its own root-Destroy callback,
        # not when one of several mounted shell instances is destroyed.
        for photo in photos:
            try:
                self.tk.call("image", "delete", str(photo))
            except tk.TclError:
                pass
        photos.clear()

    def _on_main_resize(self, event):
        if event.widget is self.main_area and event.width > 0:
            self.columns = RESPONSIVE.columns(event.width)
