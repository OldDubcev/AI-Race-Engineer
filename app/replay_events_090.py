"""Read-only, Flashback-clean event markers from verified Replay packet references.

Raw F1 Event packet ID 3 is a *message*, not necessarily a unique incident.
Only packets retained by the existing cleaned game-time index can contribute
markers. Untimed or abandoned branch event packets never enter this view.
"""
from bisect import bisect_right
from dataclasses import dataclass
import math
import struct

from replay_stream_090 import ReplayTimelineError090
from replay_event_details_090 import decode_event_details_090

EVENT_LABELS_090 = {
    "SCAR": "Сообщение Safety Car",
    "COLL": "Сообщение о столкновении",
    "OVTK": "Сообщение об обгоне",
    "SPTP": "Замер максимальной скорости (Speed Trap)",
    "PENA": "Сообщение о штрафе",
    "RTMT": "Сообщение о сходе",
    "CHQF": "Клетчатый флаг",
    "SEND": "Конец сессии",
    "RCWN": "Сообщение о победителе",
    "PIT_STOP": "Пит-стоп",
}
# Length of the code-specific EA 2026 EventDataDetails member. Bytes past
# that member are outside the event payload, even though the union is 12 bytes.
EVENT_DETAIL_BYTES_090 = {
    "SCAR": 2, "COLL": 3, "OVTK": 2, "SPTP": 12, "PENA": 7,
    "RTMT": 2, "CHQF": 0, "SEND": 0, "RCWN": 1,
}
MAX_MARKER_MESSAGES_090 = 12_000
# Only actually decoded event messages. Deleted laps (DELE/DTSV etc.) are
# NOT silently inferred; add them only with source-verified packet decoding.
IMPORTANT_CODES_090 = frozenset(("PENA", "COLL", "SCAR", "RTMT"))
# Speed Trap is retained in the verified evidence/catalogue but never appears
# in any user-facing race-events feed, including advanced journal search.
JOURNAL_EVENT_CODES_090 = frozenset(EVENT_LABELS_090) - {"SPTP"}


@dataclass(frozen=True)
class ReplayEventMarker090:
    sequence: int
    capture_seconds: float
    game_seconds: float
    code: str
    label: str
    details: tuple = ()
    vehicle_indices: tuple = ()


