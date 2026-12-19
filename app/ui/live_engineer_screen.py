"""First visible LIVE ANALYTICS screen: read-only local measured alerts.

The host and its existing Tk polling timer own this widget. Never starts
UDP, never reads SQLite or contacts an AI service.
"""
import tkinter as tk

from ui.design_system import PALETTE

BG = PALETTE["canvas"]
SURFACE = PALETTE["surface"]
FG = PALETTE["text"]
MUTED = PALETTE["muted"]


class LiveEngineerScreen(tk.Frame):
    def __init__(self, master):
        super().__init__(master, bg=BG)
        tk.Label(self, text="LIVE ANALYTICS  /  ИНЖЕНЕР",
                 bg=BG, fg=FG, font=("Segoe UI", 18, "bold"),
                 anchor="w").pack(fill="x", pady=(5, 10))
        tk.Label(self, text="Первые проверяемые предупреждения · локальный режим",
                 bg=BG, fg=MUTED, font=("Segoe UI", 10),
                 anchor="w").pack(fill="x", pady=(0, 12))
        self.status = tk.Label(self, text="Ожидание LIVE-подключения",
                               bg=BG, fg=MUTED, font=("Segoe UI", 11),
                               anchor="w")
        self.status.pack(fill="x", pady=(0, 12))
        self.frame = tk.Frame(self, bg=BG)
        self.frame.pack(fill="both", expand=True)
        self._shown = None

    def render_engineer(self, messages, *, live=False, simulation=False):
        status = ("СИМУЛЯЦИЯ UDP · искусственные измерения" if simulation and live else
                  "LIVE · данные F1 25" if live else
                  "Нет проверенных LIVE-данных · рекомендации недоступны")
        if self.status.cget("text") != status:
            self.status.configure(text=status)
        # Messages are session-scoped and already bounded by the engine.
        visible = tuple((m.code, m.title, m.text, m.session_key)
                        for m in messages[:12]) if live else ()
        if self._shown == visible:
            return
        self._shown = visible
        for child in tuple(self.frame.winfo_children()):
            child.destroy()
        if not visible:
            tk.Label(self.frame,
                     text=("Инженер наблюдает. Подтверждённых предупреждений пока нет."
                           if live else "Подключите реальную гонку или тестовый UDP-поток."),
                     bg=SURFACE, fg=MUTED, font=("Segoe UI", 12),
                     anchor="w", padx=18, pady=20).pack(fill="x", pady=5)
            return
        for code, title, body, _session in visible:
            panel = tk.Frame(self.frame, bg=SURFACE, highlightthickness=1,
                             highlightbackground=PALETTE["divider"])
            panel.pack(fill="x", pady=5)
            tk.Label(panel, text=title.upper(), bg=SURFACE,
                     fg=PALETTE["accent"] if code == "LOW_FUEL" else FG,
                     font=("Segoe UI", 11, "bold"), anchor="w").pack(
                         fill="x", padx=14, pady=(11, 3))
            tk.Label(panel, text=body, bg=SURFACE, fg=FG,
                     font=("Segoe UI", 11), wraplength=680,
                     justify="left", anchor="w").pack(
                         fill="x", padx=14, pady=(0, 13))
