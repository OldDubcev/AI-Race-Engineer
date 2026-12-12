"""Pure, bounded rendering data for an opt-in ARE 0.9 Replay overview.

Consumes the already measured view-model: never reads SQLite, guesses track
distance, invents speed traces or treats empty telemetry as zero.
No Tk imports, allocations proportional to at most MAX_CHART_LAPS.
"""
MAX_CHART_LAPS = 300


def format_lap_ms(value):
    """Render only positive measured millisecond lap times."""
    if type(value) is not int or not 0 < value <= 3_600_000:
        return "—"
    minutes, remain = divmod(value, 60_000)
    seconds, ms = divmod(remain, 1000)
    return f"{minutes}:{seconds:02d}.{ms:03d}"


def build_chart_geometry(points, width=720, height=230, padding=22):
    """Return chart geometry with explicit gaps; does not interpolate samples.

    Input is a `pace_trend` sequence, ordered by lap. Output coordinates are
    logical pixel positions for an eventual Tk canvas. Missing laps split
    the line, never joined artificially. Each point remains *measured*.
    """
    if not isinstance(points, (tuple, list)):
        raise ValueError("Точки графика должны быть списком")
    if len(points) > MAX_CHART_LAPS:
        raise ValueError("Слишком много кругов для интерактивного графика")
    if type(padding) is not int or padding < 0 or padding > 80:
        raise ValueError("Недопустимый отступ")
    if not all(type(x) is int and 2 * padding < x <= 10_000
               for x in (width, height)):
        raise ValueError("Недопустимая область графика")

    validated = []
    previous = None
    for item in points:
        if not isinstance(item, dict):
            raise ValueError("Недопустимая точка графика")
        lap, ms = item.get("lap"), item.get("time_ms")
        if type(lap) is not int or lap < 1 or type(ms) is not int or not 0 < ms <= 3_600_000:
            raise ValueError("В график попало неподтверждённое измерение")
        if previous is not None and lap <= previous:
            raise ValueError("Номера кругов должны возрастать")
        validated.append((lap, ms))
        previous = lap

    if not validated:
        return {"points": (), "segments": (), "range_ms": None,
                "lap_range": None}
    min_time = min(ms for _, ms in validated)
    max_time = max(ms for _, ms in validated)
    lo, hi = validated[0][0], validated[-1][0]
    span_lap = max(1, hi - lo)
    span_time = max(1, max_time - min_time)
    left, top = padding, padding
    usable_w = width - 2 * padding
    usable_h = height - 2 * padding
    result = tuple(
        {"lap": lap, "time_ms": ms,
         "x": left + (lap - lo) / span_lap * usable_w,
         "y": top + (max_time - ms) / span_time * usable_h}
        for lap, ms in validated
    )
    segments = []
    current = []
    for point in result:
        if current and point["lap"] != current[-1]["lap"] + 1:
            if len(current) > 1:
                segments.append(tuple((v["x"], v["y"]) for v in current))
            current = []
        current.append(point)
    if len(current) > 1:
        segments.append(tuple((v["x"], v["y"]) for v in current))
    return {"points": result, "segments": tuple(segments),
            "range_ms": (min_time, max_time), "lap_range": (lo, hi)}


def read_overview(model):
    """Safely select only measured preview fields; no guessed UI data."""
    if not isinstance(model, dict) or model.get("source") != "retained-replay":
        return {"status": "unavailable", "message": "Запись Replay не загружена"}
    if model.get("availability") != "ready":
        return {"status": "unavailable", "message": "Нет подтверждённых кругов"}
    summary = model.get("pace")
    trend = model.get("trend")
    panel_keys = model.get("panel_keys", ())
    if (not isinstance(summary, dict)
            or not isinstance(trend, (list, tuple))
            or not isinstance(panel_keys, (list, tuple))
            or "pace-trend" not in panel_keys
            or summary.get("source") != "measured"
            or type(summary.get("count")) is not int
            or summary["count"] != len(trend)
            or summary["count"] < 1):
        return {"status": "unavailable", "message": "Нет подтверждённых данных"}
    try:
        chart = build_chart_geometry(trend)
    except (TypeError, ValueError):
        return {"status": "unavailable", "message": "Некорректные данные графика"}
    measured = [point["time_ms"] for point in chart["points"]]
    if summary.get("best_ms") != min(measured):
        return {"status": "unavailable", "message": "Несоответствие измеренных времён"}
    best = format_lap_ms(summary.get("best_ms"))
    if best == "—":
        return {"status": "unavailable", "message": "Время круга неизвестно"}
    comp = model.get("comparison")
    compare_text = None
    if "two-lap-compare" in panel_keys and isinstance(comp, dict) and comp.get("source") == "measured":
        first, second, delta = comp.get("first"), comp.get("second"), comp.get("delta_b_minus_a_ms")
        if (isinstance(first, dict) and isinstance(second, dict)
                and type(first.get("lap")) is int and type(second.get("lap")) is int
                and format_lap_ms(first.get("time_ms")) != "—"
                and format_lap_ms(second.get("time_ms")) != "—"
                and type(delta) is int and
                delta == second["time_ms"] - first["time_ms"]):
            label = "равны" if delta == 0 else ("второй быстрее" if delta < 0 else "первый быстрее")
            compare_text = f"Круги {first['lap']} / {second['lap']}: {abs(delta) / 1000:.3f} с · {label}"
    return {"status": "ready", "best": best, "count": summary["count"],
            "chart": chart, "comparison": compare_text,
            "source_label": "REPLAY · измеренные времена кругов"}