class CleanEventMarkers090:
    def __init__(self, markers, *, first_game_seconds):
        self.markers = tuple(markers)
        self._positions = tuple(
            marker.game_seconds - first_game_seconds for marker in self.markers)
        if any(a > b for a, b in zip(self._positions, self._positions[1:])):
            raise ReplayTimelineError090("Event markers are not game-time ordered")
        self.journal_markers = tuple(
            m for m in self.markers if m.code in JOURNAL_EVENT_CODES_090)
        self._journal_positions = tuple(
            m.game_seconds - first_game_seconds for m in self.journal_markers)
        self._important = tuple(
            m for m in self.journal_markers if m.code in IMPORTANT_CODES_090)
        self._important_positions = tuple(
            m.game_seconds - first_game_seconds for m in self._important)

    def at(self, position, *, important=False, limit=40):
        """Bounded last-N verified messages at the *clean relative* game time.

        Filters before taking the last N, never reveals future events, and
        preserves source order for equal timestamps. O(log n + limit).
        """
        if (type(position) not in (int, float) or not math.isfinite(position)
                or position < 0 or type(important) is not bool
                or type(limit) is not int or not 1 <= limit <= 40):
            raise ValueError("Invalid Replay event feed query")
        markers = self._important if important else self.journal_markers
        positions = self._important_positions if important else self._journal_positions
        stop = bisect_right(positions, position)
        start = max(0, stop-limit)
        return {"items": markers[start:stop], "total": stop,
                "mode": "important" if important else "last40",
                "last_sequence": markers[stop-1].sequence if stop else None}

    def page(self, *, code=None, page=0, page_size=20):
        """Deterministic bounded UI page; never equate messages to incidents.

        All results are from an immutable, verified, in-memory marker index.
        No synchronous SQLite IO, filesystem reads, or large Tk widget lists.
        """
        if code is not None and code not in JOURNAL_EVENT_CODES_090:
            raise ValueError("Invalid event marker filter")
        if type(page) is not int or page < 0:
            raise ValueError("Invalid marker page")
        if type(page_size) is not int or not 1 <= page_size <= 40:
            raise ValueError("Invalid marker page size")
        selected = (self.journal_markers if code is None else
                    tuple(m for m in self.journal_markers if m.code == code))
        count = len(selected)
        pages = max(1, (count + page_size - 1) // page_size)
        if page >= pages:
            raise ValueError("Marker page outside verified catalogue")
        start = page * page_size
        return {"items": selected[start:start + page_size],
                "page": page, "page_count": pages, "total": count}

    def recent(self, position, *, window_seconds=20.0, limit=3):
        if (type(position) not in (int, float) or not math.isfinite(position)
                or position < 0 or not 0 < window_seconds <= 600
                or type(limit) is not int or not 1 <= limit <= 20):
            raise ValueError("Invalid marker window")
        stop = bisect_right(self._journal_positions, position)
        start = stop
        while start > 0 and stop - start < limit:
            if position - self._journal_positions[start - 1] > window_seconds:
                break
            start -= 1
        return self.journal_markers[start:stop]


def _verified_lap_frames(refs, cursor, positions):
    for offset in range(0, len(positions), 256):
        indexes = positions[offset:offset + 256]
        frames = cursor.read_sequences([refs._sequences[i] for i in indexes])
        for i, frame in zip(indexes, frames):
            raw = frame.packet
            if (frame.sequence != refs._sequences[i]
                    or frame.capture_seconds != refs._captures[i]
                    or len(raw) != 1399 or raw[6] != 2
                    or struct.unpack_from("<f", raw, 15)[0] != refs._game_times[i]):
                raise ReplayTimelineError090("LapData source differs from clean index")
            yield i, frame


def _confirmed_pit_stops(refs, cursor, session_uid, participants):
    """Derive stops from adjacent, retained F1 2026 PacketLapData rows."""
    header_size, car_size, car_count = 29, 57, 24
    bases = range(header_size, header_size + car_size * car_count, car_size)
    counters = slice(header_size + 35, bases.stop, car_size)
    lap_rows = [i for i, packet_id in enumerate(refs._ids) if packet_id == 2]
    if len(lap_rows) < 2:
        return
    # In a continuous race branch, stop counters are cumulative. Skip ranges
    # with unchanged counters and inspect every original LapData row in ranges
    # with a change or an archival gap. Checkpoints never supply event times.
    checkpoints = list(range(0, len(lap_rows) - 1, 60)) + [len(lap_rows) - 1]
    frames = _verified_lap_frames(refs, cursor, [lap_rows[i] for i in checkpoints])
    start, (previous_i, previous_frame) = checkpoints[0], next(frames)
    for end, (end_i, end_frame) in zip(checkpoints[1:], frames):
        previous = previous_frame.packet
        last = end_frame.packet
        previous_gap = previous_frame.sequence - previous_i
        if (previous[counters] != last[counters]
                or previous[7:15] != last[7:15]
                or previous_gap != end_frame.sequence - end_i):
            interior = _verified_lap_frames(refs, cursor, lap_rows[start + 1:end + 1])
            for i, frame in interior:
                raw = frame.packet
                gap = frame.sequence - i
                if (gap != previous_gap or raw[7:15] != session_uid
                        or previous[7:15] != session_uid or raw[counters] == previous[counters]):
                    previous, previous_gap = raw, gap
                    continue
                for car, base in enumerate(bases):
                    count = raw[base + 35]
                    lap = raw[base + 33]
                    if (count != previous[base + 35] + 1
                            or previous[base + 34] != 1 or raw[base + 34] != 1
                            or previous[base + 45] != 2 or raw[base + 45] != 2
                            or not 1 <= previous[base + 32] <= car_count
                            or not 1 <= raw[base + 32] <= car_count or not lap
                            or raw[base + 49:base + 51] == b"\x00\x00"):
                        continue
                    name = (participants or {}).get(car) or f"машина (индекс UDP {car})"
                    yield ReplayEventMarker090(
                        frame.sequence, frame.capture_seconds, refs._game_times[i], "PIT_STOP",
                        f"Пит-стоп: {name} · круг {lap}",
                        ("car", car, "lap", lap, "stop_count", count), (car,))
                previous, previous_gap = raw, gap
        start, previous_i, previous_frame = end, end_i, end_frame


def build_clean_event_markers_090(index, cursor, *,
                                  participants=None, race_session_uid=None,
                                  max_messages=MAX_MARKER_MESSAGES_090):
    """Call only from the Replay worker after the clean index was verified.

    Avoid allocating a million Python reference objects for a long race:
    iterate its compact packet-ID array and request only event row IDs.
    Every bounded read rechecks the owner and active-writer access guard.
    """
    refs = index.references
    if not hasattr(refs, "_ids") or not hasattr(refs, "_sequences"):
        raise ReplayTimelineError090("Unsupported clean event index")
    if type(max_messages) is not int or not 1 <= max_messages <= MAX_MARKER_MESSAGES_090:
        raise ValueError("Invalid event marker bound")
    chosen = [i for i, packet_id in enumerate(refs._ids) if packet_id == 3]
    if len(chosen) > max_messages:
        raise ReplayTimelineError090("Too many event messages for bounded clean markers")
    result = []
    # Match the source frame and the complete payload for this event code.
    # Similar events in separate frames remain distinct.
    seen_frame_payloads = set()
    for offset in range(0, len(chosen), 256):
        indexes = chosen[offset:offset + 256]
        expected = [refs._sequences[i] for i in indexes]
        frames = cursor.read_sequences(expected)
        for i, frame in zip(indexes, frames):
            if frame.sequence != refs._sequences[i]:
                raise ReplayTimelineError090("Event marker reference changed")
            if (frame.capture_seconds != refs._captures[i]
                    or frame.packet[6] != 3):
                raise ReplayTimelineError090("Event source changed")
            game = struct.unpack_from("<f", frame.packet, 15)[0]
            if not math.isfinite(game) or game != refs._game_times[i]:
                raise ReplayTimelineError090("Event game time is not verified")
            code = frame.packet[29:33].decode("ascii", "replace")
            if code in EVENT_DETAIL_BYTES_090:
                decoded = decode_event_details_090(
                    frame.packet, participants)
                if decoded is None:
                    # No unverifiable named incident is produced for malformed
                    # event payload. Unknown codes remain out of the catalogue.
                    continue
                title, indices, details = decoded
                uid = frame.packet[7:15]
                overall_frame = struct.unpack_from("<I", frame.packet, 23)[0]
                payload = frame.packet[33:33 + EVENT_DETAIL_BYTES_090[code]]
                fingerprint = (uid, overall_frame, game, code, payload)
                if fingerprint in seen_frame_payloads:
                    continue
                seen_frame_payloads.add(fingerprint)
                result.append(ReplayEventMarker090(
                    sequence=frame.sequence,
                    capture_seconds=frame.capture_seconds,
                    game_seconds=game, code=code, label=title,
                    details=details, vehicle_indices=indices))
    first = index.first_game_seconds
    if first is None:
        raise ReplayTimelineError090("Missing clean game clock")
    if race_session_uid is not None:
        for marker in _confirmed_pit_stops(refs, cursor, race_session_uid, participants):
            if len(result) >= MAX_MARKER_MESSAGES_090:
                raise ReplayTimelineError090("Too many verified Replay markers")
            result.append(marker)
        result.sort(key=lambda marker: (marker.game_seconds, marker.sequence))
    return CleanEventMarkers090(result, first_game_seconds=first)
