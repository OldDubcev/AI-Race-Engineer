"""G3.3B Replay Studio composition.

This module only creates Tk widgets on the UI thread. The ReplaySession
remains owned by OwnedReplayHost090, and verified telemetry remains worker
produced. Visual layout can evolve independently of the transport.
"""
import tkinter as tk
from tkinter import ttk

from ui.design_system import PALETTE
from ui.assets_090 import asset_file
from ui.replay_charts_090 import ReplayCharts090
from replay_events_090 import EVENT_LABELS_090, JOURNAL_EVENT_CODES_090


def _text(parent, value, *, size=10, color="text", bold=False, bg="surface",
          padx=0, pady=0):
    return tk.Label(parent, text=value, bg=PALETTE[bg], fg=PALETTE[color],
                    font=("Segoe UI", size, "bold" if bold else "normal"),
                    anchor="w", padx=padx, pady=pady)


def _button(parent, text, command, *, strong=False):
    return tk.Button(
        parent, text=text, command=command, bd=0, relief="flat",
        bg=PALETTE["accent_soft"] if strong else PALETTE["surface_raised"],
        fg=PALETTE["text"], activebackground=PALETTE["accent"],
        activeforeground=PALETTE["canvas"], padx=14, pady=9,
        cursor="hand2", font=("Segoe UI", 10, "bold" if strong else "normal"))


