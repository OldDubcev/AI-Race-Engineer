"""Candidate-only Flashback-clean Replay loader; signed legacy replay.py stays unchanged."""
import contextlib
import json
import sqlite3

from replay import restore_participant_names, rewind, unpack


def load_clean_090(path):
    """Rebuild retained snapshots in capture order, discarding rewound future.

    Packet/snapshot timestamps are archive-relative; Flashback targets are
    game-session clock seconds. Never compare those different time domains.
    """
    with contextlib.closing(sqlite3.connect(path)) as db:
        events = []
        for rowid, t, blob in db.execute(
                "select rowid,t,b from packets order by rowid"):
            event = rewind(unpack(blob))
            if event:
                events.append((t, rowid, float(event[1])))
        snapshots = [(t, json.loads(raw)) for t, raw in db.execute(
            "select t,state from snapshots order by t,rowid")]
    retained = []
    event_index = 0
    target = None
    for capture_time, state in snapshots:
        while event_index < len(events) and events[event_index][0] <= capture_time:
            target = events[event_index][2]
            retained = [(clock, saved) for clock, saved in retained if clock < target]
            event_index += 1
        data = state.get("data", {})
        clock = data.get("session_clock") if isinstance(data, dict) else None
        if not isinstance(clock, (int, float)) or isinstance(clock, bool):
            continue
        clock = float(clock)
        if target is not None and clock < target:
            continue
        if retained and clock < retained[-1][0]:
            continue
        retained.append((clock, state))
    return restore_participant_names(retained)
