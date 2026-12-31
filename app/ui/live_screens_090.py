"""ARE 0.9 independent LIVE and Peloton views.

No network reads, no profile access and no Tk calls from background threads.
The host owns the single polling timer and gives verified view models.
"""
from collections import deque
from dataclasses import replace
import tkinter as tk
import time
from tkinter import ttk

from ui.design_system import PALETTE
from ui.section_registry_090 import Section090
from engineer_conversation import EngineerConversation, RadioEntry
from engineer_voice import LocalRadioVoice
from live_race_context import LiveRaceContext
from live_setup_advisor import safe_radio_window, practice_radio_context
from ui.live_engineer_screen import LiveEngineerScreen
from live_presenters_090 import project_live, _time
from ui.car_schematic_090 import CarSchematic090, wheel_fields, text_value

BG = PALETTE["canvas"]
SURFACE = PALETTE["surface"]
FG = PALETTE["text"]
MUTED = PALETTE["muted"]


class RaceControl090(tk.Frame):
    """LIVE driver dashboard with a car-centric telemetry composition.

    The vector car is a portable interim fallback for the approved photoreal
    asset, while live numbers are actual widgets (not flattened screenshots).
    """

    FIELDS = (
        ("speed", "СКОРОСТЬ", "км/ч"),
        ("gear", "ПЕРЕДАЧА", ""),
        ("rpm", "ОБОРОТЫ", "об/мин"),
        ("position", "ПОЗИЦИЯ", ""),
        ("lap", "КРУГ", ""),
        ("lastlap", "ПРЕДЫДУЩИЙ КРУГ", ""),
        ("current", "ТЕКУЩЕЕ ВРЕМЯ", ""),
        ("ers", "ЗАРЯД ERS", "%"),
        ("fuel", "ТОПЛИВО", "кг"),
        ("reserve", "ЗАПАС ТОПЛИВА", "кр."),
    )

    def __init__(self, master):
        super().__init__(master, bg=BG)
        tk.Label(self, text="LIVE  /  ПАНЕЛЬ ПИЛОТА",
                 fg=FG, bg=BG, font=("Segoe UI", 18, "bold"),
                 anchor="w").pack(fill="x", pady=(5, 12))
        self.state = tk.Label(self, text="Ожидание UDP", fg=MUTED, bg=BG,
                              anchor="w", font=("Segoe UI", 11))
        self.state.pack(fill="x", pady=(0, 10))
        self.layout = tk.Frame(self, bg=BG)
        self.layout.pack(fill="both", expand=True)
        self.layout.columnconfigure(0, weight=7, minsize=350)
        self.layout.columnconfigure(1, weight=6, minsize=350)
        self.layout.rowconfigure(0, weight=1)
        self.car_view = CarSchematic090(self.layout)
        self.car_view.on_selection = self._on_wheel_focus
        self._latest_car = {}
        self.car_view.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        right = tk.Frame(self.layout, bg=BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.values = {}
        # Grouped, space-efficient instrumental telemetry; car visualization
        # occupies the larger half, replacing 15 equal rectangular tiles.
        for col in range(3):
            right.columnconfigure(col, weight=1, uniform="telemetry")
        groups = (
            (("speed", 0), ("gear", 1), ("rpm", 2)),
            (("position", 0), ("lap", 1)),
            (("lastlap", 0), ("current", 1)),
            (("ers", 0), ("fuel", 1), ("reserve", 2)),
        )
        fields = {key: (title, unit) for key, title, unit in self.FIELDS}
        for row, group in enumerate(groups):
            right.rowconfigure(row, weight=1)
            for key, col in group:
                title, unit = fields[key]
                colspan = 2 if key == "current" else 1
                card = tk.Frame(right, bg=SURFACE, highlightthickness=1,
                                highlightbackground=PALETTE["divider"])
                card.grid(row=row, column=col, columnspan=colspan,
                          sticky="nsew", padx=4, pady=4)
                tk.Label(card, text=title, fg=MUTED, bg=SURFACE,
                         font=("Segoe UI", 9, "bold"),
                         anchor="w").pack(fill="x", padx=10, pady=(13, 4))
                value = tk.Label(card, text="—",
                                 fg=PALETTE["accent"] if key == "current" else FG,
                                 bg=SURFACE,
                                 font=("Segoe UI", 16, "bold"),
                                 anchor="w")
                value.pack(fill="x", padx=10, pady=(0, 10))
                self.values[key] = (value, unit)
        tyre_title = tk.Label(right, text="ШИНЫ  /  ДАННЫЕ ЧЕТЫРЁХ КОЛЁС",
                              fg=PALETTE["accent"], bg=BG,
                              font=("Segoe UI", 11, "bold"),
                              anchor="w")
        tyre_title.grid(row=4, column=0, columnspan=3,
                        sticky="ew", padx=5, pady=(7, 2))
        right.rowconfigure(4, weight=0)
        self.tyre_summary = tk.Label(
            right, text="Состав: — · Возраст: —",
            fg=FG, bg=SURFACE, anchor="w", justify="left",
            font=("Segoe UI", 11), padx=12, pady=12)
        self.tyre_summary.grid(row=5, column=0, columnspan=3,
                               sticky="ew", padx=4, pady=4)
        # Live four-wheel detail table; unlike a flattened mockup, every
        # measurement is a real widget updated from the validated presenter.
        self.tyre_rows = {}
        table = tk.Frame(right, bg=SURFACE, highlightthickness=1,
                         highlightbackground=PALETTE["divider"])
        table.grid(row=6, column=0, columnspan=3, sticky="nsew",
                   padx=4, pady=(4, 0))
        for col, title in enumerate(("Колесо", "Износ", "Поверхн.", "Внутри")):
            table.columnconfigure(col, weight=1)
            tk.Label(table, text=title, fg=MUTED, bg=SURFACE,
                     font=("Segoe UI", 9, "bold"),
                     anchor="w").grid(row=0, column=col, sticky="ew",
                                     padx=7, pady=(9, 5))
        for index, wheel in enumerate(("ПЛ", "ПП", "ЗЛ", "ЗП"), start=1):
            labels = []
            for col in range(4):
                cell = tk.Label(table, text=wheel if col == 0 else "—",
                                fg=FG, bg=SURFACE, anchor="w",
                                font=("Segoe UI", 10), padx=7, pady=4)
                cell.grid(row=index, column=col, sticky="ew")
                labels.append(cell)
            self.tyre_rows[wheel] = tuple(labels)
        self._on_wheel_focus(None)

    def _on_wheel_focus(self, selected):
        self.car_view.select_wheel(selected)
        for wheel, labels in self.tyre_rows.items():
            for cell in labels:
                cell.configure(bg=PALETTE["accent_soft"] if selected == wheel
                               else SURFACE)

    def render(self, model, *, simulated=False):
        if model.get("source") != "live-f1-25":
            self.state.configure(
                text="СИМУЛЯЦИЯ · нет тестового потока"
                if simulated else "Нет подтверждённой LIVE-телеметрии")
            data = {}
        else:
            self.state.configure(
                text="СИМУЛЯЦИЯ · искусственные данные F1 25"
                if simulated else "LIVE · измеренные данные F1 25")
            data = model.get("car", {})
        self.car_view.render(data)
        for key, (widget, unit) in self.values.items():
            value = data.get(key)
            if value is None:
                out = "—"
            elif key in ("lastlap", "current"):
                out = _time(value)
            elif isinstance(value, float):
                out = f"{value:.2f}"
            else:
                out = str(value)
            widget.configure(text=out + (f" {unit}" if out != "—" and unit else ""))
        compound = data.get("compound") or "—"
        age = data.get("age")
        self.tyre_summary.configure(
            text=f'Состав: {compound}  ·  Возраст: {age if age is not None else "—"} кр.')
        self._latest_car = data
        for info in wheel_fields(data):
            label, wear_cell, surface_cell, inner_cell = self.tyre_rows[info["label"]]
            wear_cell.configure(text=text_value(info["wear"], suffix=" %"))
            surface_cell.configure(text=text_value(info["surface"], places=0, suffix=" °C"))
            inner_cell.configure(text=text_value(info["inner"], places=0, suffix=" °C"))


class Peloton090(tk.Frame):
    """Live classified timing; stable car identity across reordered frames."""

    COLUMNS = ("pos", "name", "lap", "gap", "leader", "last", "tyre", "age")
    HEADINGS = ("P", "Пилот", "Круг", "До впереди", "До лидера",
                "Круг, время", "Шины", "Возраст")

    def __init__(self, master):
        super().__init__(master, bg=BG)
        tk.Label(self, text="LIVE TIMING  /  ПЕЛОТОН",
                 fg=FG, bg=BG, font=("Segoe UI", 18, "bold"),
                 anchor="w").pack(fill="x", pady=(5, 12))
        self.state = tk.Label(self, text="Ожидание UDP", fg=MUTED, bg=BG,
                              anchor="w", font=("Segoe UI", 11))
        self.state.pack(fill="x", pady=(0, 10))
        self._session = None
        self._items = {}
        self._details = {}
        style = ttk.Style(self)
        # Namespaced: do not modify native Treeview defaults used elsewhere.
        style.configure("ARE090.Treeview", background=SURFACE,
                        fieldbackground=SURFACE, foreground=FG,
                        rowheight=27, borderwidth=0,
                        font=("Segoe UI", 10))
        style.configure("ARE090.Treeview.Heading",
                        background=PALETTE["surface_raised"],
                        foreground=FG, font=("Segoe UI", 10, "bold"),
                        relief="flat")
        style.map("ARE090.Treeview",
                  background=[("selected", PALETTE["accent_soft"])],
                  foreground=[("selected", FG)])
        wrap = tk.Frame(self, bg=SURFACE, highlightthickness=1,
                        highlightbackground=PALETTE["divider"])
        wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(wrap, columns=self.COLUMNS, show="headings",
                                 selectmode="browse", height=14,
                                 style="ARE090.Treeview")
        for key, title in zip(self.COLUMNS, self.HEADINGS):
            self.tree.heading(key, text=title)
            self.tree.column(key, width=190 if key == "name" else 92,
                             anchor="w", stretch=key == "name")
        scrollbar = ttk.Scrollbar(wrap, orient="vertical",
                                  command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.tag_configure("player", background=PALETTE["accent_soft"])
        self.details_label = tk.Label(self, text="Выберите пилота в таблице",
                                      fg=MUTED, bg=BG, anchor="w",
                                      font=("Segoe UI", 10),
                                      pady=9)
        self.details_label.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

    def _on_select(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            self.details_label.configure(text="Выберите пилота в таблице")
            return
        item = self._details.get(selection[0])
        if item is None:
            self.details_label.configure(text="Нет данных выбранного пилота")
            return
        driver = item["name"]
        self.details_label.configure(
            text=(f'{driver} · P{item["pos"]} · круг {item["lap"]} · '
                  f'до лидера {item["leader"]} · {item["tyre"]} · '
                  f'возраст {item["age"] if item["age"] is not None else "—"} кр.'))

    def render(self, model, *, simulated=False):
        if model.get("source") != "live-f1-25":
            self.state.configure(
                text="СИМУЛЯЦИЯ · нет тестовых данных пелотона"
                if simulated else "Нет подтверждённых данных пелотона")
            self._session = None
            self._details.clear()
            for iid in self.tree.get_children():
                self.tree.delete(iid)
            self._on_select()
            return

        rows = model.get("peloton", ())
        identity = model.get("identity")
        session = identity[0] if isinstance(identity, (tuple, list)) and identity else None
        if session != self._session:
            # Never keep another race's selection, even if car indices match.
            self._session = session
            self.tree.selection_remove(*self.tree.selection())
            self._details.clear()
            for iid in self.tree.get_children():
                self.tree.delete(iid)
        self.state.configure(
            text=(f"СИМУЛЯЦИЯ · синтетические участники: {len(rows)}"
                  if simulated else
                  f"LIVE · подтверждённые участники: {len(rows)}"))
        selected = self.tree.selection()
        selected_id = selected[0] if selected else None
        incoming = set()
        for index, item in enumerate(rows):
            # Stable, bounded identity supplied by the validated presenter.
            car_index = item.get("car_index")
            if type(car_index) is not int or not 0 <= car_index < 24:
                continue
            iid = f"car-{car_index}"
            incoming.add(iid)
            values = (item["pos"], item["name"], item["lap"],
                      item["gap"], item["leader"], item["last"],
                      item["tyre"], item["age"] if item["age"] is not None else "—")
            tags = ("player",) if item["player"] else ()
            if self.tree.exists(iid):
                if tuple(str(v) for v in self.tree.item(iid, "values")) != tuple(str(v) for v in values):
                    self.tree.item(iid, values=values, tags=tags)
                else:
                    self.tree.item(iid, tags=tags)
                self.tree.move(iid, "", index)
            else:
                self.tree.insert("", index, iid=iid, values=values, tags=tags)
            self._details[iid] = item
        for iid in tuple(self.tree.get_children()):
            if iid not in incoming:
                self.tree.delete(iid)
                self._details.pop(iid, None)
        if selected_id is not None and self.tree.exists(selected_id):
            self.tree.selection_set(selected_id)
        self._on_select()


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
        self._engineer_views=[]
        self._radio=EngineerConversation()
        # Compatibility alias for existing G4 tests and QA inspection.
        self._engineer_feed=self._radio.feed
        self._voice=LocalRadioVoice(enabled=not self.simulation)
        self._voice_enabled=self._voice.enabled
        self._voice_test_sequence=0
        self._voice_owner=None
        self._setup_announced=deque(maxlen=128)
        self._setup_pending=None
        self._race_context=LiveRaceContext()
        def engineer(parent):
            screen=LiveEngineerScreen(
                parent, on_voice_change=self._change_voice,
                on_voice_test=self._test_radio_voice,
                on_ai_change=self._change_local_ai if not self.simulation else None)
            screen.set_voice(self._voice_enabled)
            screen.set_voice_backend(self._voice.backend)
            read_ai=getattr(self.service,"local_ai_status",None)
            screen.set_local_ai_status(read_ai() if callable(read_ai) else None)
            self._engineer_views.append(screen)
            return screen
        def race(parent):
            screen=RaceControl090(parent)
            self._widgets.append(screen)
            return screen
        def peloton(parent):
            screen=Peloton090(parent)
            self._widgets.append(screen)
            return screen
        # Mount the car/HUD in its OWN first-class LIVE RACE section.
        # 'overview' is the separate Replay analytics/dashboard route and
        # must never be overwritten by the LIVE renderer.
        shell.register_screen("live_race",race)
        shell.add_section(Section090("peloton","Пелотон","profiles",peloton))
        shell.add_section(Section090("live_analytics", "LIVE ANALYTICS", "live_analytics", engineer), position=1)

    def _change_local_ai(self,enabled):
        setter=getattr(self.service,"set_local_ai_enabled",None)
        if callable(setter) and not self.simulation:
            setter(enabled)

    def _change_voice(self, enabled):
        self._voice_enabled=bool(enabled)
        self._voice.set_enabled(self._voice_enabled)
        return True

    def _test_radio_voice(self):
        # Explicit manual audio probe. Not race advice; never logged as
        # telemetry or written to user recording data.
        if self._closed or not self._voice.enabled or self.simulation:
            return False
        self._voice.retry_component()
        self._voice_test_sequence += 1
        return self._voice.submit(RadioEntry(
            sequence=self._voice_test_sequence, created_at=time.monotonic(),
            lap=None, session_key="LOCAL-TTS-TEST", profile_key="LOCAL-TTS-TEST",
            code="VOICE_TEST", text="Проверка связи. Инженер на связи.",
            evidence=(), priority=2, simulation=False))

    def publish_setup_trial(self, proposal, validator):
        """Explicit verified garage proposal; common transcript and existing voice."""
        if self._closed or self.simulation or not callable(validator):
            return False
        try:
            if validator() is not True:
                return False
            c=proposal.confirmation
            from setup_recommendation_gate import trial_radio_payload
            payload=trial_radio_payload(proposal)
            if payload is None:
                return False
            text,evidence=payload
            entry=self._radio.setup_trial(profile_id=c.profile_id,session_uid=c.session_uid,
                player_index=c.player_index,generation=c.generation,now=time.monotonic(),
                text=text,evidence=evidence,
                validator=validator)
            if entry is None:
                return False
            capture=getattr(self.service,"capture_radio",None)
            if callable(capture):
                capture(entry)
            self._voice.submit(entry,validator=validator)
            return True  # transcript accepted; playing audio is not guaranteed
        except (ValueError,TypeError,RuntimeError,OSError):
            return False

    def _maybe_setup_check(self,now,facts):
        service=self.service
        read=getattr(service,"latest_setup_status",None)
        if self.simulation or not callable(read) or not facts:
            return
        state=read()
        # The asynchronous worker can publish a newer timestamp between
        # the UI's facts snapshot and this read. Use the latest observed
        # time within one UI tick, not a negative traffic age.
        if state is not None and 0<state.updated_at-now<=.25:
            now=state.updated_at
        if state is None:
            # A transient unavailable snapshot cannot create a second
            # transcript for the same observation when telemetry returns.
            return state

        def matches(current,advice):
            if current is None:
                return False
            return any(a is not None and a.owner==advice.owner and a.key==advice.key and a.text==advice.text
                       for a in (current.advice,current.ai_advice))

        def guard_for(advice):
            def valid():
                # A late AI answer is a separate message, never supersedes a
                # queued factual report. Real session/setup changes still revoke.
                if self._closed or self.service is not service:
                    return False
                current=read(check_profile=False)
                return matches(current,advice)
            return valid

        pending=getattr(self,"_setup_pending",None)
        if pending is not None:
            key,entry=pending
            delivery=self._voice.setup_delivery(entry)
            active=next((a for a in (state.advice,state.ai_advice)
                         if a is not None and a.key==key and a.text==entry.text
                         and a.owner==getattr(self,"_setup_pending_owner",a.owner)),None)
            if delivery in ("played","uncertain"):
                # A started request is NOT confirmation. An uncertain
                # playback is terminal for deduplication, but not success.
                self._setup_announced.append(key)
                self._setup_pending=None
            elif active is None:
                self._setup_pending=None
            else:
                if delivery in (None,"dropped") and now>=getattr(self,"_setup_retry_at",0):
                    # A verified pre-play failure can be retried, without
                    # duplicating its transcript. Back off on a broken audio backend.
                    if getattr(self,"_setup_retry_count",0)<3:
                        self._setup_retry_count=getattr(self,"_setup_retry_count",0)+1
                        self._setup_retry_at=now+8.
                        self._voice.submit(replace(entry,created_at=now),validator=guard_for(active))
                return state

        choices=tuple(a for a in (state.advice,state.ai_advice)
                      if a is not None and a.key not in self._setup_announced)
        # A verified box/garage instruction or measured result is a driver
        # action, not another ordinary progress report. Preserve an active
        # transcript, but choose actions ahead of unspoken generic pace.
        choices=sorted(choices,key=lambda a: (-2 if "practice_resource_box" in a.evidence else
                     -1 if "practice_stint_box" in a.evidence else
                     0 if ":garage:" in a.code else
                     1 if a.kind in ("result","test") else
                     2 if a.code in ("practice_briefing","qualifying_briefing") or a.code.startswith("driver_check:") or "practice_stint" in a.evidence else 3))
        advice=next(iter(choices),None)
        if advice is None:
            return state
        candidate=replace(state,advice=advice)
        if not practice_radio_context(candidate,facts,now):
            return state
        # A factual observation may synthesize before the straight. Actual
        # playback is still checked by voice against fresh driving controls.
        if advice.kind=="test" and not safe_radio_window(candidate,facts,now):
            advice=next((a for a in choices if a.kind!="test"),None)
            if advice is None:
                return state
            candidate=replace(state,advice=advice)
            if not practice_radio_context(candidate,facts,now):
                return state
        valid=guard_for(advice)
        entry=self._radio.setup_check(advice,now=now,validator=valid)
        if entry is not None:
            self._setup_pending=(advice.key,entry)
            self._setup_pending_owner=advice.owner
            self._setup_retry_count=0
            self._setup_retry_at=now+8.
            capture=getattr(service,"capture_radio",None)
            if callable(capture):
                capture(entry)
            self._voice.submit(entry,validator=valid)
        return state

    def start(self):
        if self._closed:
            raise RuntimeError("LIVE screens already closed")
        if self._timer is None:
            self._voice.warmup()
            self._timer=self.shell.after(self.interval_ms,self._tick)

    def _tick(self):
        self._timer=None
        if self._closed:
            return
        try:
            model=project_live(self.service.latest())
            # The verified facts projection belongs to ProductionLive090.
            # An unowned preview service cannot fabricate profile identity.
            read_facts=getattr(self.service, "latest_facts", None)
            facts=read_facts() if callable(read_facts) else ()
            if model.get("source") != "live-f1-25":
                facts=()
            now=time.monotonic()
            context_state=self._race_context.update(facts, now=now)
            # Queued advice from a disconnected or previous session must
            # never be spoken during a new driver's run.
            owners={(f.profile_key, f.session_key) for f in facts}
            voice_owner=next(iter(owners)) if len(owners)==1 else None
            if voice_owner != self._voice_owner:
                if self._voice_owner is not None:
                    self._voice.cancel_pending()
                self._voice_owner=voice_owner
            # Exactly the same owned message stream feeds text and audio.
            published=self._radio.update(
                facts, now=now, context_state=context_state, simulation=self.simulation)
            self._voice.refresh(facts)
            practice_state=None
            if not self.simulation:
                capture_radio = getattr(self.service, "capture_radio", None)
                for entry in published:
                    if callable(capture_radio):
                        capture_radio(entry)
                    self._voice.submit(entry)
                practice_state=self._maybe_setup_check(now,facts)
            for view in self._engineer_views[:]:
                if not view.winfo_exists():
                    self._engineer_views.remove(view)
                else:
                    view.render_engineer(tuple(self._radio.entries),
                                         live=bool(facts), simulation=self.simulation,
                                         now=now)
                    view.set_voice_backend(self._voice.backend)
                    view.set_voice_error(self._voice.error)
                    view.set_component_status(self._voice.component_status)
                    set_practice=getattr(view,"set_practice_status",None)
                    if callable(set_practice):
                        set_practice(practice_state)
                    set_delivery=getattr(view,"set_practice_delivery",None)
                    if callable(set_delivery):
                        set_delivery(self._voice.practice_delivery(practice_state.owner if practice_state else None))
                    read_ai=getattr(self.service,"local_ai_status",None)
                    set_ai=getattr(view,"set_local_ai_status",None)
                    if callable(set_ai):
                        set_ai(read_ai() if callable(read_ai) else None)
            for view in self._widgets[:]:
                if not view.winfo_exists():
                    self._widgets.remove(view)
                else:
                    view.render(model,simulated=self.simulation)
        except (OSError,ValueError,TypeError,RuntimeError,tk.TclError):
            self._voice.cancel_pending()
            self._radio.update((), now=time.monotonic(), simulation=self.simulation)
            self._race_context.reset("host-error")
            for view in self._engineer_views[:]:
                if view.winfo_exists():
                    view.render_engineer(tuple(self._radio.entries), live=False,
                                         simulation=self.simulation)
                    set_practice=getattr(view,"set_practice_status",None)
                    if callable(set_practice):
                        set_practice(None)
                    set_delivery=getattr(view,"set_practice_delivery",None)
                    if callable(set_delivery):
                        set_delivery("")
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
        self._engineer_views.clear()
        self._radio.reset()
        self._voice.close()
        self._race_context.reset("closed")
