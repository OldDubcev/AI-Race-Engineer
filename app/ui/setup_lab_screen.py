"""SETUP LAB Foundation, mounted by the existing production host.

All long archive reads run in one cancellable feature worker using the
existing owned clean Replay cursor/index. No new UDP receiver or database.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
import time
import sqlite3
import tkinter as tk
from tkinter import ttk

from replay_index_cache_090 import load_clean_index_cached_090
from replay_stream_090 import ReplayPacketCursor090, ReplayTimelineError090
from session_metadata import SESSION_TYPES, TRACKS
from setup_history import read_setup_history
from setup_run_evidence import read_run_evidence
from setup_ab_experiment import recompute_owned
from setup_experiment_store import ExperimentRepository
from setup_recommendation_gate import (candidate_from_stint, GarageConfirmation, prepare, still_valid)
from setup_intelligence import analyze_recording, compare_stints, diagnosis_text, result_text, observation_text
from setup_qualifying_briefing import (build_briefing,archive_source,target_stage,practice_stages,layout_matches)
from weekend_engineering import from_live_weekend,decode_weekend,decode_player_team,weekend_key
from setup_lab_model import (SetupLabModel, GROUPS, PARAMETERS, comparison_options,
                             format_value, format_session_time, changes, stage_labels, practice_display)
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


def archive_intelligence(record, guard, cancelled):
    sid,pid,path,uid,fmt,player=record
    def authorize(owner,candidate):
        return not cancelled.is_set() and guard(owner,candidate) is True
    if fmt!=2026:
        raise ReplayTimelineError090("Unsupported archive format")
    before=_stamp(path)
    with ReplayPacketCursor090(path,profile_id=pid,authorize=authorize) as cursor:
        index,_=load_clean_index_cached_090(path,profile_id=pid,authorize=authorize,cursor=cursor)
        laps=read_run_evidence(cursor,index,recording_id=sid,session_uid=uid,player_index=player)
        result=analyze_recording(laps,profile_id=pid,recording_id=sid)
    if not authorize(pid,path) or _stamp(path)!=before:
        raise ReplayTimelineError090("Archive ownership or identity changed")
    return result,before


def scan_weekend_archives(records,guard,cancelled,key,layout,player,stages):
    """Bounded, background-only, authorized archive restoration.
    Probe early Session/Participants packets before any full clean scan.
    Never use names/filenames/nominal date as proof of a common weekend.
    """
    found=[]
    for record in records[:24]:
        if cancelled.is_set():
            break
        sid,pid,path,uid,fmt,index=record
        if pid!=key[0] or fmt!=2026 or player!=index:
            continue
        def authorize(owner,candidate):
            return not cancelled.is_set() and guard(owner,candidate) is True
        try:
            before=_stamp(path)
            if not authorize(pid,path):
                continue
            with ReplayPacketCursor090(path,profile_id=pid,authorize=authorize) as cursor:
                ctx=None;team=None
                for _ in range(16):
                    batch=cursor.next_batch()
                    if not batch:
                        break
                    for row in batch:
                        b=row.packet
                        if b[7:15].hex()!=uid or b[27]!=index:
                            continue
                        if b[6]==1:
                            ctx=decode_weekend(b)
                        elif b[6]==4:
                            team=decode_player_team(b)
                        if ctx is not None and team is not None:
                            break
                    if ctx is not None and team is not None:
                        break
                if (ctx is None or ctx.get("session_type") not in stages or
                        ctx.get("network_game")!=0 or ctx.get("spectating")!=0
                        or weekend_key(pid,ctx,team)!=key
                        or ctx["session_type"] in {x[1].stage for x in found}):
                    continue
                actual_layout=(ctx.get("track_length_m"),ctx.get("sector_starts_m"))
                if not layout_matches(layout,actual_layout):
                    continue
                clean,_=load_clean_index_cached_090(path,profile_id=pid,authorize=authorize,cursor=cursor)
                laps=read_run_evidence(cursor,clean,recording_id=sid,session_uid=uid,player_index=index)
                source=archive_source(laps,key=key,layout=actual_layout,owner=(pid,uid,index,0),
                                    stage=ctx["session_type"],link=ctx["session_link"])
            if not cancelled.is_set() and authorize(pid,path) and _stamp(path)==before and source.laps:
                found.append((record,source,before))
                # Restore the most recently registered verified recording
                # per missing stage, never pick the fastest attempt.
                if set(stages)<={x[1].stage for x in found}:
                    break
        except (OSError,ValueError,TypeError,RuntimeError,sqlite3.Error,ReplayTimelineError090):
            continue
    return tuple(found)


class SetupLabHost:
    def __init__(self,shell,store,*,is_recording_active,live_provider=None,send_setup=None):
        self.shell,self.store=shell,store
        self.experiments=ExperimentRepository(store)
        self.live_provider=live_provider
        self.send_setup=send_setup
        self.proposal_epoch=0
        self.guard=ReplayAccessGuard(store,is_recording_active=is_recording_active)
        self.model=SetupLabModel()
        self.closed=False
        self.panel=None
        self.executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix="ARE-setup-history")
        self.future=None
        self.cancelled=None
        self.pending_record=None
        self.pending_mode=None
        self.analysis=None
        self.variant_analysis=None
        self.loaded={}
        self.profile=None
        self.message=""
        self.briefing_future=None
        self.briefing_cancel=None
        self.briefing_scope=None
        self.briefing_catalog=None
        self.briefing_records=()
        self.briefing_next=0.
        self.briefing_source=None
        shell.add_section(Section090("setup_lab","SETUP LAB","setup_lab",self.mount),position=2)

    def mount(self,parent):
        self.panel=SetupLabScreen(parent,self)
        return self.panel

    def invalidate_setup(self):
        self.proposal_epoch+=1

    def reset(self):
        self.invalidate_setup()
        self._reset_auto_briefing()
        if self.cancelled:
            self.cancelled.set()
        self.model.reset()
        self.loaded.clear()
        self.analysis=None
        self.variant_analysis=None
        self.profile=None
        self.message=""
        if self.future is not None:
            # Revocation is checked between bounded reads. No orphan result
            # can become visible after a profile change.
            self.future.cancel()
        self.pending_record=None
        self.pending_mode=None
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
        self.model.update(snapshot,profile_id=profile_id,source=source,
                          now=time.monotonic(),simulation=simulation)
        self._sync_auto_briefing(source,None if simulation else self.model.view)

    def offline(self):
        self.invalidate_setup()
        self.model.offline()
        self._reset_auto_briefing()

    def _reset_auto_briefing(self):
        if getattr(self,"briefing_cancel",None) is not None:
            self.briefing_cancel.set()
        future=getattr(self,"briefing_future",None)
        if future is not None:
            future.cancel()
        previous=getattr(self,"briefing_source",None)
        publish=getattr(previous,"set_weekend_briefing_sources",None)
        if callable(publish):
            publish(None,())
        self.briefing_scope=None
        self.briefing_catalog=None
        self.briefing_records=()
        self.briefing_next=0.
        self.briefing_source=None

    def _sync_auto_briefing(self,source,view):
        publish=getattr(source,"set_weekend_briefing_sources",None)
        if not callable(publish):
            return
        target=target_stage(view)
        if target is None:
            if self.briefing_scope is not None:
                self._reset_auto_briefing()
            return
        scope=(view.key,target,view.player_index)
        if self.briefing_scope!=scope or self.briefing_source is not source:
            self._reset_auto_briefing()
            self.briefing_scope=scope;self.briefing_source=source
        future=self.briefing_future
        if future is not None and future.done():
            self.briefing_future=None
            try:
                if self.briefing_cancel is not None and not self.briefing_cancel.is_set():
                    latest={x[0][0]:x for x in self.briefing_records}
                    latest.update((x[0][0],x) for x in future.result())
                    self.briefing_records=tuple(latest.values())
            except (OSError,ValueError,RuntimeError):
                self.briefing_records=()
        # Recheck ownership and file identity before exposing every result.
        def verified(record,stamp):
            try:
                return self.guard(record[1],record[2]) and _stamp(record[2])==stamp
            except (OSError,ValueError,RuntimeError):
                return False
        old=self.briefing_records
        self.briefing_records=tuple(x for x in old if verified(x[0],x[2]))
        if len(old)!=len(self.briefing_records):
            self.briefing_catalog=None
        mem=getattr(source,"weekend_memory",lambda:None)()
        stage=view.context.get("session_type")
        needed=set(practice_stages(view,target))-{stage}
        if mem and mem.key==view.key and mem.owner[2]==view.player_index and layout_matches(
                mem.layout,(view.context.get("track_length_m"),view.context.get("sector_starts_m"))):
            needed-={l.stage for l in mem.laps if l.lap_time_ms}
        needed-={x[1].stage for x in self.briefing_records}
        now=time.monotonic()
        if needed and self.briefing_future is None and self.future is None and now>=self.briefing_next:
            self.briefing_next=now+10.
            records=self.records()[:24]
            # Retry only when registered inputs/required stages change.
            def catalog_entry(record):
                try:
                    return (record[0],record[3],_stamp(record[2]))
                except OSError:
                    return (record[0],record[3],None)
            catalog=(tuple(catalog_entry(r) for r in records),tuple(sorted(needed)))
            if catalog!=self.briefing_catalog:
                self.briefing_catalog=catalog
                self.briefing_cancel=Event()
                self.briefing_future=self.executor.submit(scan_weekend_archives,records,self.guard,
                    self.briefing_cancel,view.key,(view.context.get("track_length_m"),
                    view.context.get("sector_starts_m")),view.player_index,tuple(sorted(needed)))
        publish(view.key,tuple(x[1] for x in self.briefing_records),self.briefing_future is not None)

    def automatic_weekend_briefing(self):
        live=self.live_provider() if callable(self.live_provider) else None
        source=live[0] if live and not live[3] else None
        read=getattr(source,"latest_weekend_briefing",None)
        if callable(read):
            return read().text
        return "Брифинг доступен в последней практике или начале квалификации при подтверждённом LIVE-уик-энде."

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
        self.pending_mode="history"
        self.message="Читаю очищенную историю…"
        self.future=self.executor.submit(archive_history,record,self.guard,self.cancelled)

    def analyze(self,record,*,variant=False):
        if self.closed or self.future is not None:
            return
        if record[1]!=self.profile or not self.guard(record[1],record[2]):
            self.message="Запись недоступна или ещё записывается"
            return
        self.invalidate_setup()
        if variant:
            self.variant_analysis=None
        else:
            self.analysis=None
            self.variant_analysis=None
        self.cancelled=Event()
        self.pending_record=record
        self.pending_mode="variant" if variant else "analysis"
        self.message="Анализирую очищенные круги в фоне…"
        self.future=self.executor.submit(archive_intelligence,record,self.guard,self.cancelled)

    def verified_analysis(self,*,variant=False):
        data=self.variant_analysis if variant else self.analysis
        if data is None:
            return None
        record,report,stamp=data
        try:
            valid=(not self.closed and record[1]==self.profile and
                   self.guard(record[1],record[2]) and _stamp(record[2])==stamp)
        except OSError:
            valid=False
        if not valid:
            if variant:
                self.variant_analysis=None
            else:
                self.analysis=None
            return None
        return record,report

    def recommend_setup(self,report,stint_index,diagnosis_index,parameter,*,minimum,maximum,
                        step,revision,menu_available,comparable):
        """Explicit garage confirmation. The worker guard never touches Tk."""
        current=self.verified_analysis()
        if (current is None or current[1] is not report or
                not callable(self.live_provider) or not callable(self.send_setup)
                or not 0<=stint_index<len(report.stints)):
            return None
        record,_,stamp=self.analysis
        candidate=candidate_from_stint(report.stints[stint_index],diagnosis_index,parameter)
        if candidate is None:
            return None
        try:
            live=self.live_provider()
            if live is None:
                return None
            source,snapshot,received_at,simulation=live
            now=time.monotonic()
            confirmation=GarageConfirmation(record[1],snapshot.session_uid,snapshot.player_car_index,
                snapshot.generation,candidate.setup_id,parameter,minimum,maximum,step,
                revision,menu_available,comparable,now)
            self.invalidate_setup()
            epoch=self.proposal_epoch
            def source_verified(c):
                # No widgets or mutating cache calls on the voice worker.
                active_analysis=self.analysis
                return (not self.closed and self.proposal_epoch==epoch and
                    self.profile==c.profile_id and c.recording_id==record[0]
                    and active_analysis is not None and active_analysis[1] is report
                    and self.guard(record[1],record[2]) is True and _stamp(record[2])==stamp)
            proposal=prepare(candidate,confirmation,snapshot,profile_id=record[1],
                received_at=received_at,now=now,simulation=simulation,source_verified=source_verified)
            if proposal is None:
                return None
            def validator():
                try:
                    if not source_verified(candidate):
                        return False
                    live=self.live_provider()
                    if live is None or live[0] is not source:
                        return False
                    _,latest,at,sim=live
                    return still_valid(proposal,latest,profile_id=record[1],received_at=at,
                        now=time.monotonic(),simulation=sim,source_verified=lambda c:c==candidate and self.proposal_epoch==epoch)
                except Exception:
                    return False
            return proposal if validator() and self.send_setup(proposal,validator) else None
        except (ValueError,TypeError,RuntimeError,OSError,AttributeError):
            return None

    def verified_experiment_sources(self):
        primary=self.verified_analysis()
        if primary is None:
            return {}
        sources={primary[0][0]:primary}
        variant=self.verified_analysis(variant=True)
        if variant is not None and variant[0][0]!=primary[0][0]:
            sources[variant[0][0]]=variant
        return sources

    def saved_experiments(self):
        sources=self.verified_experiment_sources()
        if not sources:
            return ()
        return tuple((key,recipe,created) for key,recipe,created in self.experiments.list(self.profile)
                     if all(r.recording_id in sources for r in recipe.baseline+recipe.variant))

    def recompute_experiment(self,recipe):
        sources=self.verified_experiment_sources()
        if not sources:
            raise ValueError("No verified analysis")
        def authorize(owner,rid):
            checked=self.verified_experiment_sources().get(rid)
            initial=sources.get(rid)
            return (checked is not None and initial is not None and owner==initial[0][1]
                    and checked[0]==initial[0] and checked[1] is initial[1])
        def read_laps(owner,rid):
            if not authorize(owner,rid):
                raise PermissionError("Recording revoked")
            return tuple(l for stint in sources[rid][1].stints for l in stint.laps)
        return recompute_owned(recipe,authorize=authorize,read_laps=read_laps)

    def save_experiment(self,result):
        # Never persist an unchecked UI result or stale source.
        current=self.recompute_experiment(result.recipe)
        if current!=result or current.status not in ("descriptive","tradeoff"):
            raise ValueError("Experiment result not verified")
        if not all(r.recording_id in self.verified_experiment_sources() for r in current.recipe.baseline+current.recipe.variant):
            raise ValueError("Recording revoked")
        return self.experiments.save(current.recipe.context.profile_id,current.recipe)

    def delete_experiment(self,key):
        if self.verified_analysis() is None or key not in {k for k,_,_ in self.saved_experiments()}:
            raise ValueError("Experiment unavailable")
        return self.experiments.delete(self.profile,key)

    def menu_source(self):
        if self.closed or not callable(self.live_provider):
            return None
        live=self.live_provider()
        if live is None or live[3]:
            return None
        return live[0] if callable(getattr(live[0],"menu_qualification_view",None)) else None

    def live_setup_status(self):
        if self.closed or not callable(self.live_provider):
            return None
        live=self.live_provider()
        if live is None or live[3]:
            return None
        read=getattr(live[0],"latest_setup_status",None)
        return read() if callable(read) else None

    def briefing_inputs(self):
        """Fresh real context + two verified bounded sources; no new scan."""
        if self.closed or not callable(self.live_provider):
            return None,(),None
        try:
            live=self.live_provider()
            if live is None:
                return None,(),None
            source,snapshot,at,simulation=live
            elapsed=time.monotonic()-at
            if simulation or not 0<=elapsed<=.5 or self.profile is None:
                return None,(),None
            active=self.store.active()
            if active is None or active.profile_id!=self.profile:
                return None,(),None
            view=from_live_weekend(snapshot,profile_id=self.profile)
            if view is None:
                return None,(),None
            sources=self.verified_experiment_sources()
            reports=tuple(report for _,report in sources.values())
            ctx=view.context
            meta=view.setup_metadata or {}
            token=(id(source),view.profile_id,view.session_uid,view.player_index,view.generation,
                   view.key,view.stage,view.next_session,view.parc_status,ctx.get("schedule"),
                   ctx.get("session_link"),ctx.get("weather"),ctx.get("steering_assist"),
                   ctx.get("braking_assist"),tuple(sorted((view.setup or {}).items())),
                   meta.get("engine_braking_percent"),meta.get("ballast"),
                   tuple((rid,id(report)) for rid,(_,report) in sources.items()))
            return view,reports,token
        except (RuntimeError,OSError,ValueError,TypeError,AttributeError):
            return None,(),None

    def qualifying_briefing(self,recipe=None,*,revision_confirmed=False):
        view,reports,token=self.briefing_inputs()
        result=None
        if recipe is not None:
            result=self.recompute_experiment(recipe)
        brief=build_briefing(view,reports,experiment=result,revision_confirmed=revision_confirmed)
        if token!=self.briefing_inputs()[2]:
            raise ValueError("Briefing sources or live context changed")
        return brief,token

    def collect(self):
        if self.future is None or not self.future.done():
            return False
        future,record,mode=self.future,self.pending_record,self.pending_mode
        self.future=self.pending_record=self.pending_mode=None
        try:
            result,stamp=future.result()
            if record is None or (self.cancelled and self.cancelled.is_set()) or self.closed or record[1]!=self.profile or not self.guard(record[1],record[2]) or _stamp(record[2])!=stamp:
                return True
            if mode in ("analysis","variant"):
                if mode=="variant":
                    self.variant_analysis=(record,result,stamp)
                else:
                    self.analysis=(record,result,stamp)
                self.message="Анализ завершён"
                return True
            if record[0] not in self.loaded and len(self.loaded)>=MAX_LOADED:
                self.loaded.pop(next(iter(self.loaded)))
            self.loaded[record[0]]=(record,result,stamp)
            self.message=(f"{record[2].name} · уникальных сетапов: {len({v.setup.configuration_id for v in result.versions})}"
                          if result.versions else "В записи нет подтверждённых Car Setups")
        except Exception:
            if record is not None:
                self.message=("Анализ недоступен" if mode in ("analysis","variant") else "История недоступна") + ": источник или хронология не подтверждены"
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
        if self.tab in ("current","weekend"):
            self._wrap_live_card(event.width)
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
            self._build_live_card()
            self.weekend_text=label(self.body,"",wraplength=640,size=11)
            self.weekend_text.pack(fill="x",padx=4,pady=8)
            self._build_briefing()
        self.render()

    def _build_live_card(self):
        card=tk.Frame(self.body,bg=SURFACE,padx=14,pady=10,
                      highlightthickness=1,highlightbackground=PALETTE["divider"])
        card.pack(fill="x",pady=(0,10))
        self.live_focus=label(card,"Инженер · ожидание практики",color=ACCENT,
                              bg=SURFACE,bold=True,size=12)
        self.live_focus.pack(fill="x")
        self.live_progress=label(card,color=MUTED,bg=SURFACE,size=10)
        self.live_progress.pack(fill="x",pady=(4,0))
        self.live_advice=label(card,bg=SURFACE,size=11)
        self.live_advice.pack(fill="x",pady=(6,0))
        self._wrap_live_card(self.canvas.winfo_width())

    def _wrap_live_card(self,width):
        for w in (self.live_focus,self.live_progress,self.live_advice):
            w.configure(wraplength=max(180,width-36))

    def _menu_dialog(self):
        source=self.host.menu_source()
        view=source.menu_qualification_view() if source is not None else None
        dialog=tk.Toplevel(self)
        dialog.title("Дополнительная проверка меню SETUP LAB")
        dialog.configure(bg=BG,padx=14,pady=10)
        if view is None:
            label(dialog,"Останови машину в гараже практики с активным LIVE UDP.",
                  wraplength=520).pack(fill="x",pady=8)
            button(dialog,"Закрыть",dialog.destroy).pack(fill="x")
            return
        anchor,values=view
        label(dialog,"Ревизия машины и сетки фактического меню",bold=True,size=12).pack(fill="x")
        label(dialog,"Необязательно: для неподдерживаемой версии или уточнения справочного диапазона впиши минимум, максимум и шаг только доступных регулировок. "
              "Неизвестные оставь пустыми. Последующие сессии могут загрузить сохранённые сетки.",
              color=MUTED,wraplength=680).pack(fill="x",pady=4)
        revision=ttk.Entry(dialog)
        revision.pack(fill="x",pady=(0,6))
        grid=tk.Frame(dialog,bg=BG)
        grid.pack(fill="x")
        for col,title in enumerate(("Параметр","UDP","Мин.","Макс.","Шаг")):
            label(grid,title,bold=True).grid(row=0,column=col,sticky="w",padx=3)
        entries={}
        for row,(k,value) in enumerate(values.items(),1):
            if k not in PARAMETERS:
                continue
            label(grid,PARAMETERS[k][0],size=10).grid(row=row,column=0,sticky="w",padx=3)
            label(grid,format_value(k,value),size=10).grid(row=row,column=1,sticky="w",padx=3)
            cells=[]
            for col in (2,3,4):
                cell=ttk.Entry(grid,width=9)
                cell.grid(row=row,column=col,padx=3,pady=1,sticky="ew")
                cells.append(cell)
            entries[k]=tuple(cells)
        confirmed=tk.BooleanVar(dialog,value=False)
        tk.Checkbutton(dialog,text="Подтверждаю ревизию, доступность, шаги и соответствие значений UDP (включая знак).",
                       variable=confirmed,bg=BG,fg=TEXT,selectcolor=SURFACE,activebackground=BG,
                       wraplength=680,justify="left").pack(fill="x",pady=4)
        status=label(dialog,"",color=MUTED,wraplength=680)
        def same_source():
            return self.host.menu_source() is source
        def load():
            if not same_source(): return
            rows=source.saved_menu_rows(anchor,revision.get())
            for k,cells in entries.items():
                for cell,value in zip(cells,rows.get(k,("","",""))):
                    cell.delete(0,"end")
                    cell.insert(0,value)
            confirmed.set(False)
            status.configure(text=f"Загружено {len(rows)}/20 сеток. Проверь актуальность меню.")
        def submit():
            if not same_source():
                status.configure(text="LIVE-сервис изменился. Открой калибровку снова.")
                return
            rows={}
            for k,cells in entries.items():
                row=tuple(c.get().strip().replace(",",".") for c in cells)
                if not any(row): continue
                if not all(row):
                    status.configure(text=f"Заполни все три значения: {PARAMETERS[k][0]}.")
                    return
                rows[k]=row
            ok,message=source.qualify_setup_menu(anchor,revision.get(),rows,confirmed.get())
            status.configure(text=message)
            if ok:
                confirmed.set(False)
        def revoke():
            if same_source():
                source.clear_setup_menu()
                status.configure(text="Ручное подтверждение снято. В поддерживаемой версии доступны условные справочные шаги.")
        actions=tk.Frame(dialog,bg=BG)
        actions.pack(fill="x",pady=4)
        button(actions,"Загрузить сетки",load).pack(side="left",padx=(0,4))
        button(actions,"Подтвердить",submit).pack(side="left",padx=(0,4))
        button(actions,"Отозвать",revoke).pack(side="left",padx=(0,4))
        button(actions,"Закрыть",dialog.destroy).pack(side="right")
        status.pack(fill="x",pady=4)

    def _build_current(self):
        self._build_live_card()
        button(self.body,"Дополнительно: уточнить диапазоны меню",self._menu_dialog).pack(fill="x",pady=(0,6))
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
        label(self.body,"История изменений текущего заезда",bold=True,size=12).pack(fill="x")
        self.live_history=tk.Frame(self.body,bg=BG)
        self._live_history_signature=None
        self.live_history.pack(fill="x",pady=(5,12))
        label(self.body,"Сравнение сетапов · только значения",size=11,bold=True).pack(fill="x",pady=(7,4))
        self.left=ttk.Combobox(self.body,state="readonly")
        self.right=ttk.Combobox(self.body,state="readonly")
        for combo in (self.left,self.right):
            combo.pack(fill="x",pady=3)
            combo.bind("<<ComboboxSelected>>",lambda e:self._compare())
        self.compare=label(self.body,"Выберите две конфигурации",wraplength=640)
        self.compare.pack(fill="x",pady=6)
        self.diff_rows=tk.Frame(self.body,bg=BG)
        self.diff_rows.pack(fill="x",pady=(0,8))
        self.archive_open=False
        self.archive_initialized=False
        self.archive_toggle=button(self.body,"Архивный анализ и эксперименты  ▸",self._toggle_archive)
        self.archive_toggle.pack(fill="x",pady=(8,6))
        self.archive_panel=tk.Frame(self.body,bg=BG)
        label(self.archive_panel,"Зарегистрированные записи текущего профиля",bold=True,size=12).pack(fill="x")
        tools=tk.Frame(self.archive_panel,bg=BG)
        tools.pack(fill="x",pady=6)
        self.records_box=ttk.Combobox(tools,state="readonly",width=24)
        self.records_box.pack(side="left",fill="x",expand=True)
        button(tools,"Обновить",self._refresh_records).pack(side="left",padx=4)
        self.load_button=button(tools,"История",self._load_selected)
        self.load_button.pack(side="left")
        self.analyze_button=button(tools,"Анализ инженера",self._analyze_selected)
        self.analyze_button.pack(side="left",padx=(4,0))
        self.records_box.bind("<<ComboboxSelected>>",lambda e:self._render_analysis())
        self.history_status=label(self.archive_panel,"",color=MUTED,wraplength=640)
        self.history_status.pack(fill="x",pady=5)
        self._build_intelligence(self.archive_panel)
        self._refresh_options()

    def _toggle_archive(self):
        self.archive_open=not self.archive_open
        if self.archive_open:
            self.archive_toggle.configure(text="Архивный анализ и эксперименты  ▾")
            self.archive_panel.pack(fill="x")
            if not self.archive_initialized:
                self.archive_initialized=True
                self._refresh_records()
            self.render()
        else:
            self.archive_toggle.configure(text="Архивный анализ и эксперименты  ▸")
            self.archive_panel.pack_forget()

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
            self.archive_initialized=False
            if self.archive_open:
                self.archive_open=False
                self.archive_panel.pack_forget()
                self.archive_toggle.configure(text="Архивный анализ и эксперименты  ▸")
            self._clear_intelligence()
        elif self.tab=="weekend" and hasattr(self,"briefing_box"):
            self._refresh_briefing_options()

    def _refresh_records(self):
        self._clear_intelligence()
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

    def _build_intelligence(self,parent):
        card=tk.Frame(parent,bg=SURFACE,padx=12,pady=10)
        card.pack(fill="x",pady=(4,12))
        label(card,"Диагностика инженера",bg=SURFACE,bold=True,size=12).pack(fill="x")
        self.analysis_summary=label(card,"Выберите запись и запустите анализ.",bg=SURFACE,color=MUTED,wraplength=640)
        self.analysis_summary.pack(fill="x",pady=5)
        self.analysis_details=tk.Frame(card,bg=SURFACE)
        self.stint_box=ttk.Combobox(self.analysis_details,state="readonly")
        self.stint_box.pack(fill="x",pady=3)
        self.stint_box.bind("<<ComboboxSelected>>",lambda e:self._render_diagnosis())
        self.diagnosis=label(self.analysis_details,"",bg=SURFACE,wraplength=680)
        self.diagnosis.pack(fill="x",pady=5)
        self._build_garage()
        label(self.analysis_details,"Контролируемое сравнение A/B",bg=SURFACE,bold=True,size=11).pack(fill="x",pady=(8,2))
        label(self.analysis_details,"В обеих сериях берутся первые N чистых кругов, не лучшие по времени.",bg=SURFACE,color=MUTED,wraplength=640).pack(fill="x")
        label(self.analysis_details,"Запись для серии B",bg=SURFACE).pack(fill="x",pady=(4,0))
        self.variant_box=ttk.Combobox(self.analysis_details,state="readonly")
        self.variant_box.pack(fill="x",pady=2)
        self.variant_box.bind("<<ComboboxSelected>>",lambda e:self._variant_changed())
        self.variant_button=button(self.analysis_details,"Анализ записи B",self._analyze_variant)
        self.variant_button.pack(anchor="w",pady=2)
        self.variant_status=label(self.analysis_details,"",bg=SURFACE,color=MUTED,wraplength=640)
        self.variant_status.pack(fill="x")
        self.cross_confirmed=tk.BooleanVar(value=False)
        self.cross_checkbox=tk.Checkbutton(self.analysis_details,variable=self.cross_confirmed,
            text="Подтверждаю: запись A была раньше B, это один уик-энд и сопоставимые условия.",
            command=self._clear_ab_result,bg=SURFACE,fg=TEXT,activebackground=SURFACE,
            activeforeground=TEXT,selectcolor=BG,anchor="w",justify="left",wraplength=620)
        self.cross_checkbox.pack(fill="x")
        self.variant_rows=()
        self.variant_signature=None
        self.variant_report=None
        self.ab_left=ttk.Combobox(self.analysis_details,state="readonly")
        self.ab_right=ttk.Combobox(self.analysis_details,state="readonly")
        for name,combo in (("A · базовая серия",self.ab_left),("B · тестовая серия",self.ab_right)):
            label(self.analysis_details,name,bg=SURFACE).pack(fill="x",pady=(4,0))
            combo.pack(fill="x",pady=2)
            combo.bind("<<ComboboxSelected>>",lambda e:self._clear_ab_result())
        fields=tk.Frame(self.analysis_details,bg=SURFACE)
        fields.pack(fill="x",pady=4)
        label(fields,"Кругов",bg=SURFACE).pack(side="left")
        self.ab_count=ttk.Combobox(fields,state="readonly",values=tuple(range(3,9)),width=3)
        self.ab_count.set("3")
        self.ab_count.pack(side="left",padx=(4,12))
        self.ab_count.bind("<<ComboboxSelected>>",lambda e:self._clear_ab_result())
        label(fields,"Цель",bg=SURFACE).pack(side="left")
        self.ab_goal=ttk.Combobox(fields,state="readonly",values=("Баланс","Темп","Стабильность","Износ"),width=15)
        self.ab_goal.current(0)
        self.ab_goal.pack(side="left",padx=4)
        self.ab_goal.bind("<<ComboboxSelected>>",lambda e:self._clear_ab_result())
        label(self.analysis_details,"Ревизия машины (ваше обозначение)",bg=SURFACE).pack(fill="x")
        self.ab_revision_var=tk.StringVar()
        self.ab_revision_var.trace_add("write",lambda *_:self._clear_ab_result())
        ttk.Entry(self.analysis_details,textvariable=self.ab_revision_var).pack(fill="x",pady=3)
        self.ab_confirmed=tk.BooleanVar(value=False)
        tk.Checkbutton(self.analysis_details,variable=self.ab_confirmed,
            text="Подтверждаю одинаковую машину/улучшения, физику, сцепление, режимы ERS/DRS, помощники и отсутствие слипстрима/помех.",
            command=self._clear_ab_result,bg=SURFACE,fg=TEXT,activebackground=SURFACE,
            activeforeground=TEXT,selectcolor=BG,anchor="w",justify="left",wraplength=620).pack(fill="x")
        actions=tk.Frame(self.analysis_details,bg=SURFACE)
        actions.pack(fill="x",pady=5)
        button(actions,"Сравнить серии",self._compare_ab).pack(side="left")
        self.ab_save=button(actions,"Сохранить эксперимент",self._save_ab)
        self.ab_save.pack(side="left",padx=4)
        self.ab_save.configure(state="disabled")
        self.ab_result=label(self.analysis_details,"",bg=SURFACE,wraplength=680)
        self.ab_result.pack(fill="x",pady=5)
        label(self.analysis_details,"Сохранённые эксперименты",bg=SURFACE,bold=True).pack(fill="x",pady=(8,2))
        self.saved_box=ttk.Combobox(self.analysis_details,state="readonly")
        self.saved_box.pack(fill="x",pady=3)
        saved_actions=tk.Frame(self.analysis_details,bg=SURFACE)
        saved_actions.pack(fill="x",pady=3)
        button(saved_actions,"Пересчитать",self._recompute_ab).pack(side="left")
        button(saved_actions,"Удалить",self._delete_ab).pack(side="left",padx=4)
        self.saved_status=label(self.analysis_details,"",bg=SURFACE,color=MUTED,wraplength=640)
        self.saved_status.pack(fill="x",pady=3)
        self.saved_rows=()
        self.ab_current=None
        self.analysis_signature=None
        self.analysis_report=None

    def _build_garage(self):
        self.garage=tk.Frame(self.analysis_details,bg=SURFACE)
        label(self.garage,"Проверка настройки в игровом гараже",bg=SURFACE,bold=True).pack(fill="x")
        self.garage_choice=ttk.Combobox(self.garage,state="readonly")
        self.garage_choice.pack(fill="x",pady=3)
        self.garage_choice.bind("<<ComboboxSelected>>",lambda e:self._reset_garage_confirmation())
        self.garage_options=()
        label(self.garage,"Укажите фактические доступные значения из меню игры.",bg=SURFACE,color=MUTED,wraplength=640).pack(fill="x")
        fields=tk.Frame(self.garage,bg=SURFACE)
        fields.pack(fill="x",pady=3)
        self.garage_vars=[]
        for name in ("Мин.","Макс.","Шаг","Ревизия машины"):
            label(fields,name,bg=SURFACE).pack(side="left",padx=(0,3))
            var=tk.StringVar()
            var.trace_add("write",lambda *_:self._reset_garage_confirmation())
            ttk.Entry(fields,textvariable=var,width=7 if name!="Ревизия машины" else 14).pack(side="left",padx=(0,6))
            self.garage_vars.append(var)
        self.garage_confirm=tk.BooleanVar(value=False)
        tk.Checkbutton(self.garage,variable=self.garage_confirm,text="Подтверждаю: параметр доступен сейчас в меню, машина и условия сопоставимы.",
            bg=SURFACE,fg=TEXT,activebackground=SURFACE,activeforeground=TEXT,selectcolor=BG,
            anchor="w",justify="left",wraplength=620).pack(fill="x")
        button(self.garage,"Проверить и передать инженеру",self._send_garage).pack(anchor="w",pady=3)
        self.garage_status=label(self.garage,"",bg=SURFACE,color=MUTED,wraplength=640)
        self.garage_status.pack(fill="x",pady=3)

    def _reset_garage_confirmation(self):
        if hasattr(self.host,"invalidate_setup"):
            self.host.invalidate_setup()
        if hasattr(self,"garage_confirm"):
            self.garage_confirm.set(False)
        if hasattr(self,"garage_status") and self.garage_status.winfo_exists():
            self.garage_status.configure(text="")

    def _render_garage(self,stint):
        self._reset_garage_confirmation()
        self.garage_options=tuple((i,h.parameter) for i,d in enumerate(stint.report.diagnoses)
            for h in d.possible_tests if candidate_from_stint(stint,i,h.parameter) is not None)
        self.garage_choice.configure(values=[f"{stint.report.diagnoses[i].title} · {PARAMETERS[p][0]}"
                                             for i,p in self.garage_options])
        if self.garage_options:
            self.garage_choice.current(0)
            self.garage.pack(fill="x",after=self.diagnosis,pady=5)
        else:
            self.garage.pack_forget()
        for var in self.garage_vars:
            var.set("")

    def _send_garage(self):
        report=self.analysis_report
        index=self.garage_choice.current()
        if report is None or not 0<=index<len(self.garage_options):
            return
        d,p=self.garage_options[index]
        lo,hi,step,revision=(v.get().strip().replace(",",".") for v in self.garage_vars)
        confirmed=self.garage_confirm.get()
        self.garage_confirm.set(False)
        try:
            proposal=self.host.recommend_setup(report,self.stint_box.current(),d,p,minimum=lo,
                maximum=hi,step=step,revision=revision,menu_available=confirmed,comparable=confirmed)
        except (ValueError,TypeError,RuntimeError):
            proposal=None
        if proposal is None:
            self.garage_status.configure(text="Не передано: проверьте актуальный сетап, практику, подтверждение меню, пределы и шаг. Нужна свежая телеметрия неподвижной машины.")
        else:
            self.garage_status.configure(text=f"Передано в LIVE ANALYTICS на момент проверки: "
                f"{PARAMETERS[p][0]} {format_value(p,proposal.before)} → {format_value(p,proposal.after)}. "
                "Гипотеза для следующей серии, не автоматическое изменение.")

    def _clear_ab_result(self):
        self.ab_current=None
        if hasattr(self,"ab_result") and self.ab_result.winfo_exists():
            self.ab_result.configure(text="")
        if hasattr(self,"ab_save") and self.ab_save.winfo_exists():
            self.ab_save.configure(state="disabled")

    def _refresh_saved(self):
        self.saved_rows=()
        self.saved_box.configure(values=())
        self.saved_box.set("")
        try:
            self.saved_rows=self.host.saved_experiments()
            labels=[]
            for i,(_,r,_) in enumerate(self.saved_rows,1):
                labels.append(f"№{i} · A: {r.baseline[0].lap}–{r.baseline[-1].lap} · "
                              f"B: {r.variant[0].lap}–{r.variant[-1].lap} · {r.context.car_revision}"
                              + (" · 2 записи" if r.baseline[0].recording_id!=r.variant[0].recording_id else ""))
            self.saved_box.configure(values=labels)
            if labels:
                self.saved_box.current(0)
            self.saved_status.configure(text="Выберите эксперимент для повторного расчёта." if labels
                                        else "Нет экспериментов для загруженных записей.")
        except Exception:
            self.saved_status.configure(text="Сохранённые эксперименты недоступны.")

    def _save_ab(self):
        if self.ab_current is None:
            return
        try:
            self.host.save_experiment(self.ab_current)
            self._refresh_saved()
            self.saved_status.configure(text="Эксперимент сохранён в профиле.")
        except Exception:
            self.saved_status.configure(text="Не удалось сохранить: запись или условия не подтверждены.")

    def _recompute_ab(self):
        i=self.saved_box.current()
        self._clear_ab_result()
        if not 0<=i<len(self.saved_rows):
            return
        try:
            result=self.host.recompute_experiment(self.saved_rows[i][1])
            self.ab_result.configure(text=result_text(result))
            self.saved_status.configure(text="Результат пересчитан по проверенным записям.")
        except Exception:
            self.saved_status.configure(text="Исходные круги или запись недоступны.")

    def _delete_ab(self):
        i=self.saved_box.current()
        if not 0<=i<len(self.saved_rows):
            return
        try:
            self.host.delete_experiment(self.saved_rows[i][0])
            self._clear_ab_result()
            self._refresh_saved()
        except Exception:
            self.saved_status.configure(text="Не удалось удалить эксперимент.")


    def _clear_intelligence(self):
        self.host.variant_analysis=None
        if getattr(self.host,"pending_mode",None)=="variant" and self.host.cancelled:
            self.host.cancelled.set()
        self.analysis_report=None
        self.analysis_signature=None
        self.variant_report=None
        self.variant_signature=None
        self.variant_rows=()
        self.variant_box.configure(values=())
        self.variant_box.set("")
        self.cross_confirmed.set(False)
        self.analysis_details.pack_forget()
        self._reset_garage_confirmation()
        self.garage.pack_forget()
        self.analysis_summary.configure(text="Выберите запись и запустите анализ.")
        self.ab_confirmed.set(False)
        self.ab_revision_var.set("")
        self._clear_ab_result()
        self.saved_rows=()
        self.saved_box.configure(values=())
        self.saved_box.set("")
        self.saved_status.configure(text="")

    def _analyze_selected(self):
        i=self.records_box.current()
        if 0<=i<len(self.record_rows):
            self._clear_intelligence()
            self.host.analyze(self.record_rows[i])

    def _render_analysis(self):
        i=self.records_box.current()
        selected=self.record_rows[i] if 0<=i<len(self.record_rows) else None
        loaded=self.host.verified_analysis()
        if loaded is None or selected is None or loaded[0]!=selected:
            if self.analysis_report is not None:
                self._clear_intelligence()
            return
        _,report=loaded
        sig=(selected,id(report))
        if self.analysis_signature==sig:
            if report.stints:
                self._render_variant()
            return
        self._clear_intelligence()
        self.analysis_signature=sig
        self.analysis_report=report
        self.analysis_summary.configure(text=f"Завершённых кругов: {report.completed_laps} · "
            f"для строгой оценки сетапа: {report.clean_laps} · серий: {len(report.stints)}."
            + (" Сопоставимые серии не подтверждены; наблюдения доступны ниже." if not report.stints else "")
            + (f" Ещё серий вне лимита: {report.omitted_stints}." if report.omitted_stints else "")
            + "\n\n"+observation_text(report))
        if not report.stints:
            labels={"practice_context_unknown":"не практика или неизвестный контекст",
                "traffic_or_unknown":"нет подтверждения свободной трассы (или машина близко)",
                "traffic_near":"машина рядом на участке трассы",
                "traffic_unknown":"недостаточно данных о машинах на трассе",
                "caution_or_unknown":"флаги/режим безопасности не подтверждены",
                "caution":"режим безопасности", "partial_start":"начало круга не записано",
                "partial_finish":"конец круга не записан", "setup_changed":"изменение сетапа",
                "setup_missing_or_changed":"нет стабильного сетапа",
                "tyre_or_fuel_unknown":"недостаточно измерений шин/топлива",
                "tyre_or_fuel_changed":"смена состояния шин или увеличение топлива",
                "damage_or_unknown":"повреждения или нет данных о состоянии машины",
                "invalid_or_unknown":"круг аннулирован или статус неизвестен",
                "pit_or_non_flying":"въезд/выезд из боксов или не быстрый круг",
                "weather_missing_or_changed":"погода изменилась или неизвестна",
                "weather_changed":"погода изменилась", "controls_unknown":"нет данных управления",
                "distance_gap":"пропуск участка трассы", "distance_regression":"скачок дистанции назад",
                "lap_time":"время круга не подтверждено", "coverage":"недостаточное покрытие телеметрией"}
            reasons=[f"{labels[k]}: {n}" for k,n in report.exclusions if k in labels][:4]
            if reasons:
                self.analysis_summary.configure(text=self.analysis_summary.cget("text")+
                    "\nПочему круги исключены из строгой оценки (причины могут пересекаться): "+"; ".join(reasons)+".")
            return
        self.analysis_details.pack(fill="x")
        names=[stint.title for stint in report.stints]
        for combo in (self.stint_box,self.ab_left,self.ab_right):
            combo.configure(values=names)
        self.stint_box.current(0)
        self.ab_left.current(0)
        self.ab_right.current(1 if len(names)>1 else 0)
        self._render_diagnosis()
        self.variant_rows=(selected,)+tuple(r for r in self.record_rows if r!=selected)
        self.variant_box.configure(values=["Та же запись"]+[r[2].name for r in self.variant_rows[1:]])
        self.variant_box.current(0)
        self._render_variant()

    def _variant_changed(self):
        self.host.variant_analysis=None
        self.host.invalidate_setup()
        if self.host.pending_mode=="variant" and self.host.cancelled:
            self.host.cancelled.set()
        self.variant_signature=None
        self._render_variant()

    def _analyze_variant(self):
        i=self.variant_box.current()
        if 0<i<len(self.variant_rows):
            self.host.analyze(self.variant_rows[i],variant=True)
            self.variant_signature=None
            self._render_variant()

    def _render_variant(self):
        i=self.variant_box.current()
        checked=self.host.verified_analysis(variant=True) if 0<i<len(self.variant_rows) else None
        report=self.analysis_report if i==0 else (
            checked[1] if checked and 0<i<len(self.variant_rows) and checked[0]==self.variant_rows[i] else None)
        busy=self.host.future is not None
        self.variant_button.configure(state="normal" if i>0 and not busy else "disabled")
        self.cross_checkbox.configure(state="normal" if i>0 else "disabled")
        sig=(i,id(report))
        if sig==self.variant_signature:
            return
        self.variant_signature=sig
        self.variant_report=report
        self.cross_confirmed.set(False)
        self.ab_confirmed.set(False)
        self._clear_ab_result()
        names=[v.title for v in report.stints] if report else []
        self.ab_right.configure(values=names)
        if names:
            self.ab_right.current(1 if i==0 and len(names)>1 else 0)
        else:
            self.ab_right.set("")
        self.variant_status.configure(text=("Серия B из той же записи." if i==0 else
            f"Запись B: {report.clean_laps} чистых кругов, {len(names)} серий." if report else
            "Запустите анализ записи B; до его завершения сравнение недоступно."))
        self._refresh_saved()

    def _render_diagnosis(self):
        report=self.analysis_report
        i=self.stint_box.current()
        if report is not None and 0<=i<len(report.stints):
            self.diagnosis.configure(text=diagnosis_text(report.stints[i]))
            self._render_garage(report.stints[i])

    def _compare_ab(self):
        self._render_analysis()
        self._clear_ab_result()
        report=self.analysis_report
        if report is None or self.variant_report is None:
            return
        goals=("balanced","pace","consistency","tyre_life")
        try:
            result=compare_stints(report,self.ab_left.current(),self.ab_right.current(),
                count=int(self.ab_count.get()),car_revision=self.ab_revision_var.get(),
                objective=goals[self.ab_goal.current()],confirmed=self.ab_confirmed.get(),
                variant_report=self.variant_report,cross_confirmed=self.cross_confirmed.get())
            self.ab_result.configure(text=result_text(result))
            if result.status in ("descriptive","tradeoff"):
                self.ab_current=result
                self.ab_save.configure(state="normal")
        except (ValueError,IndexError):
            self.ab_result.configure(text="Выберите две разные серии и число кругов от 3 до 8.")

    def _refresh_options(self,loaded=None):
        # Distinct value sets, not distinct observation times. Keep the
        # source occurrences in the original model/archive; only collapse
        # the comparison picker. Do not group synthetic LIVE with archives.
        previous=[]
        for combo in (self.left,self.right):
            index=combo.current()
            previous.append(self.options[index][4] if 0<=index<len(self.options) else None)
        m=self.host.model
        histories=(history for _,history in (self.host.verified_loaded() if loaded is None else loaded))
        choices=comparison_options(m.versions,histories,simulation=m.simulation,live_weekend_key=m.weekend_key)
        self.options=choices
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
        if a[5] and b[5]:
            text=["Одна текущая сессия · сравнение значений"]
        else:
            text=["Совпадение идентификаторов уик-энда" if a[2] and a[2]==b[2]
                  else "Связь сохранённых сессий не подтверждена",
                  "Для оценки эффективности между сессиями необходима сопоставимость болида"]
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

    def _build_briefing(self):
        card=tk.Frame(self.body,bg=SURFACE,padx=12,pady=10)
        card.pack(fill="x",pady=(4,12))
        label(card,"Брифинг инженера",bg=SURFACE,bold=True,size=12).pack(fill="x")
        self.auto_briefing_text=label(card,"",bg=SURFACE,wraplength=680)
        self.auto_briefing_text.pack(fill="x",pady=(4,12))
        label(card,"Дополнительное сравнение A/B",bg=SURFACE,bold=True,size=12).pack(fill="x")
        label(card,"Необязательный разбор сохранённых записей из «Истории». LIVE-рекомендации не требуют этого шага.",
              bg=SURFACE,color=MUTED,wraplength=640).pack(fill="x",pady=4)
        self.briefing_box=ttk.Combobox(card,state="readonly")
        self.briefing_box.pack(fill="x",pady=3)
        self.briefing_box.bind("<<ComboboxSelected>>",lambda e:self._briefing_selection())
        self.briefing_revision=tk.BooleanVar(value=False)
        self.briefing_check=tk.Checkbutton(card,variable=self.briefing_revision,
            text="Подтверждаю актуальность ревизии машины из выбранного эксперимента.",
            command=self._clear_briefing,bg=SURFACE,fg=TEXT,activebackground=SURFACE,
            activeforeground=TEXT,selectcolor=BG,anchor="w",justify="left",wraplength=620)
        self.briefing_check.pack(fill="x")
        actions=tk.Frame(card,bg=SURFACE)
        actions.pack(fill="x",pady=4)
        button(actions,"Обновить эксперименты",self._refresh_briefing_options).pack(side="left")
        button(actions,"Сформировать брифинг",self._generate_briefing).pack(side="left",padx=4)
        self.briefing_text=label(card,"",bg=SURFACE,wraplength=680)
        self.briefing_text.pack(fill="x",pady=5)
        self.briefing_token=None
        self._refresh_briefing_options()

    def _clear_briefing(self):
        self.briefing_token=None
        self.briefing_text.configure(text="Сформируйте брифинг по актуальным данным.")

    def _briefing_selection(self):
        self.briefing_revision.set(False)
        self.briefing_check.configure(state="normal" if self.briefing_box.current()>0 else "disabled")
        self._clear_briefing()

    def _refresh_briefing_options(self):
        try:
            self.briefing_rows=self.host.saved_experiments()
        except Exception:
            self.briefing_rows=()
        names=["Только сводка практики"]
        for i,(_,r,_) in enumerate(self.briefing_rows,1):
            names.append(f"Эксперимент №{i} · A {r.baseline[0].lap}–{r.baseline[-1].lap} / B {r.variant[0].lap}–{r.variant[-1].lap} · {r.context.car_revision}")
        self.briefing_box.configure(values=names)
        self.briefing_box.current(0)
        self._briefing_selection()

    def _generate_briefing(self):
        self._clear_briefing()
        try:
            i=self.briefing_box.current()
            recipe=None if i==0 else self.briefing_rows[i-1][1]
            if i<0:
                return
            # A removed or changed recipe must not remain actionable.
            if recipe is not None and not any(r==recipe for _,r,_ in self.host.saved_experiments()):
                raise ValueError("Experiment unavailable")
            brief,token=self.host.qualifying_briefing(recipe,revision_confirmed=self.briefing_revision.get())
            self.briefing_token=token
            self.briefing_text.configure(text=brief.text)
        except Exception:
            self.briefing_text.configure(text="Брифинг недоступен: исходные записи или LIVE-контекст не подтверждены.")

    def _validate_briefing(self):
        if self.briefing_token is not None and self.host.briefing_inputs()[2]!=self.briefing_token:
            self._clear_briefing()
            self.briefing_revision.set(False)
            self.briefing_text.configure(text="Контекст или исходная запись изменились. Сформируйте брифинг заново.")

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
        if self.tab=="weekend":
            self._validate_briefing()
            self.auto_briefing_text.configure(text=self.host.automatic_weekend_briefing())
        live_text=()
        if self.tab in ("current","weekend"):
            read=getattr(self.host,"live_setup_status",None)
            live=read() if callable(read) else None
            live_text=practice_display(live,context_stage=v.context.get("session_type") if v else None,
                                       simulation=m.simulation)
            if self.tab=="weekend" and live is not None and live.briefing:
                live_text=(*live_text[:2],live_text[2].replace(live.briefing,"").strip())
        sig=(self.tab,status,tuple(data.items()),m.counter,m.owner,live_text,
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
        if self.tab in ("current","weekend"):
            for widget,text in zip((self.live_focus,self.live_progress,self.live_advice),live_text):
                if widget.cget("text")!=text:
                    widget.configure(text=text)
        if self.tab=="current":
            name=f"SETUP №{m.versions[-1].number}" if data else ""
            self.current_title.configure(text=(f"{name} · {len(data)} / 20 · "+
                ("Текущие данные" if status=="live" else "Другой набор → проверка после выезда"
                 if status=="pending" else "Последний сетап · не LIVE")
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
                    label(self.live_history,"Нет данных о сетапах",color=MUTED).pack(fill="x")
                for x in reversed(m.versions[-5:]):
                    card=tk.Frame(self.live_history,bg=SURFACE,padx=10,pady=7)
                    card.pack(fill="x",pady=(0,4))
                    name=f"SETUP №{x.number}"
                    label(card,f"{name}  ·  {x.stage}  ·  {format_session_time(x.game_seconds)}",bg=SURFACE,color=ACCENT,bold=True).pack(fill="x")
                    desc="; ".join(f"{PARAMETERS[k][0]} {format_value(k,a)} → {format_value(k,b)}" for k,a,b in x.changed) or "Исходный сетап"
                    label(card,desc,bg=SURFACE,wraplength=600).pack(fill="x",pady=(3,0))
            if self.archive_open:
                self.history_status.configure(text=self.host.message)
                state="disabled" if self.host.future is not None or not self.record_rows else "normal"
                self.load_button.configure(state=state)
                self.analyze_button.configure(state=state)
                self._render_analysis()
            loaded=self.host.verified_loaded()
            sig=(tuple((r[0],id(h)) for r,h in loaded),m.owner,m.counter,m.weekend_key)
            if sig!=self.last_history_signature:
                self.last_history_signature=sig
                self._refresh_options(loaded)
        else:
            if v:
                schedule=v.context.get("schedule",())
                stage=v.context.get("session_type")
                texts=[f"Формат: "+{"sprint":"Спринт","standard":"Стандартный","unknown":"Неизвестно"}[v.format],
                       "Идентификаторы уик-энда: "+("получены" if v.key else "не подтверждены"),
                       "Комплектация болида (R&D): нет подтверждения из UDP"]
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


