"""G3.3B journal: verified clean event messages, not inferred incidents.

One summary row per event message type. All source rows remain searchable
through a bounded virtual window; no 84-page Word-like primary UI.
Never count duplicate OVTK packets as distinct overtaking manoeuvres.
"""
from collections import Counter
from dataclasses import dataclass

from replay_events_090 import JOURNAL_EVENT_CODES_090

GROUPS = (
    ("OVTK", "Обгоны"),
    ("COLL", "Столкновения"),
    ("PENA", "Штрафы"),
    ("PIT_STOP", "Пит-стопы"),
    ("SCAR", "Safety Car"),
    ("RTMT", "Сходы"),
    ("CHQF", "Клетчатый флаг"),
    ("RCWN", "Победитель"),
    ("SEND", "Окончание гонки"),
)


@dataclass(frozen=True)
class EventDigest090:
    code: str
    title: str
    count: int
    first: object


def event_digest_090(markers):
    """Bounded digest, always one representative *message* per code."""
    counts = Counter(marker.code for marker in markers
                     if marker.code in JOURNAL_EVENT_CODES_090)
    first = {}
    for marker in markers:
        if marker.code in counts:
            first.setdefault(marker.code, marker)
    return tuple(sorted((
        EventDigest090(code, title, counts[code], first[code])
        for code, title in GROUPS if counts.get(code)),
        key=lambda item: (item.first.game_seconds, item.code)))


def search_event_messages_090(markers, *, codes=None, text="", offset=0,
                              limit=12):
    """In-memory only; return a bounded slice and true message total."""
    if type(offset) is not int or offset < 0:
        raise ValueError("Invalid journal offset")
    if type(limit) is not int or not 1 <= limit <= 40:
        raise ValueError("Invalid journal window")
    if codes is not None and (not isinstance(codes, (tuple, set, frozenset))
                              or any(c not in JOURNAL_EVENT_CODES_090 for c in codes)):
        raise ValueError("Unknown event category")
    query = text.strip().casefold()[:80]
    found = []
    count = 0
    for marker in markers:
        if marker.code not in JOURNAL_EVENT_CODES_090:
            continue
        if codes is not None and marker.code not in codes:
            continue
        if query and query not in marker.code.casefold() and query not in marker.label.casefold():
            continue
        if offset <= count < offset + limit:
            found.append(marker)
        count += 1
    return tuple(found), count
