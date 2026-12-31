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


# Additional measurement channels for SETUP Intelligence (2026).
from aero_telemetry_090 import decode_active_aero_2026

SETUP_SIGNAL_SIZES={6:1448,7:1445,10:1133,13:273,16:269}
SETUP_SIGNAL_SCALARS={
    6: (("drs_active","code",18,"B"),),
    7: (("traction_control","code",0,"B"),("abs_enabled","code",1,"B"),
        ("live_brake_bias","percent",3,"B"),("actual_compound","code",25,"B"),
        ("engine_power","W",29,"f"),("electric_power","W",33,"f"),
        ("ers_deploy_mode","code",41,"B")),
    10: tuple((name,"percent",24+i,"B") for i,name in enumerate(
        ("front_left_wing_damage","front_right_wing_damage","rear_wing_damage",
         "floor_damage","diffuser_damage","sidepod_damage"))),
    13: (("cog_height","wire",128,"f"),("angular_ax","rad/s2",156,"f"),
        ("angular_ay","rad/s2",160,"f"),("angular_az","rad/s2",164,"f"),
        ("front_aero_height","wire",188,"f"),("rear_aero_height","wire",192,"f"),
        ("front_roll_angle","wire",196,"f"),("rear_roll_angle","wire",200,"f")),
}
SETUP_SIGNAL_ARRAYS={6:(("surface_type","code",55,"B"),),
        13:(("wheel_lat_force","wire",96,"f"),("wheel_long_force","wire",112,"f"),
            ("wheel_vert_force","wire",172,"f"),("wheel_camber_gain","rad",228,"f"))}
SETUP_SIGNAL_UNITS={name:unit for fields in SETUP_SIGNAL_SCALARS.values() for name,unit,_,_ in fields}
SETUP_SIGNAL_UNITS.update({name+"_"+w:unit for fields in SETUP_SIGNAL_ARRAYS.values() for name,unit,_,_ in fields for w in WHEELS})
SETUP_SIGNAL_UNITS.update({"active_aero_mode":"code","active_aero_available":"code","active_aero_distance":"m"})
SETUP_SIGNAL_CHANNELS={kind:tuple([name for name,_,_,_ in SETUP_SIGNAL_SCALARS.get(kind,())]+
                      [name+"_"+w for name,_,_,_ in SETUP_SIGNAL_ARRAYS.get(kind,()) for w in WHEELS])
          for kind in SETUP_SIGNAL_SIZES}
SETUP_SIGNAL_CHANNELS[16]=("active_aero_mode","active_aero_available","active_aero_distance")
CODE_LIMITS={"drs_active":1,"traction_control":2,"abs_enabled":1,"live_brake_bias":100,"ers_deploy_mode":3}

def decode_setup_signals(packet):
    if (not isinstance(packet,bytes) or len(packet)<29 or packet[:2]!=b"\xea\x07"
            or packet[5]!=1 or packet[27]>=24 or not any(packet[7:15])
            or len(packet)!=SETUP_SIGNAL_SIZES.get(packet[6])):
        return {}
    kind=packet[6]
    clock=struct.unpack_from("<f",packet,15)[0]
    if not math.isfinite(clock) or clock<0:
        return {}
    if kind==16:
        a=decode_active_aero_2026(packet,capture_seconds=clock)
        return ({"active_aero_mode":int(a.mode=="straight"),"active_aero_available":int(a.available),
                 "active_aero_distance":a.activation_distance_m} if a else {})
    o=29+packet[27]*{6:59,7:59,10:46,13:0}[kind]
    result={}
    def put(name,value):
        if not math.isfinite(value):
            return
        if name in CODE_LIMITS and not 0<=value<=CODE_LIMITS[name]:
            return
        if name.endswith("_damage") and not 0<=value<=100:
            return
        # Keep unknown surface codes out of engineering gates. 0 is tarmac;
        # other known/unknown codes are not a claim of grip.
        if name.startswith("surface_type_") and not 0<=value<=11:
            return
        if name=="actual_compound" and value not in (7,8,16,17,18,19,20,21,22):
            return
        result[name]=value
    for name,_,offset,fmt in SETUP_SIGNAL_SCALARS.get(kind,()):
        put(name,struct.unpack_from("<"+fmt,packet,o+offset)[0])
    for name,_,offset,fmt in SETUP_SIGNAL_ARRAYS.get(kind,()):
        for w,v in zip(WHEELS,struct.unpack_from("<4"+fmt,packet,o+offset)):
            put(name+"_"+w,v)
    return result
