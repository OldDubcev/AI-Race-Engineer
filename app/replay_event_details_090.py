"""F1 25 2026 PacketEventData (45 bytes): typed, evidence-bound details.

Only valid named car indices are rendered. Names come from retained clean
Participants #4 snapshots for the same selected session; otherwise car indices
remain explicit. Do not equate packet messages with unique racing incidents.
Official EA 2026 Season Pack Telemetry Output Structures, EventDataDetails.
"""
import math
import struct

# The official UDP appendix supplies these numeric values; do not
# infer race-control meaning from English Event code alone.
PENALTY_TYPES_090 = {
    0:"проезд по пит-лейну", 1:"Stop & Go", 2:"штраф на стартовой решётке",
    3:"напоминание о наказании", 4:"временной штраф",
    5:"предупреждение", 6:"дисквалификация",
    7:"исключение из прогревочного круга", 8:"превышение времени стоянки",
    9:"нарушение правил шин",
    10:"аннулирован текущий круг",
    11:"аннулированы текущий и следующий круги",
    12:"аннулирован текущий круг (без указанной причины)",
    13:"аннулированы текущий и следующий круги (без причины)",
    14:"аннулированы текущий и предыдущий круги",
    15:"аннулированы текущий и предыдущий круги (без причины)",
    16:"сход", 17:"таймер чёрного флага",
}
INFRINGEMENT_TYPES_090 = {
    3:"серьёзное столкновение",4:"незначительное столкновение",
    7:"срезка поворота с выигрышем времени",
    8:"обгон при срезке поворота",9:"несколько обгонов при срезке",
    10:"пересечение линии выезда с пит-лейна",
    11:"игнорирование синих флагов",
    12:"игнорирование жёлтых флагов",
    17:"превышение скорости на пит-лейне",
    25:"срезка поворота с аннулированием круга",
    26:"выезд за пределы трассы с аннулированием круга",
    30:"касание стены с аннулированием круга",
    31:"использование Flashback с аннулированием круга",
    32:"сброс болида на трассу с аннулированием круга",
    34:"фальстарт", 35:"столкновение с Safety Car",
    36:"незаконный обгон под Safety Car",
    37:"нарушение темпа Safety Car",
    38:"нарушение темпа Virtual Safety Car",
    41:"сход из-за механической неисправности",
    42:"сход из-за повреждений", 53:"обязательный пит-стоп",
}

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
            return (f"Сообщение об обгоне: {one} → {two}",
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
            # Warnings, lap invalidations and reminders are not all
            # time penalties. The code controls the precise heading.
            heading = ("Аннулирование круга" if 10 <= penalty <= 15
                       else "Предупреждение" if penalty == 5
                       else "Решение дирекции гонки")
            decision = PENALTY_TYPES_090.get(penalty, f"код {penalty}")
            infringement_text = INFRINGEMENT_TYPES_090.get(
                infringement, f"код нарушения {infringement}")
            desc = f"{heading}: {one} · {decision} · {infringement_text}"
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
