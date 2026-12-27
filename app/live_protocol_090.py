"""ARE 0.9 LIVE domain adapter: F1 25 2026 UDP -> bounded verified snapshots.

Pure in-memory model, no Tk, socket, ProfileStore, or SQLite. Translates the
same verified packet layout as deployed 0.8.4 race.py WITHOUT importing or
modifying that signed executable entrypoint. A future host owns the sole UDP
receiver and recorder; independent feature screens consume snapshot() only.
"""
from collections import deque
from copy import deepcopy
from dataclasses import dataclass
import math
import struct
import time

from qol import PacketHealth
from setup_telemetry import decode_setup
from weekend_engineering import decode_weekend, decode_player_team
from dynamics_telemetry import decode_dynamics, PACKET_CHANNELS
from session_metadata import from_packet as session_from_packet

EXPECTED = {0: 1325, 13: 273, 1: 926, 2: 1399, 4: 1470, 5: 1233, 6: 1448, 7: 1445, 10: 1133}
VALID_PACKET_IDS = frozenset(EXPECTED)

# F1 25: 2026 Season Pack UDP spec. All official raw packet types must
# survive recording even when only a subset drives the real-time dashboard.
# https://forums.ea.com/blog/f1-games-game-info-hub-en/ea-sports%E2%84%A2-f1%C2%AE25-2026-season-pack-udp-specification/12187347
RAW_PACKET_SIZES = {
    0: 1325, 1: 926, 2: 1399, 3: 45, 4: 1470, 5: 1233,
    6: 1448, 7: 1445, 8: 1134, 9: 1062, 10: 1133,
    11: 1460, 12: 231, 13: 273, 14: 104, 15: 1231, 16: 269,
}


def is_recordable_event_packet(packet):
    """Allow a real F1 event packet into the original raw replay archive.

    Event packet #3 carries Flashback (FLBK) and Safety Car (SCAR)
    boundaries used by the original v0.8.4 Replay. It does NOT generate
    dashboard fields or a fabricated LIVE snapshot.
    """
    if (not isinstance(packet, bytes) or len(packet) != RAW_PACKET_SIZES[3]
            or packet[:2] != b"\xea\x07" or packet[5] != 1
            or packet[6] != 3 or packet[27] >= 24
            or not any(packet[7:15])):
        return False
    event = packet[29:33]
    if event == b"FLBK":
        return len(packet) >= 41
    if event == b"SCAR":
        return len(packet) >= 35
    # Other valid F1 event codes are ignored by current dashboards.
    # Do not silently drop event packets from the RAW archival stream.
    return all(65 <= byte <= 90 for byte in event)



def is_recordable_raw_packet(packet):
    """Preserve every valid 2026 packet for the ORIGINAL raw archive.

    A deliberate superset of decode_packet(): all 0..16 packet IDs are
    accepted at exact specification sizes, but unparsed IDs NEVER feed
    dashboard metrics. Event payloads are validated separately.
    """
    if (not isinstance(packet, bytes) or len(packet) < 29
            or packet[:2] != b"\xea\x07" or packet[5] != 1
            or packet[27] >= 24 or not any(packet[7:15])
            or len(packet) != RAW_PACKET_SIZES.get(packet[6])):
        return False
    if packet[6] == 3:
        return is_recordable_event_packet(packet)
    return True


