"""ARE 0.9 independent LIVE Race Control and Peloton views.

No network reads, no profile access and no Tk calls from background threads.
The host owns the single polling timer and gives verified view models.
"""
import tkinter as tk
from tkinter import ttk

from ui.design_system import PALETTE
from ui.section_registry_090 import Section090
from live_presenters_090 import project_live, _time

BG = PALETTE["canvas"]
SURFACE = PALETTE["surface"]
FG = PALETTE["text"]
MUTED = PALETTE["muted"]


class RaceControl090(tk.Frame):
    def __init__(self, master):
        super().__init__(master, bg=BG)
        tk.Label(self,text="RACE CONTROL  /  ПАНЕЛЬ ПИЛОТА",
                 fg=FG,bg=BG,font=("Segoe UI",18,"bold"),anchor="w").pack(
                     fill="x",pady=(5,18))
        self.state=tk.Label(self,text="Ожидание UDP",fg=MUTED,bg=BG,
                            anchor="w",font=("Segoe UI",11))
        self.state.pack(fill="x",pady=(0,12))
        self.values={}
        fields=(("speed","Скорость","км/ч"),("gear","Передача",""),
                ("rpm","Обороты","об/мин"),("position","Позиция",""),
                ("lap","Круг",""),("lastlap","Предыдущий круг",""),
                ("current","Текущее время",""),("compound","Шины",""),
                ("age","Возраст шин","кр."),("wear","Износ шин","%"),
                ("surface","Поверхность шин","°"),("inner","Внутри шин","°"),
                ("ers","Заряд ERS","%"),("fuel","Топливо","кг"),
                ("reserve","Запас топлива","кр."))
        grid=tk.Frame(self,bg=BG)
        grid.pack(fill="both",expand=True)
        for column in range(3):
            grid.columnconfigure(column,weight=1)
        for ix,(key,label,unit) in enumerate(fields):
            card=tk.Frame(grid,bg=SURFACE,highlightthickness=1,
                          highlightbackground=PALETTE["divider"])
            card.grid(row=ix//3,column=ix%3,sticky="nsew",padx=5,pady=5)
            tk.Label(card,text=label,fg=MUTED,bg=SURFACE,
                     font=("Segoe UI",10),anchor="w").pack(fill="x",padx=12,pady=(8,0))
            value=tk.Label(card,text="—",fg=FG,bg=SURFACE,
                           font=("Segoe UI",14,"bold"),anchor="w")
            value.pack(fill="x",padx=12,pady=(2,9))
            self.values[key]=(value,unit)

    def render(self,model,*,simulated=False):
        if model.get("source")!="live-f1-25":
            self.state.configure(text="СИМУЛЯЦИЯ · нет тестового потока"
                                 if simulated else "Нет подтверждённой LIVE-телеметрии")
            data={}
        else:
            self.state.configure(text="СИМУЛЯЦИЯ · искусственные данные F1 25"
                                 if simulated else "LIVE · измеренные данные F1 25")
            data=model.get("car",{})
        for key,(widget,unit) in self.values.items():
            value=data.get(key)
            if value is None:
                out="—"
            elif key in ("lastlap","current"):
                out=_time(value)
            elif isinstance(value,(list,tuple)):
                out=" / ".join(f"{n:.1f}" if isinstance(n,float) else str(n) for n in value)
            elif isinstance(value,float):
                out=f"{value:.2f}"
            else:
                out=str(value)
            widget.configure(text=out+(f" {unit}" if out!="—" and unit else ""))


class Peloton090(tk.Frame):
    COLUMNS=("pos","name","lap","gap","leader","last","tyre","age")
    HEADINGS=("P","Пилот","Круг","До впереди","До лидера",
              "Круг, время","Шины","Возраст")
    def __init__(self,master):
        super().__init__(master,bg=BG)
        tk.Label(self,text="LIVE TIMING  /  ПЕЛОТОН",fg=FG,bg=BG,
                 font=("Segoe UI",18,"bold"),anchor="w").pack(
                     fill="x",pady=(5,12))
        self.state=tk.Label(self,text="Ожидание UDP",fg=MUTED,bg=BG,
                            anchor="w",font=("Segoe UI",11))
        self.state.pack(fill="x",pady=(0,10))
        self.tree=ttk.Treeview(self,columns=self.COLUMNS,show="headings",
                               selectmode="none",height=14)
        for key,title in zip(self.COLUMNS,self.HEADINGS):
            self.tree.heading(key,text=title)
            self.tree.column(key,width=165 if key=="name" else 85,anchor="w",
                             stretch=key=="name")
        self.tree.pack(fill="both",expand=True)
        self.tree.tag_configure("player",background=PALETTE["accent_soft"])

    def render(self,model,*,simulated=False):
        self.tree.delete(*self.tree.get_children())
        if model.get("source")!="live-f1-25":
            self.state.configure(text="СИМУЛЯЦИЯ · нет тестовых данных пелотона"
                                 if simulated else "Нет подтверждённых данных пелотона")
            return
        rows=model.get("peloton",())
        self.state.configure(text=(f"СИМУЛЯЦИЯ · синтетические участники: {len(rows)}"
                                   if simulated else
                                   f"LIVE · подтверждённые участники: {len(rows)}"))
        for item in rows:
            self.tree.insert("", "end",
                values=(item["pos"],item["name"],item["lap"],item["gap"],
                        item["leader"],item["last"],item["tyre"],
                        item["age"] if item["age"] is not None else "—"),
                tags=("player",) if item["player"] else ())


class LiveScreens090:
    """Host-controlled adapter with one timer for both independent screens.

    Takes an already created singleton LiveTelemetryService090. The owner
    decides when to call service.start() and handles recording/profile state.
    No activity until explicit start() (so offline preview stays isolated).
    """
    def __init__(self,shell,service,*,interval_ms=250,simulation=False):
        if type(interval_ms) is not int or not 100 <= interval_ms <= 2000:
            raise ValueError("Недопустимый период обновления LIVE")
        if not callable(getattr(service,"latest",None)):
            raise TypeError("Требуется сервис с latest()")
        self.shell,self.service=shell,service
        self.interval_ms=interval_ms
        self.simulation=bool(simulation)
        self._timer=None
        self._closed=False
        self._widgets=[]
        def race(parent):
            screen=RaceControl090(parent)
            self._widgets.append(screen)
            return screen
        def peloton(parent):
            screen=Peloton090(parent)
            self._widgets.append(screen)
            return screen
        shell.add_section(Section090("race_control","Race Control","overview",race))
        shell.add_section(Section090("peloton","Пелотон","profiles",peloton))

    def start(self):
        if self._closed:
            raise RuntimeError("LIVE screens already closed")
        if self._timer is None:
            self._timer=self.shell.after(self.interval_ms,self._tick)

    def _tick(self):
        self._timer=None
        if self._closed:
            return
        try:
            model=project_live(self.service.latest())
            for view in self._widgets[:]:
                if not view.winfo_exists():
                    self._widgets.remove(view)
                else:
                    view.render(model,simulated=self.simulation)
        except (OSError,ValueError,TypeError,RuntimeError,tk.TclError):
            for view in self._widgets[:]:
                if view.winfo_exists():
                    view.render({"source":"unavailable"},simulated=self.simulation)
        if not self._closed:
            self._timer=self.shell.after(self.interval_ms,self._tick)

    def close(self):
        self._closed=True
        if self._timer is not None:
            self.shell.after_cancel(self._timer)
            self._timer=None
        self._widgets.clear()
