"""Read-only player setup decoding for F1 25 UDP formats 2025/2026.

Wire validation is not proof of garage editability or parc ferme permission.
No socket, storage, or UI dependencies. Unknown/blank setup returns None.
"""
from dataclasses import dataclass
import math
import hashlib
import struct

_LAYOUTS = {2025: (22, 1133), 2026: (24, 1233)}
_RECORD = struct.Struct("<4B4f9B4fBf")
FIELDS = (
    "front_wing", "rear_wing", "on_throttle_diff", "off_throttle_diff",
    "front_camber", "rear_camber", "front_toe", "rear_toe",
    "front_suspension", "rear_suspension", "front_anti_roll_bar",
    "rear_anti_roll_bar", "front_ride_height", "rear_ride_height",
    "brake_pressure", "front_brake_bias",
    "rear_left_pressure", "rear_right_pressure",
    "front_left_pressure", "front_right_pressure",
)


def configuration_id(values):
    """Stable content identity of the twenty observed setup values, v1.

    Time, session, fuel, profile and source are observation metadata, not
    configuration. Equal ID never establishes equal car or conditions.
    Preserve decoded numeric precision and normalize signed zero only.
    """
    vals=tuple(values[k] for k in FIELDS)
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in vals):
        raise ValueError("Invalid setup configuration")
    return hashlib.sha256(b"ARE-setup-v1:" + struct.pack(
        "<20d", *(0.0 if v==0 else v for v in vals))).hexdigest()


@dataclass(frozen=True)
class SetupSnapshot:
    packet_format: int
    session_uid: str
    player_index: int
    frame_id: int
    session_time: float
    values: tuple
    fuel_load_kg: float
    engine_braking_percent: int
    ballast: int

    def as_dict(self):
        return dict(zip(FIELDS, self.values))

    @property
    def configuration_id(self):
        return configuration_id(self.as_dict())

    def as_metadata(self):
        return {
            "packet_format": self.packet_format,
            "session_uid": self.session_uid,
            "player_index": self.player_index,
            "frame_id": self.frame_id,
            "session_time": self.session_time,
            "fuel_load_kg": self.fuel_load_kg,
            "engine_braking_percent": self.engine_braking_percent,
            "ballast": self.ballast,
        }


def decode_setup(packet):
    """Decode only the selected player's slot; reject unsupported wire layouts.

    Broad wire sanity bounds are intentionally not garage slider limits.
    Engine braking, ballast and fuel are metadata, not editable setup advice.
    """
    if not isinstance(packet, bytes) or len(packet) < 29:
        return None
    fmt = int.from_bytes(packet[:2], "little")
    layout = _LAYOUTS.get(fmt)
    if (layout is None or len(packet) != layout[1]
            or packet[5] != 1 or packet[6] != 5
            or not any(packet[7:15]) or packet[27] >= layout[0]):
        return None
    offset = 29 + packet[27] * _RECORD.size
    r = _RECORD.unpack_from(packet, offset)
    clock, frame = struct.unpack_from("<fI", packet, 15)
    if not math.isfinite(clock) or clock < 0:
        return None
    if not all(math.isfinite(x) for x in r):
        return None
    if (not all(0 <= x <= 100 for x in (r[2], r[3], r[14], r[15], r[16]))
            or not all(-20 <= x <= 20 for x in r[4:8])
            or not all(0 < x <= 100 for x in r[17:21])
            or not 0 <= r[22] <= 250):
        return None
    return SetupSnapshot(fmt, packet[7:15].hex(), packet[27], frame, clock,
                         tuple(r[:16] + r[17:21]), r[22], r[16], r[21])


class SetupSelection:
    """Conservative applied-setup timeline, shared by LIVE and archive.

    A CarSetup packet observes values; it does not report a garage edit.
    In F1 25 the game can broadcast an alternate setup in the garage and
    during an out-lap, then revert while driving. Only promote a changed
    candidate observed repeatedly in the garage and again after the out-lap.
    The first valid observation is the provisional baseline. Never invent
    an applied change when the required evidence is unavailable.
    """
    def __init__(self):
        self.active = None
        self.clear_transient()

    def clear_transient(self):
        self.candidate = None
        self.garage_since = None
        self.garage_verified = False
        self.track_since = None
        self.motion = {}

    def _clear_candidate(self):
        self.candidate = None
        self.garage_since = None
        self.garage_verified = False
        self.track_since = None

    def motion_packet(self, packet, now):
        """Only player LapData/CarTelemetry; both clocks bound freshness."""
        if (len(packet)<29 or packet[:2]!=b"\xea\x07"
                or packet[5]!=1 or packet[27]>=24):
            return
        kind=packet[6]
        if kind not in (2,6) or len(packet)!={2:1399,6:1448}[kind]:
            return
        game=struct.unpack_from("<f",packet,15)[0]
        if not math.isfinite(game) or game<0 or not math.isfinite(now):
            return
        offset=29+packet[27]*({2:57,6:59}[kind])
        value=((packet[offset+44],packet[offset+34]) if kind==2
               else struct.unpack_from("<H",packet,offset)[0])
        self.motion[kind]=(now,game,value)

    def _phase(self, now, game):
        if not all(k in self.motion and 0<=now-self.motion[k][0]<=.5
                   and -.25<=game-self.motion[k][1]<=.5 for k in (2,6)):
            return "unknown"
        driver,pit=self.motion[2][2]
        speed=self.motion[6][2]
        if driver==0 and speed<=2:
            return "garage"
        if driver in (1,4) and pit==0 and speed>=20:
            return "flying"
        return "transition"

    def consider(self, signature, now, game):
        if signature is None or not math.isfinite(now) or not math.isfinite(game) or game<0:
            self._clear_candidate()
            return False
        if self.active is None or signature==self.active:
            self.active=signature
            self._clear_candidate()
            return True
        phase=self._phase(now,game)
        if phase=="garage":
            self.track_since=None
            if self.candidate!=signature:
                self.candidate=signature
                self.garage_since=now
                self.garage_verified=False
            elif now-self.garage_since>=.49:
                self.garage_verified=True
            return False
        if self.candidate!=signature or not self.garage_verified:
            self._clear_candidate()
            return False
        if phase!="flying":
            self.track_since=None
            return False
        if self.track_since is None:
            self.track_since=(now,game)
            return False
        first_now,first_game=self.track_since
        if now-first_now>=.49 and game-first_game>=.25:
            self.active=signature
            self._clear_candidate()
            return True
        return False
