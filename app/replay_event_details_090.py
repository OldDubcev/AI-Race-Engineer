"""F1 25 2026 PacketEventData (45 bytes): typed, evidence-bound details.

Only valid named car indices are rendered. Names come from retained clean
Participants #4 snapshots for the same selected session; otherwise car indices
remain explicit. Do not equate packet messages with unique racing incidents.
Official EA 2026 Season Pack Telemetry Output Structures, EventDataDetails.
"""
import math
import struct

UNKNOWN_CAR = "болид"

def _car(index, participants):
    if type(index) is not int or not 0 <= index < 24:
        return None
    name = participants.get(index) if participants else None
    return name if isinstance(name, str) and name.strip() else f"машина (индекс UDP {index})"

def decode_event_details_090(packet, participants=None):
    if (not isinstance(packet, bytes) or len(packet) != 45
            or packet[:2] != b"\xea\x07" or packet[5] != 1
            or packet[6] != 3):
        return None
    code = packet[29:33].decode("ascii", "replace")
    d = packet[33:45]
    if code == "OVTK":
        a, b = d[0], d[1]
        one, two = _car(a, participants), _car(b, participants)
        if one and two and a != b:
            return (f"Обгон: {one} → {two}",
                    (a, b), ("overtaker", a, "overtaken", b))
    elif code == "COLL":
        a, b, severity = d[:3]
        one, two = _car(a, participants), _car(b, participants)
        if one and two and a != b and severity in (0, 1, 2):
            levels = ("незначительное", "среднее", "сильное")
            return (f"Столкновение: {one} и {two} · {levels[severity]}",
                    (a, b), ("car1", a, "car2", b, "severity", severity))
    elif code == "SPTP":
        idx = d[0]
        speed = struct.unpack_from("<f", d, 1)[0]
        one = _car(idx, participants)
        if one and math.isfinite(speed) and 0 <= speed <= 450:
            return (f"Замер скорости: {one} · {speed:.1f} км/ч",
                    (idx,), ("car", idx, "speed_kph", round(speed, 3)))
    elif code == "PENA":
        penalty, infringement, idx, other, seconds, lap, places = d[:7]
        one = _car(idx, participants)
        if one:
            other_name = _car(other, participants) if other != 255 else None
            desc = f"Штраф: {one} · тип {penalty}, нарушение {infringement}"
            if other_name:
                desc += f" · другой участник: {other_name}"
            desc += f" · круг {lap}"
            return (desc, (idx,) if not other_name else (idx, other),
                    ("car", idx, "other", other, "type", penalty,
                     "infringement", infringement, "seconds", seconds,
                     "lap", lap, "places", places))
    elif code == "RTMT":
        idx, reason = d[:2]
        one = _car(idx, participants)
        if one and reason <= 10:
            reasons = {1:"сход", 3:"повреждение", 6:"чёрный флаг",
                       7:"красный флаг", 8:"механическая неисправность"}
            return (f"Завершение участия: {one} · {reasons.get(reason, 'код причины '+str(reason))}",
                    (idx,), ("car", idx, "reason", reason))
    elif code == "RCWN":
        idx = d[0]
        one = _car(idx, participants)
        if one:
            return (f"Победитель: {one}", (idx,), ("car", idx))
    elif code == "SCAR":
        safety_type, action = d[:2]
        names = {0:"нет Safety Car",1:"Safety Car",2:"Virtual Safety Car",3:"Formation Lap Safety Car"}
        actions = {0:"выезд",1:"возвращается",2:"вернулся",3:"возобновление гонки"}
        if safety_type in names and action in actions:
            return (f"{names[safety_type]} · {actions[action]}",
                    (), ("type", safety_type, "action", action))
    elif code in ("CHQF", "SEND"):
        return ({"CHQF":"Клетчатый флаг", "SEND":"Конец сессии"}[code],
                (), ())
    return None
