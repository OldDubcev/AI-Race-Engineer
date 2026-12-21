"""Read-only, responsive LIVE engineer cards with profile-local intervention controls."""
import tkinter as tk
import time

from engineer_preferences import LABELS, MODES, select_messages
from ui.design_system import PALETTE

BG = PALETTE["canvas"]
SURFACE = PALETTE["surface"]
FG = PALETTE["text"]
MUTED = PALETTE["muted"]
LEVEL = {0: ("КРИТИЧНО", PALETTE["error"]),
         1: ("ВАЖНО", PALETTE["warning"]),
         2: ("РЕКОМЕНДАЦИЯ", PALETTE["accent"])}


class LiveEngineerScreen(tk.Frame):
    def __init__(self, master, on_mode_change=None):
        super().__init__(master, bg=BG)
        self._on_mode_change = on_mode_change
        self._mode = "all"
        self._shown = None
        self._last_messages = ()
        self._live = False
        self._simulation = False
        self._now = None
        self._context_progress = 0

        tk.Label(self, text="LIVE ANALYTICS  /  ИНЖЕНЕР", bg=BG, fg=FG,
                 font=("Segoe UI", 18, "bold"), anchor="w").pack(
                     fill="x", pady=(5, 10))
        toolbar = tk.Frame(self, bg=BG)
        toolbar.pack(fill="x", pady=(0, 10))
        tk.Label(toolbar, text="Сообщения инженера", bg=BG, fg=MUTED,
                 font=("Segoe UI", 10)).pack(side="left")
        self.mode_button = tk.Menubutton(
            toolbar, text=LABELS[self._mode] + "  ▾", relief="flat",
            bg=PALETTE["surface_raised"], fg=FG, activebackground=PALETTE["accent_soft"],
            activeforeground=FG, font=("Segoe UI", 10), padx=12, pady=6,
            cursor="hand2")
        menu = tk.Menu(self.mode_button, tearoff=False)
        for key in MODES:
            menu.add_command(label=LABELS[key], command=lambda key=key: self._choose_mode(key))
        self.mode_button.configure(menu=menu)
        self.mode_button.pack(side="right")
        self.status = tk.Label(self, text="Ожидание LIVE-подключения",
                               bg=BG, fg=MUTED, font=("Segoe UI", 11), anchor="w")
        self.status.pack(fill="x", pady=(0, 12))
        self.frame = tk.Frame(self, bg=BG)
        self.frame.pack(fill="both", expand=True)

    def set_mode(self, mode):
        if mode not in MODES or self._mode == mode:
            return
        self._mode = mode
        self.mode_button.configure(text=LABELS[mode] + "  ▾")
        self._shown = None
        self.render_engineer(self._last_messages, live=self._live,
                             simulation=self._simulation, now=self._now,
                             context_progress=self._context_progress)

    def _choose_mode(self, mode):
        if mode not in MODES:
            return
        if callable(self._on_mode_change) and not self._on_mode_change(mode):
            return
        self.set_mode(mode)

    def render_engineer(self, messages, *, live=False, simulation=False, now=None,
                        context_progress=0):
        self._last_messages = tuple(messages)
        self._live = bool(live)
        self._simulation = bool(simulation)
        self._now = now
        self._context_progress = max(0, min(4, int(context_progress)))
        status = ("СИМУЛЯЦИЯ UDP · искусственные измерения" if simulation and live else
                  "LIVE · данные F1 25" if live else
                  "Нет проверенных LIVE-данных · рекомендации недоступны")
        if self.status.cget("text") != status:
            self.status.configure(text=status)
        visible = select_messages(self._last_messages, mode=self._mode, now=now) if live else ()
        signature = (live, simulation, self._mode, self._context_progress,
                     tuple((m.code, m.priority, m.title, m.text, m.session_key)
                           for m in visible))
        if self._shown == signature:
            return
        self._shown = signature
        for child in tuple(self.frame.winfo_children()):
            child.destroy()
        if not live:
            notice = "Нет свежей проверенной телеметрии. Подключите F1 25 или тестовый UDP-поток."
        elif self._mode == "silent":
            notice = "Режим без уведомлений. Инженер продолжает наблюдение."
        elif not visible:
            if self._mode == "important" and self._last_messages:
                notice = ("Есть измеренные наблюдения, но режим «Только важное» "
                          "скрывает обычные рекомендации. Выбери «Все рекомендации».")
            elif self._context_progress < 2:
                notice = ("Недостаточно данных для сравнения кругов: "
                          f"{self._context_progress}/2 последовательных наблюдений. "
                          "Инженер не будет придумывать советы.")
            elif self._context_progress < 4:
                notice = (f"Получено {self._context_progress} наблюдения(й) за кругами. "
                          "Нет подтверждённых изменений, требующих совета. "
                          "Для устойчивой тенденции нужно четыре наблюдения.")
            else:
                notice = ("Инженер наблюдает. Тенденций выше порогов не обнаружено; "
                          "при нормальном состоянии сообщения не создаются.")
        else:
            notice = None
        if notice:
            tk.Label(self.frame, text=notice, bg=SURFACE, fg=MUTED,
                     font=("Segoe UI", 11), anchor="w", justify="left",
                     wraplength=680, padx=18, pady=20).pack(fill="x", pady=5)
            return
        for index, msg in enumerate(visible):
            label, color = LEVEL.get(msg.priority, ("ИНФОРМАЦИЯ", MUTED))
            panel = tk.Frame(self.frame, bg=SURFACE, highlightthickness=1,
                             highlightbackground=(color if index == 0 else PALETTE["divider"]))
            panel.pack(fill="x", pady=(0, 9))
            tk.Label(panel, text=label + ("  ·  ГЛАВНОЕ" if index == 0 else ""),
                     bg=SURFACE, fg=color, font=("Segoe UI", 9, "bold"),
                     anchor="w").pack(fill="x", padx=14, pady=(10, 4))
            tk.Label(panel, text=msg.title, bg=SURFACE, fg=FG,
                     font=("Segoe UI", 12, "bold"), anchor="w",
                     wraplength=680, justify="left").pack(fill="x", padx=14)
            tk.Label(panel, text=msg.text, bg=SURFACE, fg=FG,
                     font=("Segoe UI", 10), anchor="w", justify="left",
                     wraplength=680).pack(fill="x", padx=14, pady=(4, 6))
            proof = "На основании: " + ", ".join(msg.evidence)
            tk.Label(panel, text=proof, bg=SURFACE, fg=MUTED,
                     font=("Segoe UI", 9), anchor="w", justify="left",
                     wraplength=680).pack(fill="x", padx=14, pady=(0, 11))
