"""Bounded capture-time radio journal; completed recordings only.

The Tk producer submits immutable RadioEntry objects to a tiny RAM buffer.
The sole recording worker seals the buffer and writes it into its existing
SQLite transaction before publishing the verified completed race.
"""
from collections import deque
from dataclasses import dataclass
import json
import math
import sqlite3
import threading

MAX_RADIO = 500
TABLE = "engineer_radio_v1"


@dataclass(frozen=True)
class RecordedRadio:
    sequence: int
    capture_seconds: float
    lap: int | None
    code: str
    text: str
    priority: int
    evidence: tuple
    measurements: tuple


def _valid(row):
    return (type(row.sequence) is int and row.sequence > 0
            and type(row.capture_seconds) in (float, int)
            and math.isfinite(row.capture_seconds) and row.capture_seconds >= 0
            and (row.lap is None or type(row.lap) is int and 1 <= row.lap <= 255)
            and isinstance(row.code, str) and 1 <= len(row.code) <= 48
            and isinstance(row.text, str) and 1 <= len(row.text) <= 400
            and type(row.priority) is int and 1 <= row.priority <= 3
            and len(row.evidence) <= 32
            and all(isinstance(s, str) and 1 <= len(s) <= 80 for s in row.evidence)
            and len(row.measurements) <= 32
            and all(isinstance(k, str) and 1 <= len(k) <= 80
                    and type(v) in (int, float) and math.isfinite(v)
                    for k, v in row.measurements))


class RadioCapture:
    def __init__(self, profile_key):
        self.profile_key = str(profile_key)
        self._lock = threading.Lock()
        self._owner = None
        self._start = 0.
        self._rows = deque(maxlen=MAX_RADIO)
        self._last_sequence = 0

    def begin(self, uid, player, started_at):
        with self._lock:
            self._owner = f"{uid.hex()}:{player}"
            self._start = float(started_at)
            self._rows.clear()
            self._last_sequence = 0

    def submit(self, entry):
        # No SQLite or profile store access on Tk. The recording worker
        # validates ownership independently on every packet.
        with self._lock:
            if (self._owner is None or entry.simulation
                    or entry.code == "VOICE_TEST"
                    or entry.profile_key != self.profile_key
                    or entry.session_key != self._owner
                    or type(entry.sequence) is not int
                    or entry.sequence <= self._last_sequence):
                return False
            row = RecordedRadio(entry.sequence, entry.created_at - self._start,
                                entry.lap, entry.code, entry.text, entry.priority,
                                tuple(entry.evidence), tuple(entry.measurements))
            if not _valid(row) or (self._rows and
                                  row.capture_seconds < self._rows[-1].capture_seconds):
                return False
            self._last_sequence = entry.sequence
            self._rows.append(row)
            return True

    def seal(self, completed_at=None):
        with self._lock:
            rows = (() if completed_at is None else tuple(
                r for r in self._rows if r.capture_seconds <= completed_at - self._start))
            self._owner = None
            self._rows.clear()
            self._last_sequence = 0
            return rows


def write_journal(db, rows):
    """Same writer connection, savepoint isolates optional journal failure."""
    if len(rows) > MAX_RADIO or any(not _valid(r) for r in rows):
        raise ValueError("Invalid radio journal")
    db.execute("SAVEPOINT are_radio")
    try:
        db.execute("""CREATE TABLE engineer_radio_v1(
            sequence INTEGER PRIMARY KEY, capture_seconds REAL NOT NULL,
            lap INTEGER, code TEXT NOT NULL, text TEXT NOT NULL,
            priority INTEGER NOT NULL, evidence_json TEXT NOT NULL,
            measurements_json TEXT NOT NULL)""")
        db.executemany("INSERT INTO engineer_radio_v1 VALUES (?,?,?,?,?,?,?,?)", (
            (r.sequence, r.capture_seconds, r.lap, r.code, r.text, r.priority,
             json.dumps(r.evidence, ensure_ascii=False),
             json.dumps(r.measurements, ensure_ascii=False, allow_nan=False))
            for r in rows))
        db.execute("RELEASE are_radio")
    except Exception:
        db.execute("ROLLBACK TO are_radio")
        db.execute("RELEASE are_radio")
        raise


def read_journal(db, duration):
    """Read on authorized Replay worker; legacy or malformed optional table
    must never prevent access to the actual verified telemetry.
    """
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                          (TABLE,)).fetchone():
            return {"status": "unavailable", "entries": ()}
        rows = db.execute("""SELECT sequence,capture_seconds,lap,priority,
            CASE WHEN length(code)<=48 THEN code END,
            CASE WHEN length(text)<=400 THEN text END,
            CASE WHEN length(evidence_json)<=8192 THEN evidence_json END,
            CASE WHEN length(measurements_json)<=8192 THEN measurements_json END
            FROM engineer_radio_v1 ORDER BY sequence LIMIT ?""", (MAX_RADIO + 1,)).fetchall()
        if len(rows) > MAX_RADIO:
            raise ValueError("Unbounded radio journal")
        result = []
        for sequence, capture, lap, priority, code, text, evidence, measurements in rows:
            e, m = json.loads(evidence), json.loads(measurements)
            if not isinstance(e, list) or not isinstance(m, list) or any(
                    not isinstance(pair, list) or len(pair) != 2 for pair in m):
                raise ValueError("Invalid radio evidence")
            row = RecordedRadio(sequence, capture, lap, code, text, priority,
                                tuple(e), tuple(tuple(pair) for pair in m))
            if (not _valid(row) or capture > duration + .01
                    or (result and (row.sequence <= result[-1].sequence
                                    or capture < result[-1].capture_seconds))):
                raise ValueError("Invalid radio chronology")
            result.append(row)
        return {"status": "available" if result else "empty", "entries": tuple(result)}
    except (sqlite3.Error, ValueError, TypeError, OverflowError):
        return {"status": "invalid", "entries": ()}
