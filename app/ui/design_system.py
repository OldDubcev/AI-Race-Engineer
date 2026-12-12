"""ARE 0.9.0 approved minimal visual language: pure, UI-independent tokens.

No Tk initialization, platform font files or user data access. This is a
forward-looking contract; the 0.8.4 legacy theme remains unchanged until
actual GUI integration and Windows visual acceptance.
"""
from dataclasses import dataclass
from types import MappingProxyType

PALETTE = MappingProxyType({
    "canvas": "#101722",
    "sidebar": "#151d2a",
    "surface": "#1b2431",
    "surface_raised": "#222d3b",
    "divider": "#344153",
    "text": "#f0f3f8",
    "muted": "#a7b3c2",
    "accent": "#69c9ed",
    "accent_soft": "#254459",
    "success": "#6ebc91",
    "warning": "#e9b86b",
    "error": "#e08083",
})
SPACE = (4, 8, 12, 16, 24, 32)
TYPE_SCALE = MappingProxyType({
    "caption": 10, "body": 11, "label": 12,
    "section": 16, "title": 22,
})
RADIUS = MappingProxyType({"small": 4, "card": 8})
BRAND = MappingProxyType({
    "mark": "ARE",
    "wordmark": "AI RACE ENGINEER",
    "direction": "simplified precision monogram",
})


@dataclass(frozen=True)
class ResponsiveSpec:
    """Widths in logical Tk units, *not* pixel guesses at 125/150% DPI."""
    min_width: int = 940
    two_column_at: int = 1150
    three_column_at: int = 1500
    sidebar_width: int = 208
    minimum_card_width: int = 280

    def columns(self, available_width):
        """Conservative layout, no hard-coded chart canvas dimensions."""
        if type(available_width) not in (int, float) or available_width < 1:
            raise ValueError("Ширина окна недопустима")
        return (3 if available_width >= self.three_column_at
                else 2 if available_width >= self.two_column_at else 1)


RESPONSIVE = ResponsiveSpec()


def status_style(state):
    """Semantic states, not decorative glows or fake 'online' indicators."""
    return {
        "live": ("В эфире", PALETTE["success"]),
        "replay": ("Replay", PALETTE["accent"]),
        "waiting": ("Ожидание UDP", PALETTE["muted"]),
        "lost": ("Нет сигнала", PALETTE["warning"]),
        "error": ("Ошибка", PALETTE["error"]),
        "unavailable": ("Нет данных", PALETTE["muted"]),
    }[state]
