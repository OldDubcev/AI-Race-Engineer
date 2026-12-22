"""G3-A: bounded, read-only capture-timeline packet cursor for owned Replay.

Deliberately NOT a clean/Flashback-corrected timeline or LIVE UDP socket.
One result contains one verified original F1 packet; no reconstructed fields.
All input paths require a caller-supplied active-profile authorization check.
"""
from dataclasses import dataclass
from pathlib import Path
import math
import sqlite3
import zlib

from live_protocol_090 import is_recordable_raw_packet
from engineer_radio_archive import read_journal

MAX_RAW_PACKET_BYTES = 1500
MAX_BATCH = 512


class ReplayTimelineError090(RuntimeError):
    """No playback data should be displayed after an invalid or revoked source."""


@dataclass(frozen=True)
class ReplayRawFrame090:
    sequence: int
    capture_seconds: float
    packet: bytes


def _verified_packet(blob):
    if not isinstance(blob, bytes):
        raise ReplayTimelineError090("Malformed packet storage")
    if blob.startswith(b"\xea\x07"):
        raw = blob
    else:
        try:
            inflater = zlib.decompressobj()
            raw = inflater.decompress(blob, MAX_RAW_PACKET_BYTES + 1)
            if (len(raw) > MAX_RAW_PACKET_BYTES or not inflater.eof
                    or inflater.unconsumed_tail or inflater.unused_data):
                raise ReplayTimelineError090("Invalid compressed RAW packet")
        except zlib.error as exc:
            raise ReplayTimelineError090("Invalid compressed RAW packet") from exc
    if not is_recordable_raw_packet(raw):
        raise ReplayTimelineError090("Packet does not match F1 25/2026 format")
    return raw


