"""Compact verified Active Aero UI model for Replay Studio.

'OFF' never means 'no data'. The available flag in CarTelemetry2 is
independent from the confirmed straight/corner mode.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class AeroStatus090:
    state: str
    caption: str
    availability: str


def present_aero_090(value):
    """Only dicts built from verified player-specific 2026 packet #16."""
    available = value.get("available") if isinstance(value, dict) else None
    availability = ("Телеметрия: подтверждена · активация: доступна"
                    if available is True else
                    "Телеметрия: подтверждена · активация: недоступна"
                    if available is False else
                    "Телеметрия: не определена")
    mode = value.get("mode") if isinstance(value, dict) else None
    if mode == "straight":
        return AeroStatus090("ON", "STRAIGHT MODE", availability)
    if mode == "corner":
        return AeroStatus090("OFF", "CORNER MODE", availability)
    return AeroStatus090("—", "Нет достоверных данных", availability)
