"""Read-only, fail-closed LIVE projections for independently mounted ARE screens.

Only received, still-fresh F1 25 telemetry from LiveSnapshot090 is eligible.
No network, SQLite, Tk, profile mutation, synthetic fallback or estimation.
"""
import math
from types import MappingProxyType

LIVE = "LIVE"
OWN = ("speed", "gear", "rpm", "position", "lap", "lastlap", "current",
       "track", "air", "fuel", "reserve", "ers", "compound", "age",
       "wear", "surface", "inner", "throttle", "brake")
COMPOUNDS = MappingProxyType({16:"Soft",17:"Medium",18:"Hard",7:"Intermediate",8:"Wet"})


def _number(value, low=None, high=None, *, integer=False):
    if integer and type(value) is not int:
        return None
    if not integer and type(value) not in (int, float):
        return None
    if not math.isfinite(value) or (low is not None and value < low) or (high is not None and value > high):
        return None
    return value


def _time(ms):
    valid = _number(ms, 1, 3_600_000, integer=True)
    if valid is None:
        return "—"
    mm, rem = divmod(valid, 60_000)
    ss, milli = divmod(rem, 1000)
    return f"{mm}:{ss:02d}.{milli:03d}"


def _empty():
    return {"source":"unavailable", "status":"Ожидание UDP", "identity":None,
            "car":{}, "peloton":(), "packet_rate":None}


def project_live(snapshot):
    """Produce bounded, plain Python view model with no invented F1 values."""
    model = _empty()
    if (getattr(snapshot, "status", None) != LIVE
            or type(getattr(snapshot, "player_car_index", None)) is not int
            or not 0 <= snapshot.player_car_index < 24
            or not getattr(snapshot, "session_uid", None)
            or not isinstance(getattr(snapshot, "data", None), dict)
            or not isinstance(getattr(snapshot, "field", None), dict)):
        return model
    data = snapshot.data
    field = snapshot.field
    car = {}
    for key in ("speed", "rpm"):
        n = _number(data.get(key), 0, 500 if key=="speed" else 25_000, integer=True)
        if n is not None:
            car[key] = n
    for key, low, high in (("gear", -1, 8), ("position", 1, 24),
                           ("lap", 1, 250), ("age", 0, 250)):
        n = _number(data.get(key), low, high, integer=True)
        if n is not None:
            car[key] = n
    for key, low, high in (("fuel", 0, 200), ("reserve", -100, 100),
                           ("ers", 0, 100), ("throttle", 0, 1), ("brake", 0, 1)):
        n = _number(data.get(key), low, high)
        if n is not None:
            car[key] = n
    for key in ("lastlap", "current"):
        if _number(data.get(key), 1, 3_600_000, integer=True) is not None:
            car[key] = data[key]
    compound = data.get("compound")
    if type(compound) is int and compound in COMPOUNDS:
        car["compound"] = COMPOUNDS[compound]
    for key in ("wear", "surface", "inner"):
        values = data.get(key)
        if (isinstance(values, (tuple,list)) and len(values)==4
                and all(_number(v,0,100 if key=="wear" else 255) is not None for v in values)):
            car[key] = tuple(values)
    names = field.get("names", {})
    tyres = field.get("tyres", {})
    laps = field.get("laps", {})
    names = names if isinstance(names, dict) else {}
    tyres = tyres if isinstance(tyres, dict) else {}
    laps = laps if isinstance(laps, dict) else {}
    peloton = []
    for idx, info in list(laps.items())[:24]:
        if (type(idx) is not int or not 0 <= idx < 24 or not isinstance(info,dict)):
            continue
        pos = _number(info.get("pos"), 1, 24, integer=True)
        lap = _number(info.get("lap"), 0, 250, integer=True)
        if pos is None or lap is None:
            continue
        name = names.get(idx)
        if not isinstance(name,str) or not name.strip():
            name = f"Болид {idx}"
        name = name[:64]
        tyre = tyres.get(idx)
        compound_name, age = "—", None
        if isinstance(tyre,(tuple,list)) and len(tyre)==2:
            if type(tyre[0]) is int:
                compound_name = COMPOUNDS.get(tyre[0],"—")
            age = _number(tyre[1],0,250,integer=True)
        def gap(key):
            val = _number(info.get(key),0,3_600_000,integer=True)
            return f"+{val/1000:.3f}" if val is not None else "—"
        peloton.append({"car_index":idx,"pos":pos,"name":name,"lap":lap,
                        "gap":gap("gap"),"leader":gap("leader"),
                        "last":_time(info.get("lastlap")),
                        "tyre":compound_name,"age":age,
                        "player":idx==snapshot.player_car_index})
    peloton.sort(key=lambda item:(item["pos"],item["name"]))
    rate = _number(getattr(snapshot,"packet_rate",None),0,20_000)
    return {"source":"live-f1-25", "status":"LIVE",
            "identity":(snapshot.session_uid,snapshot.player_car_index,snapshot.generation),
            "car":car,"peloton":tuple(peloton),"packet_rate":rate}