def mount_replay_studio_090(panel, *, on_back):
    """Build the SINGLE canonical Studio view and all its legacy UI handles."""
    clean = panel.clean
    canvas_color = PALETTE["canvas"]
    surface = PALETTE["surface"]
    topbar = tk.Frame(panel, bg=canvas_color)
    topbar.pack(fill="x", pady=(5, 3))
    _text(topbar, "REPLAY STUDIO" if clean else "REPLAY / ДИАГНОСТИКА",
          size=21, bold=True, bg="canvas").pack(side="left")
    # Leave replay navigation outside the playback controls.
    panel.back_button = _button(
        topbar, "← К списку записей", on_back)
    panel.back_button.pack(side="right", padx=(14, 0))
    panel.qa_copy_button = _button(
        topbar, "Скопировать QA", panel._copy_qa_diagnostics)
    panel.qa_copy_button.pack(side="right", padx=(8, 0))
    panel.radio_button = _button(topbar, "Радио инженера", panel._show_radio_journal)
    panel.radio_button.configure(state="disabled")
    if clean:
        panel.radio_button.pack(side="right", padx=(8, 0))
    panel.session_heading = _text(
        panel, "Сессия не определена · Трасса не определена",
        size=14, bold=True, bg="canvas")
    panel.session_heading.pack(fill="x", pady=(3, 5))
    identity_row = tk.Frame(panel, bg=canvas_color)
    identity_row.pack(fill="x", pady=(0, 7))
    panel.driver_heading = _text(
        identity_row, "Пилот: Не определено", color="muted", bg="canvas")
    panel.driver_heading.pack(side="left", padx=(0, 23))
    panel.team_heading = _text(
        identity_row, "Команда: Не определено", color="muted", bg="canvas")
    panel.team_heading.pack(side="left")
    panel.identity_status = _text(
        panel, "Проверка данных участников…",
        size=9, color="muted", bg="canvas")
    panel.identity_status.pack(fill="x", pady=(0, 5))
    panel._session_context = None
    panel.info = _text(panel, "Проверка записи…", color="muted", bg="canvas")
    panel.info.pack(fill="x", pady=(0, 9))

    # One scrollable Studio workspace; no independent screen or worker.
    container = tk.Frame(panel, bg=canvas_color)
    container.pack(fill="both", expand=True)
    panel.workspace_canvas = tk.Canvas(
        container, bg=canvas_color, highlightthickness=0, bd=0)
    bar = ttk.Scrollbar(container, orient="vertical",
                        command=panel.workspace_canvas.yview)
    panel.workspace_canvas.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    panel.workspace_canvas.pack(side="left", fill="both", expand=True)
    panel.workspace_frame = tk.Frame(panel.workspace_canvas, bg=canvas_color)
    panel._workspace_id = panel.workspace_canvas.create_window(
        (0, 0), window=panel.workspace_frame, anchor="nw")
    panel.workspace_frame.bind(
        "<Configure>", lambda _: panel.workspace_canvas.configure(
            scrollregion=panel.workspace_canvas.bbox("all")))
    panel.workspace_canvas.bind("<Configure>", panel._workspace_resize)

    # Top row: one wide measured telemetry chart + one compact car card.
    workspace = panel.workspace_frame
    workspace.grid_columnconfigure(0, weight=3)
    workspace.grid_columnconfigure(1, weight=1)
    panel._main_column = tk.Frame(workspace, bg=canvas_color)
    panel._side_column = tk.Frame(workspace, bg=canvas_color)
    panel._main_column.grid(row=0, column=0, sticky="new", padx=(0, 10))
    panel._side_column.grid(row=0, column=1, sticky="new")
    panel._narrow_layout = False
    panel.chart = None
    if clean:
        panel.chart = ReplayCharts090(
            panel._main_column,
            on_seek=lambda t: panel._request_seek(
                t, reason="выбор момента на графике"))
        panel.chart.pack(fill="x")
    else:
        _text(panel._main_column, "RAW предназначен только для внутренней QA-диагностики",
              color="muted", bg="canvas").pack(fill="x")

    car = tk.Frame(panel._side_column, bg=surface, highlightthickness=1,
                   highlightbackground=PALETTE["divider"])
    car.pack(fill="x", ipadx=3, ipady=3)
    _text(car, "АВТОМОБИЛЬ", size=12, bold=True,
          padx=15, pady=12).pack(fill="x")
    panel.metrics = tk.Frame(car, bg=surface)
    panel.metrics.pack(fill="x", padx=8)
    panel.readouts = {}
    for i, (key, title, unit) in enumerate((
        ("speed", "СКОРОСТЬ", "км/ч"),
        ("gear", "ПЕРЕДАЧА", ""),
        ("rpm", "ОБОРОТЫ", "об/мин"),
        ("lap", "КРУГ", ""),
        ("ers", "ERS", "%"),
        ("fuel", "ТОПЛИВО", "кг"),
    )):
        item = tk.Frame(panel.metrics, bg=surface)
        item.grid(row=i//2, column=i%2, sticky="new", padx=7, pady=(4, 9))
        panel.metrics.columnconfigure(i % 2, weight=1)
        _text(item, title, size=9, color="muted").pack(fill="x")
        value = _text(item, "—", size=15, bold=True)
        value.pack(fill="x", pady=(3, 0))
        panel.readouts[key] = (value, unit)

    # Compact Active Aero belongs to the vehicle card, not to the journal.
    tk.Frame(car, bg=PALETTE["divider"], height=1).pack(
        fill="x", padx=12, pady=(4, 8))
    aero = tk.Frame(car, bg=PALETTE["surface_raised"])
    aero.pack(fill="x", padx=12, pady=(4, 12))
    head = tk.Frame(aero, bg=PALETTE["surface_raised"])
    head.pack(fill="x", padx=8, pady=(7, 0))
    panel.aero_heading = _text(
        head, "ACTIVE AERO", size=11, color="accent",
        bold=True, bg="surface_raised")
    panel.aero_heading.pack(side="left")
    panel.aero_status = _text(
        head, "—", size=13, bold=True, bg="surface_raised")
    panel.aero_status.pack(side="right")
    panel.aero_caption = _text(
        aero, "Нет достоверных данных", size=9,
        color="muted", bg="surface_raised")
    panel.aero_caption.pack(fill="x", padx=8, pady=(0, 2))
    panel.aero_availability = _text(
        aero, "Доступность: не определена", size=8,
        color="muted", bg="surface_raised")
    panel.aero_availability.pack(fill="x", padx=8, pady=(0, 8))
    # Compatibility handle: formerly an oversized separate switch-history.
    panel.aero_switch = panel.aero_availability

    # Full-width chronology: timeline = sole VISIBLE scrub/seek bar.
    chronology = tk.Frame(workspace, bg=surface, highlightthickness=1,
                          highlightbackground=PALETTE["divider"])
    panel.chronology_card = chronology
    chronology.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
    title = tk.Frame(chronology, bg=surface)
    title.pack(fill="x", padx=17, pady=(13, 5))
    _text(title, "ХРОНОЛОГИЯ ГОНКИ", size=12,
          bold=True).pack(side="left")
    _text(title, "Игровое время после Flashback", color="muted",
          size=9).pack(side="right")
    panel._timeline_model = None
    panel._timeline_position = 0.0
    panel._timeline_width = 0
    panel.timeline = tk.Canvas(chronology, height=76, bg=surface,
                               bd=0, highlightthickness=0,
                               cursor="hand2")
    panel.timeline.pack(fill="x", padx=14, pady=(4, 1))
    panel.timeline.bind("<Configure>", panel._timeline_resize)
    panel.timeline.bind("<Button-1>", panel._timeline_click)
    panel.timeline.configure(takefocus=1)
    panel.timeline.bind(
        "<Left>", lambda _e: panel._request_seek(
            max(0.0, panel.transport.clock.seconds-5.0),
            reason="назад на 5 секунд"))
    panel.timeline.bind(
        "<Right>", lambda _e: panel._request_seek(
            min(panel.transport.duration_seconds,
                panel.transport.clock.seconds+5.0),
            reason="вперёд на 5 секунд"))
    panel.timeline.bind(
        "<Home>", lambda _e: panel._request_seek(0., reason="к старту"))
    panel.timeline.bind(
        "<End>", lambda _e: panel._request_seek(
            panel.transport.duration_seconds, reason="к финишу"))

    # Internal compatibility/readback for worker/test code. Not a second
    # visible progress bar; the player above is the sole public scrubber.
    panel.scale = ttk.Scale(panel, from_=0, to=1, orient="horizontal")
    panel.scale.bind("<ButtonPress-1>", panel._drag_begin)
    panel.scale.bind("<ButtonRelease-1>", panel._drag_end)
    controls = tk.Frame(chronology, bg=surface)
    controls.pack(fill="x", padx=14, pady=(3, 12))
    panel._control_atlas = tk.PhotoImage(
        master=panel, file=str(asset_file("replay_controls")))
    panel._control_images = {}
    for name, x in (("play", 0), ("pause", 48)):
        photo = tk.PhotoImage(master=panel, width=48, height=48)
        panel.tk.call(str(photo), "copy", str(panel._control_atlas),
                      "-from", x, 0, x+48, 48, "-to", 0, 0)
        panel._control_images[name] = photo
    panel.play_button = tk.Button(
        controls, image=panel._control_images["play"],
        text=" Пуск", compound="left", command=panel._toggle,
        state="disabled", bg=surface, fg=PALETTE["text"],
        activebackground=PALETTE["surface_raised"],
        activeforeground=PALETTE["text"], relief="flat", bd=0,
        highlightthickness=0, cursor="hand2",
        font=("Segoe UI", 11, "bold"))
    panel.play_button.pack(side="left")
    # Back navigation lives in the page header, never in the player.
    speeds = (0.5, 1.0, 2.0, 4.0)
    panel.speed = ttk.Combobox(
        panel, state="readonly", width=5,
        values=("0.5×", "1×", "2×", "4×"))
    panel.speed.current(speeds.index(panel.transport.clock.speed))
    panel.speed.bind("<<ComboboxSelected>>", panel._change_speed)
    panel.speed_button = _button(
        controls, f"{panel.transport.clock.speed:g}×", panel._cycle_speed)
    panel.speed_button.pack(side="left", padx=(12, 0))
    panel.timeline_time = _text(controls, "00:00 / —",
                                size=12, bold=True)
    panel.timeline_time.pack(side="right", padx=(0, 5))

    # Verified event feed: two primary modes linked to this one timeline.
    journal = tk.Frame(workspace, bg=surface, highlightthickness=1,
                       highlightbackground=PALETTE["divider"])
    panel.journal_card = journal
    journal.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 16))
    journal_header = tk.Frame(journal, bg=surface)
    journal_header.pack(fill="x", padx=17, pady=(12, 6))
    _text(journal_header, "СОБЫТИЯ ГОНКИ", size=12,
          bold=True).pack(side="left")
    panel.journal_timestamp = _text(
        journal_header, "На момент 00:00", size=9, color="muted")
    panel.journal_timestamp.pack(side="right")
    choices = tk.Frame(journal, bg=surface)
    choices.pack(fill="x", padx=17, pady=(3, 7))
    panel.event_mode_last = _button(
        choices, "Последние 40", lambda: panel._select_event_mode("last40"),
        strong=True)
    panel.event_mode_last.pack(side="left")
    panel.event_mode_important = _button(
        choices, "Только важные", lambda: panel._select_event_mode("important"))
    panel.event_mode_important.pack(side="left", padx=(8, 0))
    panel.event_search_toggle = _button(
        choices, "Поиск по всей истории",
        lambda: panel._toggle_event_search())
    panel.event_search_toggle.pack(side="right")
    panel._event_mode = "last40"
    panel._event_follow = True
    panel._event_signature = None
    panel._event_current_position = 0.0
    panel._event_page = 0
    panel._event_origin = 0.0
    panel._event_catalog = None
    panel._visible_event_rows = ()
    panel._journal_detail = False
    panel._journal_search = ""
    panel._journal_codes = None

    # Advanced search is intentionally secondary, not the 84-page default.
    panel.advanced_events = tk.Frame(journal, bg=surface)
    panel.event_filter = ttk.Combobox(
        panel, state="readonly", width=16,
        values=("Все сообщения",) + tuple(
            code for code in EVENT_LABELS_090 if code in JOURNAL_EVENT_CODES_090))
    panel.event_filter.current(0)
    panel.event_filter.bind("<<ComboboxSelected>>", panel._filter_events)
    panel.event_category = tk.Menubutton(
        panel.advanced_events, text="Все категории ▾", relief="flat", bd=0,
        bg=PALETTE["surface_raised"], fg=PALETTE["text"],
        activebackground=PALETTE["accent_soft"],
        activeforeground=PALETTE["text"],
        font=("Segoe UI", 10, "bold"), padx=12, pady=8)
    menu = tk.Menu(panel.event_category, tearoff=0,
                   bg=PALETTE["surface"], fg=PALETTE["text"])
    for label, codes in (
        ("Все категории", None), ("Обгоны", ("OVTK",)),
        ("Пит-стопы", ("PIT_STOP",)),
        ("Инциденты и штрафы", ("COLL", "PENA", "RTMT", "SCAR")),
        ("Итоги сессии", ("CHQF", "SEND", "RCWN")),
    ):
        menu.add_command(label=label, command=lambda name=label, types=codes:
                         panel._select_event_category(types, name))
    panel.event_category.configure(menu=menu)
    panel.event_category.pack(side="left", padx=(17, 7), pady=6)
    panel.event_query = tk.Entry(
        panel.advanced_events, bg=PALETTE["canvas"], fg=PALETTE["text"],
        insertbackground=PALETTE["text"], relief="flat", bd=0,
        highlightthickness=1, highlightbackground=PALETTE["divider"],
        highlightcolor=PALETTE["accent"], font=("Segoe UI", 10))
    panel.event_query.pack(side="left", fill="x", expand=True, ipady=7, pady=6)
    panel.event_query.bind("<Return>", panel._search_events)
    _button(panel.advanced_events, "Найти", panel._search_events).pack(
        side="left", padx=(7, 17), pady=6)

    list_frame = tk.Frame(journal, bg=surface)
    list_frame.pack(fill="x", padx=17, pady=(2, 8))
    panel.event_list = tk.Listbox(
        list_frame, height=10, bg=surface, fg=PALETTE["text"],
        selectbackground=PALETTE["accent_soft"],
        selectforeground=PALETTE["text"], relief="flat", bd=0,
        highlightthickness=0, font=("Segoe UI", 10),
        exportselection=False, activestyle="none", cursor="hand2")
    event_scroll = ttk.Scrollbar(
        list_frame, orient="vertical", command=panel._journal_scroll)
    panel.event_list.configure(yscrollcommand=event_scroll.set)
    event_scroll.pack(side="right", fill="y")
    panel.event_list.pack(side="left", fill="both", expand=True)
    panel.event_list.bind("<Double-Button-1>", panel._jump_event)
    panel.event_list.bind("<Return>", panel._jump_event)
    panel.event_list.bind("<MouseWheel>", panel._manual_journal_scroll, add="+")
    panel.event_list.bind("<Button-4>", panel._manual_journal_scroll, add="+")
    panel.event_list.bind("<Button-5>", panel._manual_journal_scroll, add="+")
    panel.event_list.bind("<ButtonPress-1>", panel._manual_journal_scroll, add="+")
    footer = tk.Frame(journal, bg=surface)
    footer.pack(fill="x", padx=17, pady=(0, 10))
    panel.event_page_info = _text(
        footer, "Ожидаем подтверждённые сообщения…", color="muted", size=9)
    panel.event_page_info.pack(side="left")
    panel.event_latest = _button(
        footer, "К текущим событиям", panel._follow_latest_events)
    panel.event_next = _button(
        footer, "Показать ещё", lambda: panel._event_turn(1))
    panel.event_prev = _button(
        footer, "‹ Назад", lambda: panel._event_turn(-1))
    panel.race_event = _text(
        journal, "Сообщения основаны на проверенной истории гонки",
        size=9, color="muted")
    panel.race_event.pack(fill="x", padx=17, pady=(0, 4))
    panel.event = _text(journal, "Ожидание подтверждённой телеметрии…",
                        size=9, color="muted")
    panel.event.pack(fill="x", padx=17, pady=(0, 12))