class ReplayPacketCursor090:
    """Lazy raw packet cursor. Caller must verify ownership AND inactive writer.

    A read-only sqlite connection is retained until close(); no schema or
    secondary indexes are created. Seeking is in capture offset seconds,
    which are monotonic in valid Archive captures. It is not game/lap time.
    """

    def __init__(self, path, *, profile_id, authorize):
        if not isinstance(profile_id, str) or not profile_id or not callable(authorize):
            raise TypeError("Authoritative profile guard required")
        self.path = Path(path)
        self.profile_id = profile_id
        self.authorize = authorize
        self._db = None
        self._rowid = 0
        self.duration_seconds = 0.0
        self.packet_count = 0

    def _authorized(self):
        try:
            if self.authorize(self.profile_id, self.path) is not True:
                raise ReplayTimelineError090("Replay access denied or writer active")
        except ReplayTimelineError090:
            raise
        except Exception as exc:
            raise ReplayTimelineError090("Replay access unavailable") from exc

    def open(self):
        if self._db is not None:
            raise ReplayTimelineError090("Cursor is already open")
        self._authorized()
        if self.path.is_symlink() or self.path.suffix.lower() != ".sqlite":
            raise ReplayTimelineError090("Unsafe Replay path")
        try:
            db = sqlite3.connect(
                self.path.resolve(strict=True).as_uri() + "?mode=ro",
                uri=True, timeout=2.0)
            db.execute("PRAGMA query_only=ON")
            tables = {r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"packets", "snapshots"} <= tables:
                raise ReplayTimelineError090("Not an ARE Replay archive")
            count, first, last = db.execute(
                "SELECT count(*),min(t),max(t) FROM packets").fetchone()
            if (not count or not all(type(v) in (int, float)
                                     and math.isfinite(v) for v in (first, last))
                    or first < 0 or last < first):
                raise ReplayTimelineError090("Invalid RAW recording clock")
            self._db = db
            self.packet_count = count
            self.duration_seconds = float(last)
            self._rowid = 0
            return self
        except (sqlite3.Error, OSError, ValueError) as exc:
            raise ReplayTimelineError090("Cannot open verified Replay") from exc
        finally:
            # Failed initialization must never retain a SQLite handle.
            if self._db is None and "db" in locals():
                db.close()

    def seek(self, seconds):
        if self._db is None:
            raise ReplayTimelineError090("Replay cursor is closed")
        self._authorized()
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Invalid capture seek position")
        row = self._db.execute(
            "SELECT rowid FROM packets WHERE t>=? ORDER BY t,rowid LIMIT 1",
            (float(seconds),)).fetchone()
        if row is None:
            last = self._db.execute("SELECT max(rowid) FROM packets").fetchone()[0]
            self._rowid = last
        else:
            self._rowid = row[0] - 1

    def next_batch(self, limit=256):
        if self._db is None:
            raise ReplayTimelineError090("Replay cursor is closed")
        self._authorized()
        if type(limit) is not int or not 1 <= limit <= MAX_BATCH:
            raise ValueError("Unbounded batch")
        rows = self._db.execute(
            "SELECT rowid,t,b FROM packets WHERE rowid>? ORDER BY rowid LIMIT ?",
            (self._rowid, limit)).fetchall()
        result = []
        previous = -1.0
        for rowid, seconds, compressed in rows:
            if (type(seconds) not in (int, float) or not math.isfinite(seconds)
                    or seconds < 0 or seconds < previous):
                raise ReplayTimelineError090("Invalid packet time")
            result.append(ReplayRawFrame090(
                rowid, float(seconds), _verified_packet(compressed)))
            previous = seconds
        if rows:
            self._rowid = rows[-1][0]
        return tuple(result)

    def read_radio_journal(self):
        """Bounded optional actual radio history, never cleaned game time."""
        if self._db is None:
            raise ReplayTimelineError090("Replay cursor is closed")
        self._authorized()
        journal = read_journal(self._db, self.duration_seconds)
        self._authorized()
        return journal

    def read_sequences(self, sequences):
        """Fetch <=256 strictly increasing indexed packet row IDs, read-only."""
        if self._db is None:
            raise ReplayTimelineError090("Replay cursor is closed")
        self._authorized()
        if (not isinstance(sequences, (tuple, list))
                or not 1 <= len(sequences) <= 256
                or any(type(v) is not int or v < 1 for v in sequences)
                or any(a >= b for a, b in zip(sequences, sequences[1:]))):
            raise ValueError("Invalid bounded Replay row reference batch")
        marks = ",".join("?" for _ in sequences)
        rows = self._db.execute(
            "SELECT rowid,t,b FROM packets WHERE rowid IN (" + marks +
            ") ORDER BY rowid", tuple(sequences)).fetchall()
        if [row[0] for row in rows] != list(sequences):
            raise ReplayTimelineError090("Clean Replay references no longer match archive")
        return tuple(ReplayRawFrame090(
            rowid, float(seconds), _verified_packet(compressed))
            for rowid, seconds, compressed in rows)

    def close(self):
        if self._db is not None:
            self._db.close()
            self._db = None

    def __enter__(self):
        return self.open()

    def __exit__(self, *_):
        self.close()


class ReplayPlaybackClock090:
    """Pure virtual capture-time clock; UI/timing producer supplies elapsed dt."""

    def __init__(self, *, speed=1.0):
        self.seconds = 0.0
        self.playing = False
        self.set_speed(speed)

    def set_speed(self, speed):
        if type(speed) not in (int, float) or speed not in (0.5, 1, 2, 4):
            raise ValueError("Unsupported playback rate")
        self.speed = float(speed)

    def seek(self, seconds):
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Invalid playback position")
        self.seconds = float(seconds)

    def advance(self, elapsed_real_seconds):
        if (type(elapsed_real_seconds) not in (int, float)
                or not math.isfinite(elapsed_real_seconds)
                or elapsed_real_seconds < 0):
            raise ValueError("Invalid elapsed real time")
        if self.playing:
            self.seconds += elapsed_real_seconds * self.speed
        return self.seconds