def decode_packet(packet):
    """Return (session_uid, player_idx, packet_id, own_fields, field_fields).

    Reject malformed lengths/headers, non-2026 version and invalid player
    index before parsing. Existing legacy decoder offsets are preserved.
    """
    if not isinstance(packet, bytes) or len(packet) < 29:
        return None
    if (packet[:2] != b"\xea\x07" or packet[5] != 1
            or len(packet) != EXPECTED.get(packet[6])
            or packet[27] >= 24
            or not any(packet[7:15])):
        return None
    p, index = packet[6], packet[27]
    u = lambda fmt, offset: struct.unpack_from("<" + fmt, packet, offset)[0]
    own = {}
    field = {}
    if p == 1:
        own = dict(track=u("b", 30), air=u("b", 31), total=packet[32],
                   weather=packet[29], safety_car=packet[153])
        own["weekend"] = decode_weekend(packet)
        session = session_from_packet(packet)
        if session:
            own.update(session_type_id=session["session_type_id"],
                       circuit_id=session["circuit_id"])
    elif p == 5:
        setup = decode_setup(packet)
        if setup is not None:
            own["setup"] = setup.as_dict()
            own["setup_metadata"] = setup.as_metadata()
    elif p in (2, 6, 7, 10):
        offset = 29 + index * {2: 57, 6: 59, 7: 59, 10: 46}[p]
        if p == 2:
            own = dict(position=packet[offset + 32],
                       lap=packet[offset + 33],
                       lastlap=u("I", offset), current=u("I", offset + 4),
                       pit_status=packet[offset + 34], pit_stops=packet[offset + 35], penalties=packet[offset + 38],
                       result_status=packet[offset + 45])
        elif p == 6:
            own = dict(speed=u("H", offset), gear=u("b", offset + 15),
                       rpm=u("H", offset + 16),
                       surface=list(packet[offset + 30:offset + 34]),
                       inner=list(packet[offset + 34:offset + 38]),
                       throttle=u("f", offset + 2),
                       brake=u("f", offset + 10))
        elif p == 7:
            own = dict(fuel=u("f", offset + 5),
                       reserve=u("f", offset + 13),
                       compound=packet[offset + 26],
                       age=packet[offset + 27],
                       ers=u("f", offset + 37) / 40000)
        elif p == 10:
            own = dict(wear=list(struct.unpack_from("<4f", packet, offset)))
    if p == 4:
        own["player_team"] = decode_player_team(packet)
        field["names"] = {
            i: packet[40+i*60:72+i*60].split(b"\0")[0].decode(
                "utf-8", "replace")
            for i in range(min(packet[29], 24))
        }
    elif p == 2:
        field["laps"] = {
            i: dict(pos=packet[o+32], lap=packet[o+33], last=u("I", o),
                    gap=u("H", o+14)+60000*packet[o+16],
                    leader=u("H", o+17)+60000*packet[o+19])
            for i in range(24) for o in (29+i*57,)
            if 1 <= packet[o+32] <= 24
        }
    elif p == 7:
        field["tyres"] = {
            i: (packet[29+i*59+26], packet[29+i*59+27])
            for i in range(24)
        }
    elif p == 10:
        field["damage"] = list(packet[offset+24:offset+30])
        field["engine"] = list(packet[offset+38:offset+44])
    # Relative gaps are available directly from the same lap-data packet.
    # Require unique adjacent positions on the same lap, not a lapped car.
    if p == 2 and index in field["laps"]:
        me = field["laps"][index]
        for direction, pos in (("ahead", me["pos"] - 1), ("behind", me["pos"] + 1)):
            peers = [r for r in field["laps"].values()
                     if r["pos"] == pos and r["lap"] == me["lap"]]
            if len(peers) == 1:
                peer = peers[0]
                gap = me["gap"] if direction == "ahead" else peer["gap"]
                if 100 <= gap < 120000:
                    own["gap_" + direction] = gap / 1000
                if me["lap"] >= 2 and 30000 <= peer["last"] <= 300000:
                    own[direction + "_lastlap"] = peer["last"]
    if p == 10:
        own["damage_max"] = max(field["damage"])
    own.update(decode_dynamics(packet))
    return (packet[7:15], index, p, own, field)


@dataclass(frozen=True)
class LiveSnapshot090:
    # Packet 7 and LIVE RACE use percent, including readings below 1%.
    ers_unit = "percent"

    status: str
    session_uid: str | None
    player_car_index: int | None
    data: dict
    field: dict
    packet_rate: float
    age_seconds: float | None
    generation: int
    data_ages: dict | None = None  # per-channel monotonic seconds, for G4 only
    flashback_count: int = 0
    setup_timeline_epoch: int | None = None
    setup_rewinds: tuple = ()  # (epoch-local ordinal, target game seconds)


