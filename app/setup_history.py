"""Read-only setup history derived from existing owned clean recording bytes.

No extra database or migration: profile export/restore already preserves
recordings. No speculative setup reconstruction or cross-revision A/B.
Run on existing authorized Replay worker, never on the LIVE/Tk thread.
"""
from dataclasses import dataclass
import math
import struct

from setup_telemetry import SetupSnapshot, decode_setup, SetupSelection
from weekend_engineering import decode_weekend, decode_player_team, weekend_key
from replay_stream_090 import ReplayTimelineError090

MAX_ROWS = 256
MAX_VERSIONS = 512
MAX_REF_SCAN = 2_000_000


@dataclass(frozen=True)
class SetupVersion:
    recording_id: str
    profile_id: str
    sequence: int
    capture_seconds: float
    game_seconds: float
    session_type: int | None
    weekend_key: tuple | None
    setup: SetupSnapshot
    break_before: bool
    car_revision: str | None = None


@dataclass(frozen=True)
class SetupHistory:
    versions: tuple
    status: str
    scanned_references: int


def read_setup_history(cursor, index, *, recording_id, session_uid,
                       player_index):
    """Extract observed configuration changes from the retained timeline.

    Caller must use the authoritative selected-profile cursor and index.
    A bounded batch reads #1/#4/#5 and recent #2/#6 driving context. A seam resets context/dedup;
    incomplete context never silently inherits another recording's identity.
    """
    if (not isinstance(recording_id, str) or not recording_id
            or not isinstance(session_uid, str) or len(session_uid) != 16
            or type(player_index) is not int or not 0 <= player_index < 24):
        raise ValueError("Invalid setup history identity")
    try:
        uid = bytes.fromhex(session_uid)
    except ValueError as exc:
        raise ValueError("Invalid setup history UID") from exc
    if len(uid) != 8 or not any(uid):
        raise ValueError("Invalid setup history UID")
    if index.unresolved_flashback or index.unresolved_restart:
        raise ReplayTimelineError090("Unresolved setup history")
    cursor._authorized()
    refs = index.references
    if len(refs) > MAX_REF_SCAN:
        raise ReplayTimelineError090("Setup history scan limit")
    versions, pending = [], []
    ctx, team, previous_values = None, None, None
    prev_seq = None
    epoch = 0
    last_epoch = None
    pending_break = False
    gate=SetupSelection()

    def consume(batch):
        nonlocal ctx, team, previous_values, last_epoch, pending_break, gate
        if not batch:
            return
        frames = cursor.read_sequences([r.sequence for r,_ in batch])
        if len(frames) != len(batch):
            raise ReplayTimelineError090("Incomplete setup history batch")
        for (r, current_epoch), frame in zip(batch,frames):
            p = frame.packet
            if (len(p)<29 or p[7:15]!=uid or p[27]!=player_index
                    or frame.sequence!=r.sequence
                    or frame.capture_seconds!=r.capture_seconds
                    or p[6]!=r.packet_id
                    or not math.isfinite(r.game_seconds) or r.game_seconds<0
                    or struct.unpack_from("<f",p,15)[0]!=r.game_seconds):
                raise ReplayTimelineError090("Setup history source mismatch")
            if last_epoch is not None and current_epoch != last_epoch:
                ctx, team, previous_values = None, None, None
                gate=SetupSelection()
                pending_break = True
            last_epoch = current_epoch
            if r.packet_id == 1:
                new = decode_weekend(p)
                if (ctx is not None and new is not None
                        and any(ctx.get(k)!=new.get(k) for k in
                                ("session_link","weekend_link","session_type","formula",
                                 "game_build","circuit_id"))):
                    previous_values, team = None, None
                    gate=SetupSelection()
                    pending_break = True
                ctx = new
            elif r.packet_id == 4:
                new_team = decode_player_team(p)
                if team is not None and new_team != team:
                    previous_values = None
                    gate=SetupSelection()
                    pending_break = True
                team = new_team
            elif r.packet_id in (2,6):
                gate.motion_packet(p,r.capture_seconds)
            else:
                setup = decode_setup(p)
                candidate=((setup.values,setup.engine_braking_percent,setup.ballast)
                           if setup is not None else None)
                if not gate.consider(candidate,r.capture_seconds,r.game_seconds):
                    continue
                key = weekend_key(cursor.profile_id,ctx,team)
                signature = (setup.values, key, ctx.get("session_type") if ctx else None)
                if previous_values == signature:
                    continue
                if len(versions) >= MAX_VERSIONS:
                    raise ReplayTimelineError090("Setup version limit exceeded")
                versions.append(SetupVersion(
                    recording_id,cursor.profile_id,r.sequence,r.capture_seconds,
                    r.game_seconds,ctx.get("session_type") if ctx else None,
                    key,setup,pending_break))
                previous_values = signature
                pending_break = False

    compact=hasattr(refs,"_ids") and hasattr(refs,"_sequences")
    motion={}
    def enqueue(ref,current_epoch):
        pending.append((ref,current_epoch))
        if len(pending)==MAX_ROWS:
            consume(pending)
            pending.clear()
    for i in range(len(refs)):
        if i % 4096 == 0:
            cursor._authorized()
        r=None if compact else refs[i]
        seq=refs._sequences[i] if compact else r.sequence
        kind=refs._ids[i] if compact else r.packet_id
        if prev_seq is not None and seq != prev_seq+1:
            epoch += 1
            motion.clear()
        prev_seq = seq
        if kind in (2,6):
            motion[kind]=refs[i] if compact else r
        elif kind in (1,4,5):
            # Latest driving observations are enough to establish phase;
            # avoid reading every high-rate telemetry datagram from SQLite.
            for ref in sorted(motion.values(),key=lambda r:r.sequence):
                enqueue(ref,epoch)
            motion.clear()
            enqueue(refs[i] if compact else r,epoch)
    consume(pending)
    cursor._authorized()
    return SetupHistory(tuple(versions),"observed" if versions else "unknown",len(refs))


def select_weekend_versions(histories, key):
    """Group display only. Missing IDs never match; no performance comparison."""
    if key is None:
        return ()
    return tuple(v for history in histories for v in history.versions
                 if v.weekend_key == key and v.profile_id == key[0])
