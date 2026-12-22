"""Read-only 2026 dynamic channels shared by LIVE and owned Replay.
Units explicitly unknown where EA does not specify them. No diagnosis.
"""
import math
import struct

SIZES = {0: 1325, 2: 1399, 6: 1448, 13: 273}
WHEELS = ("rl", "rr", "fl", "fr")
# name, unit, packet, offset within player record (or Motion Ex payload)
SCALARS = (
    ("world_x", "m", 0, 0), ("world_y", "m", 0, 4), ("world_z", "m", 0, 8),
    ("world_vx", "m/s", 0, 12), ("world_vy", "m/s", 0, 16), ("world_vz", "m/s", 0, 20),
    ("yaw", "rad", 0, 42), ("pitch", "rad", 0, 46), ("roll", "rad", 0, 50),
    ("lap_distance", "m", 2, 20), ("total_distance", "m", 2, 24),
    ("steer", "fraction", 6, 6),
    ("local_vx", "m/s", 13, 132), ("local_vy", "m/s", 13, 136),
    ("local_vz", "m/s", 13, 140),
    ("angular_vx", "rad/s", 13, 144), ("angular_vy", "rad/s", 13, 148),
    ("angular_vz", "rad/s", 13, 152),
    ("front_wheels_angle", "rad", 13, 168),
    ("chassis_yaw", "rad", 13, 204), ("chassis_pitch", "rad", 13, 208),
)
ARRAYS = (
    ("brake_temperature", "C", 6, 22, "H"),
    ("tyre_pressure", "psi", 6, 39, "f"),
    ("suspension_position", "wire", 13, 0, "f"),
    ("suspension_velocity", "wire", 13, 16, "f"),
    ("suspension_acceleration", "wire", 13, 32, "f"),
    ("wheel_speed", "wire", 13, 48, "f"),
    ("wheel_slip_ratio", "wire", 13, 64, "f"),
    ("wheel_slip_angle", "wire", 13, 80, "f"),
    ("wheel_camber", "rad", 13, 212, "f"),
)
UNITS = {name: unit for name, unit, _, _ in SCALARS}
UNITS.update({f"{name}_{w}": unit for name, unit, _, _, _ in ARRAYS for w in WHEELS})
UNITS.update({"g_lateral": "g", "g_longitudinal": "g", "g_vertical": "g",
              "sector": "code", "lap_invalid": "code", "driver_status": "code"})
PACKET_CHANNELS = {p: frozenset(
    [n for n, _, kind, _ in SCALARS if kind == p] +
    [f"{n}_{w}" for n, _, kind, _, _ in ARRAYS if kind == p for w in WHEELS] +
    (["g_lateral", "g_longitudinal", "g_vertical"] if p == 0 else
     ["sector", "lap_invalid", "driver_status"] if p == 2 else [])) for p in SIZES}


def decode_dynamics(packet):
    """Return only finite, observed channels; never synthesize missing data."""
    if not isinstance(packet, bytes) or len(packet) < 29:
        return {}
    p = packet[6]
    if (packet[:2] != b"\xea\x07" or packet[5] != 1
            or len(packet) != SIZES.get(p) or packet[27] >= 24
            or not any(packet[7:15])):
        return {}
    clock = struct.unpack_from("<f", packet, 15)[0]
    if not math.isfinite(clock) or clock < 0:
        return {}
    o = 29 + packet[27] * {0:54, 2:57, 6:59, 13:0}[p]
    out = {}
    def put(name, value):
        if not math.isfinite(value):
            return
        if name == "steer" and not -1 <= value <= 1:
            return
        if name.startswith("tyre_pressure_") and not 0 < value <= 100:
            return
        out[name] = value
    for name, _, kind, offset in SCALARS:
        if kind == p:
            put(name, struct.unpack_from("<f", packet, o+offset)[0])
    for name, _, kind, offset, fmt in ARRAYS:
        if kind == p:
            for w, v in zip(WHEELS, struct.unpack_from("<4"+fmt, packet, o+offset)):
                put(f"{name}_{w}", v)
    if p == 0:
        for name, v in zip(("g_lateral", "g_longitudinal", "g_vertical"),
                           struct.unpack_from("<3h", packet, o+36)):
            out[name] = v / 1000
    if p == 2:
        if packet[o+36] <= 2:
            out["sector"] = packet[o+36]
        if packet[o+37] <= 1:
            out["lap_invalid"] = packet[o+37]
        if packet[o+44] <= 4:
            out["driver_status"] = packet[o+44]
    return out