class LiveAccumulator090:
    """Bounded single-session state; caller supplies a monotonic time.

    All mutation is owned by the receiver thread. snapshot() is a deep copy
    and must be called through host's lock when used across threads.
    """
    def __init__(self, *, stale_seconds=2.0, field_ttl=3.0):
        if not (0 < stale_seconds <= 30 and 0 < field_ttl <= 30):
            raise ValueError("Invalid freshness threshold")
        self.stale_seconds = float(stale_seconds)
        self.field_ttl = float(field_ttl)
        self.health = PacketHealth(stale=stale_seconds)
        self.uid = None
        self.player = None
        self.data = {}
        self.field = {}
        self.data_at = {}
        self.field_at = {}
        self.generation = 0
        self.flashback_count = 0
        self.setup_timeline_epoch = 0
        self.setup_rewinds = deque(maxlen=128)
        self._rewind_ordinal = 0
        self._pending_target = None
        self._rewind_frame = None
        self._last_rewind = None
        self._weekend_context = None
        self._confirmed_setup = None
        self._garage_candidate = None

    def ingest(self, packet, now=None):
        now = time.monotonic() if now is None else float(now)
        if not math.isfinite(now):
            return False
        # FLBK can rewind inside the SAME lap. Lap-number regression alone
        # cannot detect that; native event packet #3 is the authoritative
        # boundary. SCAR changes the neutralization regime and invalidates
        # any pre-event trends. Preserve both packets for original Replay.
        if (is_recordable_event_packet(packet) and
                packet[29:33] in (b"FLBK", b"SCAR")):
            if (self.uid is not None and packet[7:15] == self.uid
                    and packet[27] == self.player):
                if packet[29:33] == b"FLBK":
                    target = struct.unpack_from("<f", packet, 37)[0]
                    overall = struct.unpack_from("<I", packet, 23)[0]
                    if packet == self._last_rewind and (overall or self._pending_target is not None):
                        return False
                    self.flashback_count += 1
                    self._confirmed_setup = None
                    self._garage_candidate = None
                    self._last_rewind = packet
                    if math.isfinite(target) and target >= 0:
                        self._rewind_ordinal += 1
                        self.setup_rewinds.append((self._rewind_ordinal, target))
                        self._pending_target = target
                        self._rewind_frame = overall or None
                    else:
                        # Unknown target cannot establish surviving history.
                        self._new_setup_timeline()
                self._clear_live()
            return False
        decoded = decode_packet(packet)
        if decoded is None:
            return False
        uid, player, packet_id, own, field = decoded
        same_owner = self.uid == uid and self.player == player
        if same_owner and self._rewind_frame is not None:
            overall = struct.unpack_from("<I", packet, 23)[0]
            # Overall frame ID never rewinds, unlike frame ID at byte 19.
            if overall and overall < self._rewind_frame:
                return False
        if same_owner and self._pending_target is not None:
            game = struct.unpack_from("<f", packet, 15)[0]
            if not math.isfinite(game) or not 0 <= game <= self._pending_target + 1.0:
                return False
            self._pending_target = None
        old_weekend = self._weekend_context
        new_weekend = own.get("weekend")
        # A game can reuse its UID across a session type transition. Never
        # attach old setup or participants to the new stage of that weekend.
        context_changed = (packet_id == 1 and isinstance(old_weekend, dict)
                           and (not isinstance(new_weekend, dict) or any(
                               old_weekend.get(k) != new_weekend.get(k)
                               for k in ("season_link", "weekend_link", "session_link",
                                         "session_type", "circuit_id", "formula",
                                         "game_build", "game_mode", "rule_set",
                                         "equal_car", "spectating", "network_game"))))
        if self.uid != uid or self.player != player or context_changed:
            self._new_setup_timeline()
            self._clear_live()
            self.uid, self.player = uid, player
        if packet_id == 1:
            self._weekend_context = new_weekend
        if packet_id == 5:
            # CarSetup reports live values, including temporarily different
            # or unavailable values while driving. A garage configuration is
            # not a new version unless an actual stationary garage is observed.
            meta = own.get("setup_metadata") or {}
            incoming = (own.get("setup"), meta.get("engine_braking_percent"), meta.get("ballast"))
            garage = (self.data.get("driver_status")==0 and self.data.get("speed",999)<=2
                      and all(0<=now-self.data_at.get(k,-float("inf"))<=.5
                              for k in ("driver_status","speed")))
            confirmed = incoming[0] is not None
            if confirmed and self._confirmed_setup is not None and incoming!=self._confirmed_setup:
                candidate=self._garage_candidate
                confirmed=(garage and candidate is not None and candidate[0]==incoming
                           and now-candidate[1]>=.5)
                if garage and (candidate is None or candidate[0]!=incoming):
                    self._garage_candidate=(incoming,now)
                elif not garage:
                    self._garage_candidate=None
            else:
                self._garage_candidate=None
            if confirmed:
                self._confirmed_setup=incoming
                self._garage_candidate=None
            elif self._confirmed_setup is not None:
                # Raw recorder still receives the original datagram. Never
                # refresh old values or forward a conflict as a setup edit.
                for key in ("setup","setup_metadata"):
                    self.data.pop(key,None)
                    self.data_at.pop(key,None)
                self.health.record(now)
                return False
        elif ((packet_id==2 and own.get("driver_status")!=0)
                or (packet_id==6 and own.get("speed",999)>2)):
            self._garage_candidate=None
        for key in PACKET_CHANNELS.get(packet_id, ()):
            self.data.pop(key, None)
            self.data_at.pop(key, None)
        if packet_id == 5:
            # A blank/malformed player slot must invalidate previous setup.
            for key in ("setup", "setup_metadata"):
                self.data.pop(key, None)
                self.data_at.pop(key, None)
        if packet_id == 2:
            for key in ("gap_ahead", "gap_behind", "ahead_lastlap", "behind_lastlap"):
                self.data.pop(key, None)
                self.data_at.pop(key, None)
        for key, value in own.items():
            self.data[key] = value
            self.data_at[key] = now
        for key, value in field.items():
            self.field[key] = value
            self.field_at[key] = now
        self.health.record(now)
        return True

    def _new_setup_timeline(self):
        self.setup_timeline_epoch += 1
        self.setup_rewinds.clear()
        self._rewind_ordinal = 0
        self._pending_target = self._rewind_frame = self._last_rewind = None
        self._weekend_context = None
        self._confirmed_setup = None
        self._garage_candidate = None

    def invalidate(self):
        """Clear all retained details when switching source/profile."""
        self.uid = self.player = None
        self._new_setup_timeline()
        self._clear_live()

    def _clear_live(self):
        """Invalidate freshness and tactical trends, not session identity."""
        self.data.clear()
        self.field.clear()
        self.data_at.clear()
        self.field_at.clear()
        self.health = PacketHealth(stale=self.stale_seconds)
        self._garage_candidate = None
        self.generation += 1

    def snapshot(self, now=None):
        now = time.monotonic() if now is None else float(now)
        status = self.health.status(now)
        name = status["state"]
        if name != "LIVE":
            # Never keep displaying yesterday's fuel / another pilot's
            # peloton after UDP disconnect.
            own, field, own_ages = {}, {}, {}
        else:
            own = {key: deepcopy(value)
                   for key, value in self.data.items()
                   if 0 <= now-self.data_at[key] < (
                       15.0 if key == "player_team" else self.field_ttl)}
            own_ages = {key: now - self.data_at[key] for key in own}
            field = {key: deepcopy(value)
                     for key, value in self.field.items()
                     if 0 <= now-self.field_at[key] < (
                         60 if key == "names" else self.field_ttl)}
        return LiveSnapshot090(
            status=name, session_uid=self.uid.hex() if self.uid else None,
            player_car_index=self.player,
            data=own, field=field,
            packet_rate=status.get("rate", 0.0),
            age_seconds=status.get("age"),
            generation=self.generation, data_ages=own_ages,
            flashback_count=self.flashback_count,
            setup_timeline_epoch=self.setup_timeline_epoch,
            setup_rewinds=tuple(self.setup_rewinds))

