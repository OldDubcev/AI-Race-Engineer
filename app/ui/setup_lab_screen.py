"""SETUP LAB Foundation, mounted by the existing production host.

All long archive reads run in one cancellable feature worker using the
existing owned clean Replay cursor/index. No new UDP receiver or database.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
import time
import tkinter as tk
from tkinter import ttk

from replay_index_cache_090 import load_clean_index_cached_090
from replay_stream_090 import ReplayPacketCursor090, ReplayTimelineError090
from session_metadata import SESSION_TYPES, TRACKS
from setup_history import read_setup_history
from setup_telemetry import configuration_id
from setup_lab_model import (SetupLabModel, SetupDisplayNumbers, GROUPS, PARAMETERS,
                             format_value, format_session_time, changes, stage_labels)
from ui.design_system import PALETTE
from ui.replay_access_guard_090 import ReplayAccessGuard
from ui.section_registry_090 import Section090

BG=PALETTE["canvas"]
SURFACE=PALETTE["surface"]
TEXT=PALETTE["text"]
MUTED=PALETTE["muted"]
ACCENT=PALETTE["accent"]
SUCCESS=PALETTE["success"]
WARN=PALETTE["warning"]
PARC={
    "unknown":"Неизвестно · разрешения не подтверждены",
    "rules_off":"Правило отключено · регулировки проверяйте в игре",
    "practice_window_unverified":"Практика · потенциальное окно настройки",
    "restriction_risk":"Возможны ограничения · проверьте меню игры",
}
MAX_RECORDS=500
MAX_LOADED=8


def label(parent, text="", *, color=TEXT, bg=BG, size=10, bold=False, **kw):
    return tk.Label(parent,text=text,bg=bg,fg=color,anchor="w",justify="left",
                    font=("Segoe UI",size,"bold" if bold else "normal"),**kw)


def button(parent,text,command):
    return tk.Button(parent,text=text,command=command,bg=PALETTE["accent_soft"],
                     fg=TEXT,activebackground=ACCENT,activeforeground=BG,
                     relief="flat",bd=0,padx=12,pady=7,cursor="hand2",
                     font=("Segoe UI",10,"bold"))


def _stamp(path):
    stat=path.stat()
    return (stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns)


def archive_history(record, guard, cancelled):
    sid,pid,path,uid,fmt,player=record
    def authorize(owner,candidate):
        return not cancelled.is_set() and guard(owner,candidate) is True
    if fmt!=2026:
        raise ReplayTimelineError090("Unsupported archive format")
    before=_stamp(path)
    with ReplayPacketCursor090(path,profile_id=pid,authorize=authorize) as cursor:
        index,_=load_clean_index_cached_090(path,profile_id=pid,authorize=authorize,
                                           cursor=cursor)
        result=read_setup_history(cursor,index,recording_id=sid,session_uid=uid,
                                  player_index=player)
    if not authorize(pid,path) or _stamp(path)!=before:
        raise ReplayTimelineError090("Archive ownership or identity changed")
    return result,before


class SetupLabHost:
    def __init__(self,shell,store,*,is_recording_active):
        self.shell,self.store=shell,store
        self.guard=ReplayAccessGuard(store,is_recording_active=is_recording_active)
        self.model=SetupLabModel()
        self.setup_numbers=SetupDisplayNumbers()
        self.closed=False
        self.panel=None
        self.executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix="ARE-setup-history")
        self.future=None
        self.cancelled=None
        self.pending_record=None
        self.loaded={}
        self.profile=None
        self.message=""
        shell.add_section(Section090("setup_lab","SETUP LAB","setup_lab",self.mount),position=2)

    def mount(self,parent):
        self.panel=SetupLabScreen(parent,self)
        return self.panel

    def reset(self):
        if self.cancelled:
            self.cancelled.set()
        self.model.reset()
        self.setup_numbers.clear()
        self.loaded.clear()
        self.profile=None
        self.message=""
        if self.future is not None:
            # Revocation is checked between bounded reads. No orphan result
            # can become visible after a profile change.
            self.future.cancel()
        self.pending_record=None
        if self.panel is not None and self.panel.winfo_exists():
            self.panel.clear_history()

    def before_profile_change(self):
        self.reset()
        if self.shell.current_section=="setup_lab":
            self.shell.select("live_race")

    def sync(self,snapshot,*,profile_id,source,simulation=False):
        if self.closed:
            return
        active=self.store.active()
        if active is None or active.profile_id!=profile_id:
            self.reset()
            return
        if self.profile!=profile_id:
            self.reset()
            self.profile=profile_id
        before=(self.model.owner,self.model.counter)
        self.model.update(snapshot,profile_id=profile_id,source=source,
                          now=time.monotonic(),simulation=simulation)
        if self.model.versions and before!=(self.model.owner,self.model.counter):
            self.setup_numbers.number_for(self.model.versions[-1].configuration_id,
                                          simulation=self.model.simulation)

    def offline(self):
        self.model.offline()

    def records(self):
        active=self.store.active()
        if active is None:
            return ()
        if self.profile is not None and self.profile!=active.profile_id:
            self.reset()
        self.profile=active.profile_id
        rows=self.store.session_rows(active.profile_id)
        if len(rows)>MAX_RECORDS:
            self.message="Библиотека превышает лимит 500 записей"
            return ()
        root=Path(self.store.data_root)
        home=self.store.recording_dir(active.profile_id,create=False).resolve()
        result=[]
        for row in reversed(rows):
            sid,pid,relative,uid,fmt,player=row[:6]
            if pid!=active.profile_id or fmt!=2026:
                continue
            path=root/relative
            # The ledger catalogue is small; never do 500 repeated ledger
            # authorization queries on Tk. Full guard runs before reads.
            if (path.suffix.lower()==".sqlite" and not path.is_symlink()
                    and path.is_file() and path.parent.resolve()==home
                    and not any(p.is_symlink() for p in path.parents)):
                result.append((sid,pid,path,uid,fmt,player))
        return tuple(result)

    def load(self,record):
        if self.closed or self.future is not None:
            return
        if not self.guard(record[1],record[2]):
            self.message="Запись недоступна или ещё записывается"
            return
        self.cancelled=Event()
        self.pending_record=record
        self.message="Читаю очищенную историю…"
        self.future=self.executor.submit(archive_history,record,self.guard,self.cancelled)

    def collect(self):
        if self.future is None or not self.future.done():
            return False
        future,record=self.future,self.pending_record
        self.future=self.pending_record=None
        try:
            result,stamp=future.result()
            if record is None or self.closed or record[1]!=self.profile or not self.guard(record[1],record[2]) or _stamp(record[2])!=stamp:
                return True
            if record[0] not in self.loaded and len(self.loaded)>=MAX_LOADED:
                self.loaded.pop(next(iter(self.loaded)))
            self.loaded[record[0]]=(record,result,stamp)
            for version in result.versions:
                self.setup_numbers.number_for(version.setup.configuration_id)
            self.message=(f"{record[2].name} · конфигураций: {len({v.setup.configuration_id for v in result.versions})} · наблюдений: {len(result.versions)}"
                          if result.versions else "В записи нет подтверждённых Car Setups")
        except Exception:
            if record is not None:
                self.message="История недоступна: источник или хронология не подтверждены"
        return True

    def verified_loaded(self):
        # Check current owner and file guard before rendering cached data.
        for sid,(record,_,stamp) in tuple(self.loaded.items()):
            try:
                valid=(record[1]==self.profile and self.guard(record[1],record[2])
                       and _stamp(record[2])==stamp)
            except OSError:
                valid=False
            if not valid:
                del self.loaded[sid]
        return tuple((r,h) for r,h,_ in self.loaded.values())

    def close(self):
        if self.closed:
            return
        self.closed=True
        self.reset()
        self.executor.shutdown(wait=True,cancel_futures=True)
        self.shell.unregister_screen("setup_lab")


class SetupLabScreen(tk.Frame):
    def __init__(self,parent,host):
        super().__init__(parent,bg=BG)
        self.host=host
        self.tab="current"
        self.timer=None
        self.signature=None
        self.record_rows=()
        self.options=()
        self.last_history_signature=None
        self.values={}
        self.groups=[]
        self._columns=0
        label(self,"SETUP LAB",size=22,bold=True).pack(fill="x",pady=(4,2))
        self.subtitle=label(self,"Ожидание телеметрии",color=MUTED)
        self.subtitle.pack(fill="x",pady=(0,8))
        self.parc=label(self,PARC["unknown"],color=WARN,bg=SURFACE,
                        size=11,bold=True,padx=12,pady=10,wraplength=640)
        self.parc.pack(fill="x",pady=(0,7))
        self.schedule_bar=tk.Frame(self,bg=BG)
        self.schedule_bar.pack(fill="x",pady=(0,7),before=self.parc)
        self._schedule_signature=None
        nav=tk.Frame(self,bg=BG)
        nav.pack(fill="x",pady=(0,8))
        self.tabs={}
        for key,title in (("current","Текущий сетап"),("history","История"),("weekend","Уик-энд")):
            b=button(nav,title,lambda k=key:self.show(k))
            b.pack(side="left",padx=(0,6))
            self.tabs[key]=b
        self.viewport=tk.Frame(self,bg=BG)
        self.viewport.pack(fill="both",expand=True)
        self.canvas=tk.Canvas(self.viewport,bg=BG,highlightthickness=0,bd=0)
        bar=ttk.Scrollbar(self.viewport,orient="vertical",command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right",fill="y")
        self.canvas.pack(side="left",fill="both",expand=True)
        self.body=tk.Frame(self.canvas,bg=BG)
        self.window=self.canvas.create_window((0,0),anchor="nw",window=self.body,state="hidden")
        self.body.bind("<Configure>",lambda e:self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",self._resize)
        self.canvas.bind("<MouseWheel>",self._wheel)
        self.body.bind("<MouseWheel>",self._wheel)
        self.bind("<Destroy>",self._destroy,add="+")
        self.show("current")
        self._tick()

    def _wheel(self,event):
        self.canvas.yview_scroll(-int(event.delta/120),"units")

    def _resize(self,event):
        if event.width<=1:
            return
        self.canvas.itemconfigure(self.window,width=event.width)
        self.parc.configure(wraplength=max(180,event.width-28))
        if self.tab=="current":
            self._layout_groups(event.width)
        self.canvas.itemconfigure(self.window,state="normal")

    def _layout_groups(self,width):
        cols=2 if width>=820 else 1
        if cols==self._columns:
            return
        self._columns=cols
        for i,card in enumerate(self.groups):
            card.grid(row=i//cols,column=i%cols,sticky="nsew",padx=(0,6),pady=(0,6))
        for c in range(2):
            self.cards.grid_columnconfigure(c,weight=1 if c<cols else 0)

    def _destroy(self,event):
        if event.widget is self and self.timer is not None:
            try:
                self.after_cancel(self.timer)
            except tk.TclError:
                pass
            self.timer=None

    def show(self,tab):
        self.tab=tab
        self.signature=None
        self.last_history_signature=None
        for k,b in self.tabs.items():
            b.configure(bg=PALETTE["accent_soft"] if k==tab else SURFACE)
        for child in self.body.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0)
        if tab=="current":
            self._build_current()
        elif tab=="history":
            self._build_history()
        else:
            self.weekend_text=label(self.body,"",wraplength=640,size=11)
            self.weekend_text.pack(fill="x",padx=4,pady=8)
        self.render()

    def _build_current(self):
        self.current_title=label(self.body,"20 параметров · только просмотр",size=12,bold=True)
        self.current_title.pack(fill="x",pady=(0,8))
        self.cards=tk.Frame(self.body,bg=BG)
        self.cards.pack(fill="x")
        self.groups=[]
        self.values={}
        self._columns=0
        for name,rows in GROUPS:
            card=tk.Frame(self.cards,bg=SURFACE,padx=12,pady=8,highlightthickness=1,highlightbackground=PALETTE["divider"])
            label(card,name,color=ACCENT,bg=SURFACE,size=12,bold=True).pack(fill="x",pady=(0,7))
            for key,title,unit in rows:
                r=tk.Frame(card,bg=SURFACE)
                r.pack(fill="x",pady=4)
                label(r,title,bg=SURFACE).pack(side="left")
                v=label(r,"—",bg=SURFACE,bold=True)
                v.pack(side="right")
                self.values[key]=v
            self.groups.append(card)
        width=self.canvas.winfo_width()
        if width>1:
            self._layout_groups(width)
        # No provisional one-column layout when mounting into an unmeasured viewport.
        self.last_change=label(self.body,"Изменений пока не обнаружено",color=MUTED,wraplength=640)
        self.last_change.pack(fill="x",pady=8)

    def _build_history(self):
        label(self.body,"Изменения текущего заезда · временные наблюдения",bold=True,size=12).pack(fill="x")
        self.live_history=tk.Frame(self.body,bg=BG)
        self._live_history_signature=None
        self.live_history.pack(fill="x",pady=(5,12))
        label(self.body,"Зарегистрированные записи текущего профиля",bold=True,size=12).pack(fill="x")
        tools=tk.Frame(self.body,bg=BG)
        tools.pack(fill="x",pady=6)
        self.records_box=ttk.Combobox(tools,state="readonly",width=24)
        self.records_box.pack(side="left",fill="x",expand=True)
        button(tools,"Обновить",self._refresh_records).pack(side="left",padx=4)
        self.load_button=button(tools,"Прочитать",self._load_selected)
        self.load_button.pack(side="left")
        self.history_status=label(self.body,"",color=MUTED,wraplength=640)
        self.history_status.pack(fill="x",pady=5)
        label(self.body,"Сравнение двух наблюдений · не оценка эффективности",size=11,bold=True).pack(fill="x",pady=(7,4))
        self.left=ttk.Combobox(self.body,state="readonly")
        self.right=ttk.Combobox(self.body,state="readonly")
        for combo in (self.left,self.right):
            combo.pack(fill="x",pady=3)
            combo.bind("<<ComboboxSelected>>",lambda e:self._compare())
        self.compare=label(self.body,"Выберите две конфигурации",wraplength=640)
        self.compare.pack(fill="x",pady=6)
        self.diff_rows=tk.Frame(self.body,bg=BG)
        self.diff_rows.pack(fill="x",pady=(0,8))
        self._refresh_records()
        self._refresh_options()

    def clear_history(self):
        self.record_rows=()
        self.options=()
        if self.tab=="history":
            for combo in (self.records_box,self.left,self.right):
                combo.configure(values=())
                combo.set("")
            self.compare.configure(text="Выберите две конфигурации")
            for child in self.diff_rows.winfo_children():
                child.destroy()
            for child in self.live_history.winfo_children():
                child.destroy()
            self._live_history_signature=None

    def _refresh_records(self):
        try:
            self.record_rows=self.host.records()
            self.records_box.configure(values=[r[2].name for r in self.record_rows])
            if self.record_rows:
                self.records_box.current(0)
            else:
                self.records_box.set("")
                self.host.message=self.host.message or "Нет зарегистрированных записей формата 2026"
        except Exception:
            self.record_rows=()
            self.records_box.configure(values=())
            self.records_box.set("")
            self.host.message="Библиотека недоступна"

    def _load_selected(self):
        i=self.records_box.current()
        if 0<=i<len(self.record_rows):
            self.host.load(self.record_rows[i])

    def _refresh_options(self,loaded=None):
        # Distinct value sets, not distinct observation times. Keep the
        # source occurrences in the original model/archive; only collapse
        # the comparison picker. Do not group synthetic LIVE with archives.
        previous=[]
        for combo in (self.left,self.right):
            index=combo.current()
            previous.append(self.options[index][4] if 0<=index<len(self.options) else None)
        groups={}
        def add(values,key,seam,source):
            identity=configuration_id(values)
            group=(source,identity)
            if group not in groups:
                groups[group]=[values,key,seam,0]
            row=groups[group]
            if row[1]!=key:
                row[1]=None
            row[2]=row[2] or seam
            row[3]+=1
        for record,history in (self.host.verified_loaded() if loaded is None else loaded):
            for v in history.versions:
                add(v.setup.as_dict(),v.weekend_key,v.break_before,"Наблюдения")
        m=self.host.model
        for v in m.versions:
            add(v.as_dict(),None,False,"СИМУЛЯЦИЯ" if m.simulation else "Наблюдения")
        choices=[]
        def display_number(entry):
            source,identity=entry[0]
            return self.host.setup_numbers.number_for(identity,simulation=source=="СИМУЛЯЦИЯ")
        for group,(values,key,seam,count) in sorted(groups.items(),key=display_number):
            name=self.host.setup_numbers.label_for(group[1],simulation=group[0]=="СИМУЛЯЦИЯ")
            title=f"{name} · {group[0]} · наблюдений: {count}"
            choices.append((title,values,key,seam,group))
        self.options=tuple(choices)
        names=[c[0] for c in choices]
        keys=[c[4] for c in choices]
        for i,combo in enumerate((self.left,self.right)):
            combo.configure(values=names)
            if previous[i] in keys:
                combo.current(keys.index(previous[i]))
            elif names:
                combo.current(max(0,len(names)-2+i))
            else:
                combo.set("")
        self._compare()

    def _compare(self):
        for child in self.diff_rows.winfo_children():
            child.destroy()
        i,j=self.left.current(),self.right.current()
        if not (0<=i<len(self.options) and 0<=j<len(self.options)):
            self.compare.configure(text="Выберите две конфигурации")
            return
        a,b=self.options[i],self.options[j]
        diff=changes(a[1],b[1])
        text=["Совпадение идентификаторов уик-энда" if a[2] and a[2]==b[2]
              else "Общий уик-энд не подтверждён",
              "Ревизия машины неизвестна · только сравнение значений"]
        text.append(f"Изменено параметров: {len(diff)} / 20" if diff else "Значения совпадают")
        for k,x,y in diff:
            row=tk.Frame(self.diff_rows,bg=SURFACE,padx=10,pady=6)
            row.pack(fill="x",pady=(0,3))
            label(row,PARAMETERS[k][0],bg=SURFACE).pack(side="left")
            label(row,format_value(k,y),bg=SURFACE,color=ACCENT,bold=True).pack(side="right")
            label(row,format_value(k,x)+"  →  ",bg=SURFACE,color=MUTED).pack(side="right")
        if a[3] or b[3]:
            text.append("Есть граница очищенной хронологии")
        self.compare.configure(text="\n".join(text))

    def _render_schedule(self,view):
        schedule=view.context.get("schedule",()) if view else ()
        stage=view.context.get("session_type") if view else None
        signature=(schedule,stage)
        if signature==self._schedule_signature:
            return
        self._schedule_signature=signature
        for child in self.schedule_bar.winfo_children():
            child.destroy()
        if not schedule:
            return
        names=stage_labels(schedule)
        for col in range(6):
            self.schedule_bar.grid_columnconfigure(col,weight=0)
        # Two rows when the game sends a long programme; no clipped 12-item strip.
        for i,s in enumerate(schedule):
            active=s==stage and schedule.count(s)==1
            card=label(self.schedule_bar,names[i],bg=PALETTE["accent_soft"] if active else SURFACE,
                       color=ACCENT if active else MUTED,bold=active,padx=8,pady=5)
            card.grid(row=i//6,column=i%6,sticky="ew",padx=(0,4),pady=(0,3))
            self.schedule_bar.grid_columnconfigure(i%6,weight=1)

    def render(self):
        m=self.host.model
        v=m.view
        status,data=m.current()
        self._render_schedule(v)
        sig=(self.tab,status,tuple(data.items()),m.counter,m.owner,
             status=="live" and time.monotonic()<m.highlight_until,
             v.stage if v else None,v.parc_status if v else None,
             v.key if v else None,v.next_session if v else None,
             v.context.get("schedule") if v else None,v.context.get("circuit_id") if v else None)
        if self.tab!="history" and sig==self.signature:
            return
        self.signature=sig
        track=TRACKS.get(v.context.get("circuit_id"),"Неизвестная трасса") if v else ""
        source="СИМУЛЯЦИЯ" if m.simulation else "UDP"
        self.subtitle.configure(text=(f"{track} · {v.stage} · {source}" if v else
            "Нет свежего контекста · последние данные не являются текущими"))
        self.parc.configure(text="PARC FERMÉ  /  "+PARC.get(v.parc_status if v else "unknown",PARC["unknown"]))
        if self.tab=="current":
            name=self.host.setup_numbers.label_for(configuration_id(data),simulation=m.simulation) if data else ""
            self.current_title.configure(text=(f"{name} · {len(data)} / 20 · "+
                ("Текущие данные" if status=="live" else "Последнее наблюдение · не LIVE")
                if data else "20 параметров · ожидание Car Setups"))
            highlight={k for k,_,_ in m.last_changes} if status=="live" and time.monotonic()<m.highlight_until else set()
            for k,w in self.values.items():
                w.configure(text=format_value(k,data.get(k)),
                            fg=SUCCESS if k in highlight else TEXT if status=="live" else MUTED)
            self.last_change.configure(text="Последнее наблюдаемое изменение: "+("; ".join(
                f"{PARAMETERS[k][0]} {format_value(k,a)} → {format_value(k,b)}"
                for k,a,b in m.last_changes) or "не обнаружено"))
        elif self.tab=="history":
            live_sig=(m.owner,m.counter)
            if live_sig!=self._live_history_signature:
                self._live_history_signature=live_sig
                for child in self.live_history.winfo_children():
                    child.destroy()
                if not m.versions:
                    label(self.live_history,"Нет наблюдений",color=MUTED).pack(fill="x")
                for x in reversed(m.versions[-5:]):
                    card=tk.Frame(self.live_history,bg=SURFACE,padx=10,pady=7)
                    card.pack(fill="x",pady=(0,4))
                    name=self.host.setup_numbers.label_for(x.configuration_id,simulation=m.simulation)
                    label(card,f"{name}  ·  {x.stage}  ·  {format_session_time(x.game_seconds)}",bg=SURFACE,color=ACCENT,bold=True).pack(fill="x")
                    desc="; ".join(f"{PARAMETERS[k][0]} {format_value(k,a)} → {format_value(k,b)}" for k,a,b in x.changed) or "Исходное наблюдение"
                    label(card,desc,bg=SURFACE,wraplength=600).pack(fill="x",pady=(3,0))
            self.history_status.configure(text=self.host.message)
            self.load_button.configure(state="disabled" if self.host.future is not None or not self.record_rows else "normal")
            loaded=self.host.verified_loaded()
            sig=(tuple((r[0],id(h)) for r,h in loaded),m.owner,m.counter)
            if sig!=self.last_history_signature:
                self.last_history_signature=sig
                self._refresh_options(loaded)
        else:
            if v:
                schedule=v.context.get("schedule",())
                stage=v.context.get("session_type")
                texts=[f"Формат: "+{"sprint":"Спринт","standard":"Стандартный","unknown":"Неизвестно"}[v.format],
                       "Идентификаторы уик-энда: "+("получены" if v.key else "не подтверждены"),
                       "Ревизия машины: неизвестна"]
                unique=stage in schedule and schedule.count(stage)==1
                at=schedule.index(stage) if unique else -1
                names=stage_labels(schedule)
                for i,s in enumerate(schedule):
                    state=("Текущая" if unique and i==at else
                           "Ранее по расписанию" if unique and i<at else
                           "Предстоит по расписанию" if unique else "По расписанию")
                    texts.append(f"{i+1:02d}  {names[i]}  ·  {SESSION_TYPES.get(s, 'Неизвестно')}  ·  {state}")
                if not schedule:
                    texts.append("Расписание не передано или противоречиво")
                texts.extend(("Следующая сессия: "+SESSION_TYPES.get(v.next_session,"Не подтверждена"),
                              "Готовьте сетап в практике. Момент блокировки и разрешения проверяйте в меню игры."))
            else:
                texts=["Контекст уик-энда недоступен","Не делаем предположений о закрытом парке."]
            self.weekend_text.configure(text="\n\n".join(texts))

    def _tick(self):
        if self.host.closed:
            return
        self.host.collect()
        self.render()
        self.timer=self.after(500,self._tick)
