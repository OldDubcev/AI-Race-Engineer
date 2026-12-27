"""Bounded Data Core extraction from the existing authorized clean Replay.

Caller supplies the existing open ReplayPacketCursor090 and verified clean
index. No new database owner, file writes, training or inference.
Only observed packet values; no filling across rows or Flashback seams.
"""
from dataclasses import dataclass
import math
import struct

from live_protocol_090 import decode_packet
from replay_stream_090 import ReplayTimelineError090
from setup_telemetry import SetupSnapshot, decode_setup
from verified_facts import VerifiedFact, from_replay_observation
from setup_traffic import decode_lap_slots, decode_roster_count

MAX_BATCH = 256


@dataclass(frozen=True)
class CleanMeasurement:
    recording_id: str
    profile_id: str
    session_uid: str
    player_index: int
    sequence: int
    packet_id: int
    frame_id: int
    capture_seconds: float
    game_seconds: float
    break_before: bool
    facts: tuple[VerifiedFact, ...]
    setup: SetupSnapshot | None
    session_context: tuple | None = None
    track_length_m: int | None = None
    environment: tuple | None = None
    team_id: int | None = None
    traffic_slots: tuple | None = None
    roster_count: int | None = None


def read_clean_measurements(cursor, index, *, recording_id, session_uid,
                            player_index, start, count=MAX_BATCH,
                            fact_channels_by_packet=None):
    """Read at most 256 contiguous retained refs on the existing worker.

    Expected owner/session/player required. Unknown packets return empty facts.
    Source provenance, consent and training eligibility are separate gates.
    Optional worker-selected channel projection preserves reference validation,
    row order/seams and setup/session metadata; no other facts are emitted.
    """
    if (not isinstance(recording_id, str) or not recording_id.strip()
            or not isinstance(session_uid, str) or len(session_uid) != 16
            or type(player_index) is not int or not 0 <= player_index < 24
            or type(start) is not int or start < 0
            or type(count) is not int or not 1 <= count <= MAX_BATCH):
        raise ValueError("Invalid bounded measurement request")
    try:
        uid = bytes.fromhex(session_uid)
    except ValueError as exc:
        raise ValueError("Invalid session UID") from exc
    if len(uid) != 8 or not any(uid):
        raise ValueError("Invalid session UID")
    if index.unresolved_flashback or index.unresolved_restart:
        raise ReplayTimelineError090("Unresolved clean measurement chronology")
    cursor._authorized()
    refs = index.references
    if start > len(refs):
        raise ValueError("Measurement offset beyond clean index")
    selected = tuple(refs[start:min(start+count, len(refs))])
    if not selected:
        return ()
    frames = cursor.read_sequences([r.sequence for r in selected])
    if len(frames) != len(selected):
        raise ReplayTimelineError090("Incomplete measurement batch")
    result = []
    previous = refs[start-1].sequence if start else None
    for r, frame in zip(selected, frames):
        p = frame.packet
        if (len(p) < 29 or p[7:15] != uid or p[27] != player_index
                or frame.sequence != r.sequence
                or frame.capture_seconds != r.capture_seconds
                or p[6] != r.packet_id
                or not math.isfinite(r.game_seconds) or r.game_seconds < 0
                or struct.unpack_from("<f", p, 15)[0] != r.game_seconds):
            raise ReplayTimelineError090("Measurement owner or source mismatch")
        channels = (None if fact_channels_by_packet is None else
                    fact_channels_by_packet.get(r.packet_id, ()))
        decoded = decode_packet(p) if channels is None or channels or r.packet_id in (1,4,5) else None
        values = decoded[3] if decoded is not None else {}
        facts = from_replay_observation(
            values, session_key=session_uid, profile_key=cursor.profile_id,
            game_seconds=r.game_seconds, recording_id=recording_id,
            sequence=r.sequence, channels=channels)
        setup = decode_setup(p) if r.packet_id == 5 else None
        # Session identity and track length must come from this exact retained
        # packet; absence is not inherited across a chronology seam.
        context = values.get("weekend") if r.packet_id == 1 else None
        context_key = (tuple(context.get(k) for k in (
            "packet_format", "game_build", "formula", "game_mode", "rule_set",
            "equal_car", "season_link", "weekend_link", "session_link",
            "session_type", "circuit_id", "spectating", "network_game"))
            if isinstance(context, dict) else None)
        length = struct.unpack_from("<H", p, 33)[0] if context_key is not None else None
        if length is not None and not 1000 <= length <= 30000:
            length = None
        environment = ((values.get("track"), values.get("air"),
                        context.get("steering_assist"), context.get("braking_assist"))
                       if isinstance(context, dict) else None)
        result.append(CleanMeasurement(
            recording_id, cursor.profile_id, session_uid, player_index,
            r.sequence, r.packet_id, struct.unpack_from("<I", p, 19)[0],
            r.capture_seconds, r.game_seconds,
            previous is not None and r.sequence != previous + 1,
            facts, setup, context_key, length, environment, values.get("player_team"),
            decode_lap_slots(p) if r.packet_id == 2 else None,
            decode_roster_count(p) if r.packet_id == 4 else None))
        previous = r.sequence
    cursor._authorized()
    return tuple(result)


