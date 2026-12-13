"""Verified 2026 Active Aero observations and state transitions.

F1 25 2026 Season Pack, packet 16 (Car Telemetry 2), 29-byte header
and 24 * 10-byte car records. A shared, source-agnostic domain utility:
LIVE and G3 Replay can consume the same observations. It never infers
DRS, physical wing angles, or missed transitions from sparse UDP.
"""
from dataclasses import dataclass
import math
import struct

PACKET_SIZE_2026_AERO = 269
CARS_2026 = 24
CAR_RECORD_SIZE = 10


@dataclass(frozen=True)
class AeroObservation090:
    session_uid: bytes
    player_car_index: int
    mode: str  # "corner" or "straight" (game-reported)
    available: bool
    activation_distance_m: int
    capture_seconds: float


@dataclass(frozen=True)
class AeroTransition090:
    session_uid: bytes
    player_car_index: int
    previous_mode: str
    current_mode: str
    capture_seconds: float


def decode_active_aero_2026(packet, *, capture_seconds):
    """Return one verified player-car sample, or None if absent/untrusted.

    Official CarTelemetry2Data (per car, 10 bytes):
      mode:u8, available:u8, activation_distance:u16,
      overtake_available:u8, overtake_active:u8,
      overtake_activation_distance:u16, regulations2026:u8,
      driving_wrong_way:u8.
    An F2 or pre-2026 car may still use the 2026 UDP *format*;
    regulations2026 is checked before interpreting its aero status.
    """
    if (type(packet) is not bytes or len(packet) != PACKET_SIZE_2026_AERO
            or packet[:2] != b"\xea\x07"
            or packet[5] != 1 or packet[6] != 16
            or packet[27] >= CARS_2026 or not any(packet[7:15])
            or type(capture_seconds) not in (int, float)
            or not math.isfinite(capture_seconds)
            or capture_seconds < 0):
        return None
    index = packet[27]
    offset = 29 + index * CAR_RECORD_SIZE
    mode, available = packet[offset:offset + 2]
    regulations = packet[offset + 8]
    if regulations != 1 or mode not in (0, 1) or available not in (0, 1):
        return None
    distance = struct.unpack_from("<H", packet, offset + 2)[0]
    return AeroObservation090(
        session_uid=packet[7:15],
        player_car_index=index,
        mode="straight" if mode == 1 else "corner",
        available=bool(available),
        activation_distance_m=distance,
        capture_seconds=float(capture_seconds),
    )


class AeroTransitionTracker090:
    """Track only *observed* switches; first sample is a baseline.

    Disconnected streams, seek/Flashback, identity changes must invalidate.
    Gaps over max_gap_seconds establish a new baseline: an unobserved
    switch is never fabricated. Caller drives time from monotonic LIVE
    reception or RAW Replay capture offset, never wall clock.
    """

    def __init__(self, *, max_gap_seconds=2.0):
        if (type(max_gap_seconds) not in (int, float)
                or not math.isfinite(max_gap_seconds)
                or not 0 < max_gap_seconds <= 60):
            raise ValueError("Invalid aero freshness threshold")
        self.max_gap_seconds = float(max_gap_seconds)
        self.previous = None

    def reset(self):
        self.previous = None

    def observe(self, sample):
        if not isinstance(sample, AeroObservation090):
            raise TypeError("Only verified aero observations may be tracked")
        prev = self.previous
        self.previous = sample
        if prev is None:
            return None
        if (prev.session_uid != sample.session_uid
                or prev.player_car_index != sample.player_car_index
                or sample.capture_seconds < prev.capture_seconds
                or sample.capture_seconds - prev.capture_seconds > self.max_gap_seconds):
            return None
        if prev.mode == sample.mode:
            return None
        return AeroTransition090(
            session_uid=sample.session_uid,
            player_car_index=sample.player_car_index,
            previous_mode=prev.mode,
            current_mode=sample.mode,
            capture_seconds=sample.capture_seconds,
        )
