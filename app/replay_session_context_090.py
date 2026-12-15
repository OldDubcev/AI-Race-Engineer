"""G3.3C verified selected-recording identity, for Replay Studio and later G4.

Only read retained Flashback-clean packet references, on the existing SQLite
worker. Never derive session identity from the ARE profile or the filename.

EA F1 25 2026 Season Pack UDP layout: header 29 bytes; #1 session 926;
#4 Participants 1470; participant stride 60, name offset 10, teamId offset 5
(uint16). Version source:
https://forums.ea.com/blog/f1-games-game-info-hub-en/ea-sports%E2%84%A2-f1%C2%AE25-2026-season-pack-udp-specification/12187347
"""
from dataclasses import dataclass
import math
import struct

from session_metadata import from_packet as session_from_packet
from replay_stream_090 import ReplayTimelineError090

UNKNOWN = "Не определено"
MAX_CONTEXT_SAMPLES = 12

# Known 2026 Season Pack team ID values from the EA UDP appendix; no driver
# name or livery-based inference. Other IDs fail closed.
TEAMS_2026 = {
    0: "Mercedes", 1: "Ferrari", 2: "Red Bull Racing",
    3: "Williams", 4: "Aston Martin", 5: "Alpine", 6: "RB",
    7: "Haas", 8: "McLaren", 9: "Sauber", 104: "F1 Custom Team",
    476: "Mercedes '26", 477: "Ferrari '26",
    478: "Red Bull Racing '26", 479: "Williams '26",
    480: "Aston Martin '26", 481: "Alpine '26",
    482: "RB '26", 483: "Haas '26", 484: "McLaren '26",
    485: "Audi '26", 486: "Cadillac '26",
}


