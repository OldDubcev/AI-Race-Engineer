"""Declarative, extensible ARE 0.9 navigation and dashboard panel registry.

This module describes *where* a component can be mounted, not how telemetry
is decoded. UI widgets are instantiated later, on the Tk main thread, by a
renderer for a specific panel id. A panel cannot register itself globally.
"""
from dataclasses import dataclass

KNOWN_STATES = frozenset({"ready", "loading", "unavailable", "error"})
SECTIONS = (
    # LIVE RACE is the real-time car/HUD screen, not the Replay overview.
    # Preserve the original 'overview' route as a separate second section.
    ("live_race", "LIVE RACE"),
    ("overview", "Обзор"),
    ("peloton", "Пелотон"),
    ("pace", "Темп"),
    ("debrief", "Разбор гонки"),
    ("tyres", "Шины"),
    ("replay", "REPLAY STUDIO"),
    ("profiles", "Профиль"),
    ("diagnostics", "Диагностика"),
)
# UI composition is not feature implementation. Hidden panels MUST NOT render
# made-up values, placeholder graph traces or claim their feature is ready.
@dataclass(frozen=True)
class PanelSpec:
    key: str
    title: str
    section: str
    priority: int
    component: str
    required_capabilities: tuple = ()


PANELS = (
    PanelSpec("pace-trend", "Темп по кругам", "overview", 10, "pace-trend", ("measured-laps",)),
    PanelSpec("current-session", "Текущая сессия", "overview", 20, "session-card", ("verified-session",)),
    PanelSpec("tyre-trend", "Шины — тренд", "overview", 40, "tyre-trend", ("verified-tyres",)),
    PanelSpec("post-race", "Разбор гонки", "debrief", 10, "post-race", ("completed-session",)),
    PanelSpec("replay-studio-library", "Библиотека гонок", "replay", 10, "replay-browser"),
    PanelSpec("profiles", "Профили", "profiles", 10, "profiles"),
)


def validate_registry(panels=PANELS, sections=SECTIONS):
    """Reject duplicate keys, unknown navigation targets and unsafe IDs."""
    section_keys = [key for key, _ in sections]
    if len(set(section_keys)) != len(section_keys):
        raise ValueError("Повторяющийся раздел")
    if len(set(p.key for p in panels)) != len(panels):
        raise ValueError("Повторяющийся идентификатор панели")
    for p in panels:
        if not isinstance(p, PanelSpec) or not p.key or not p.component:
            raise ValueError("Недопустимая панель")
        if p.section not in section_keys:
            raise ValueError("Панель ссылается на отсутствующий раздел")
        if type(p.priority) is not int or p.priority < 0:
            raise ValueError("Недопустимый порядок панели")
        if not isinstance(p.required_capabilities, tuple):
            raise ValueError("Требования панели должны быть кортежем")
    return True


def panels_for(section, capabilities=(), panels=PANELS):
    """Only panels with VERIFIED capabilities are eligible to mount.

    UI renderers also need a data-state gate: even an eligible panel showing
    a loading/unknown source must display an honest non-numeric empty state.
    """
    validate_registry(panels=panels)
    if section not in {key for key, _ in SECTIONS}:
        raise ValueError("Неизвестный раздел")
    available = frozenset(capabilities)
    return tuple(sorted(
        (p for p in panels if p.section == section
         and set(p.required_capabilities) <= available),
        key=lambda p: (p.priority, p.key)))


def empty_state(state):
    if state not in KNOWN_STATES:
        raise ValueError("Неизвестный статус данных")
    return {"ready": None, "loading": "Загрузка данных…",
            "unavailable": "Нет подтверждённых данных",
            "error": "Не удалось загрузить данные"}[state]
