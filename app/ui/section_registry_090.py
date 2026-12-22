"""ARE 0.9 screen manifest and bounded feature registration.

A new section is a separate module exposing a screen factory; installing it
never edits race.py, reconfigures UDP, or rebuilds the AppShell. The icon is a
real asset name (PNG), not a procedurally drawn Canvas glyph.
"""
from dataclasses import dataclass

ICONS = frozenset({"overview", "pace", "compare", "debrief",
                   "tyres", "replay", "profiles", "live_race", "live_analytics", "setup_lab"})
FEATURE_STATES = frozenset({"available", "unavailable"})


@dataclass(frozen=True)
class Section090:
    key: str
    title: str
    icon: str
    factory: object = None
    status: str = "available"
    required_capabilities: tuple = ()


def validate_section(spec):
    if not isinstance(spec, Section090):
        raise TypeError("Требуется описание раздела Section090")
    if (not isinstance(spec.key, str) or not spec.key.isascii()
            or not 1 <= len(spec.key) <= 48
            or not spec.key[0].isalpha()
            or not all(c.islower() or c.isdigit() or c == "_"
                       for c in spec.key)):
        raise ValueError("Недопустимый ID раздела")
    if not isinstance(spec.title, str) or not 1 <= len(spec.title.strip()) <= 64:
        raise ValueError("Недопустимое название раздела")
    if spec.icon not in ICONS:
        raise ValueError("Для раздела требуется существующий PNG-ресурс")
    if spec.factory is not None and not callable(spec.factory):
        raise TypeError("Фабрика раздела должна быть вызываемой")
    if spec.status not in FEATURE_STATES:
        raise ValueError("Недопустимый статус раздела")
    if (not isinstance(spec.required_capabilities, tuple)
            or any(not isinstance(c, str) or not c.strip()
                   for c in spec.required_capabilities)):
        raise ValueError("Некорректные требования возможностей")
    return spec


class SectionRegistry090:
    """Instance-owned manifest; plugins cannot silently overwrite one another."""

    def __init__(self, specs=()):
        self._specs = {}
        for spec in specs:
            self.add(spec)

    def add(self, spec):
        spec = validate_section(spec)
        if spec.key in self._specs:
            raise ValueError("Раздел уже существует")
        self._specs[spec.key] = spec
        return spec

    def get(self, key):
        return self._specs.get(key)

    def keys(self):
        return tuple(self._specs)

    def specs(self):
        return tuple(self._specs.values())


def screen_factory(spec, capabilities=()):
    """Return a factory only when explicitly available and authorized.

    Missing capabilities remain truthful placeholders; no fake LIVE data.
    """
    validate_section(spec)
    if (spec.status != "available"
            or not set(spec.required_capabilities) <= set(capabilities)):
        return None
    return spec.factory