def select_context_refs_090(refs):
    """O(n) scan over already allocated compact packet-ID array, <=12 reads.

    Sample beginning, middle and end of both relevant packet types to avoid
    a stale early-only identity on long Bahrain replays. No UI SQLite I/O.
    """
    positions = {1: [], 4: []}
    for i, packet_id in enumerate(refs._ids):
        if packet_id in positions:
            positions[packet_id].append(i)
    choices = set()
    for ids in positions.values():
        if ids:
            for index in (0, len(ids)//2, len(ids)-1):
                choices.add(ids[index])
    return tuple(refs[i] for i in sorted(choices))


def _participant(packet, index):
    if (len(packet) != 1470 or packet[:2] != b"\xea\x07"
            or packet[5] != 1 or packet[6] != 4
            or not 0 <= index < 24 or not 0 <= packet[29] <= 24
            or index >= packet[29]):
        return None
    pos = 30 + 60 * index
    team_id = struct.unpack_from("<H", packet, pos + 5)[0]
    name_data = packet[pos+10:pos+42].split(b"\0", 1)[0]
    try:
        name = name_data.decode("utf-8").strip()
    except UnicodeDecodeError:
        name = ""
    if not name or any(ord(char) < 32 for char in name):
        name = None
    return {"driver": name, "team": TEAMS_2026.get(team_id),
            "team_id": team_id}


def _consensus(values):
    """Conflicting or missing verified source snapshots never create a guess."""
    values = tuple(values)
    if not values or any(value is None for value in values):
        return None
    known = set(values)
    return next(iter(known)) if len(known) == 1 else None


def decode_context_090(references, frames):
    if (len(references) != len(frames) or len(frames) > MAX_CONTEXT_SAMPLES):
        raise ReplayTimelineError090("Unbounded Replay identity sources")
    records, players, uids = [], [], set()
    source_sequences = {"session": [], "participants": []}
    for ref, frame in zip(references, frames):
        packet = frame.packet
        if (ref.sequence != frame.sequence
                or ref.capture_seconds != frame.capture_seconds
                or not math.isfinite(ref.game_seconds)
                or len(packet) < 29
                or packet[:2] != b"\xea\x07" or packet[5] != 1
                or packet[6] != ref.packet_id or packet[6] not in (1, 4)
                or struct.unpack_from("<f", packet, 15)[0] != ref.game_seconds):
            raise ReplayTimelineError090("Replay identity source mismatch")
        uid = packet[7:15]
        if not any(uid):
            raise ReplayTimelineError090("Invalid Replay identity UID")
        uids.add(uid)
        player = packet[27]
        players.append(player if player < 24 else None)
        if packet[6] == 1:
            meta = session_from_packet(packet)
            if meta is not None:
                records.append(meta)
                source_sequences["session"].append(ref.sequence)
        elif packet[6] == 4:
            source_sequences["participants"].append(ref.sequence)
    # A recording containing mixed sessions or changing controlled-player
    # indices is not given a speculative driver/team identity.
    consistent = bool(players) and len(uids) == 1 and len(set(players)) == 1 and players[0] is not None
    session_type = _consensus(m.get("session_type_id") for m in records) if records and len(uids) == 1 else None
    circuit_id = _consensus(m.get("circuit_id") for m in records) if records and len(uids) == 1 else None
    # Map ID only after consensus. Unknown fields remain truly unknown.
    from session_metadata import SESSION_TYPES, TRACKS
    driver, team_id = None, None
    participant_frames = [
        frame.packet for frame in frames if frame.packet[6] == 4]
    active_counts = tuple(
        packet[29] if len(packet) == 1470 and packet[:2] == b"\xea\x07"
        and packet[5] == 1 and packet[6] == 4 and packet[29] <= 24
        else None for packet in participant_frames)
    # Diagnostic only: a slot can contain non-empty bytes yet be outside
    # m_numActiveCars; this does NOT authorize driver identity inference.
    player_index = players[0] if consistent else None
    player_slot_name_populated = sum(
        1 for packet in participant_frames
        if player_index is not None and len(packet) == 1470
        and bool(packet[30+60*player_index+10:30+60*player_index+42]
                 .split(b"\0", 1)[0].strip()))
    player_in_active_samples = sum(
        1 for count in active_counts if count is not None
        and player_index is not None and player_index < count)
    names = {}
    if consistent:
        # m_numActiveCars can decrease as the race evolves (e.g. 22 -> 20).
        # An index outside a *later* active snapshot is not a contradicting
        # identity observation. Only compare packets in which that index
        # was within the active range; NEVER read stale trailing slot bytes.
        def trusted_observations(idx):
            return [_participant(packet, idx) for packet in participant_frames
                    if 0 <= idx < 24 and len(packet) == 1470
                    and 0 <= packet[29] <= 24 and idx < packet[29]]
        candidates = trusted_observations(players[0])
        driver = _consensus(p.get("driver") if p else None for p in candidates)
        team_id = _consensus(p.get("team_id") if p else None for p in candidates)
        # Compare *all* verified in-range observations per car. Disagreement
        # within the active range still fails closed, never selects a favorite.
        for idx in range(24):
            values = trusted_observations(idx)
            name = _consensus(p.get("driver") if p else None for p in values)
            if name:
                names[idx] = name
    reason = ("Participants #4 отсутствуют в сохранённой истории"
              if not participant_frames else
              "Идентификаторы сессии / управляемой машины расходятся"
              if not consistent else
              "Индекс управляемой машины отсутствует во всех проверенных активных снимках"
              if not player_in_active_samples else
              "Имя управляемого пилота отсутствует или противоречиво"
              if not driver else
              "Команда отсутствует, противоречива или имеет неизвестный ID"
              if team_id not in TEAMS_2026 else "Подтверждено")
    return {
        "session_type": SESSION_TYPES.get(session_type, UNKNOWN),
        "circuit": TRACKS.get(circuit_id, UNKNOWN),
        "driver": driver or UNKNOWN,
        "team": TEAMS_2026.get(team_id, UNKNOWN),
        "participant_names": names,
        "participants_status": reason,
        "participants_samples": len(participant_frames),
        "participants_active_counts": active_counts,
        "player_index_within_active_samples": player_in_active_samples,
        "player_slot_name_present_samples": player_slot_name_populated,
        "session_type_id": session_type,
        "circuit_id": circuit_id,
        "team_id": team_id if team_id in TEAMS_2026 else None,
        "player_car_index": players[0] if consistent else None,
        "session_uid": next(iter(uids)).hex() if len(uids) == 1 else None,
        "sources": {key: tuple(value) for key, value in source_sequences.items()},
    }
