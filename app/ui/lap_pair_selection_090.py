"""Pure ARE 0.9 measurement-only lap pair selection.

Uses verified Replay overview presentation chart points already in memory.
Never reopens a SQLite recording, guesses telemetry or mutates a model.
"""
from ui.overview_presentation_090 import format_lap_ms


def options(prepared):
    """Available (lap_number, milliseconds) from an approved Replay chart."""
    if not isinstance(prepared, dict) or prepared.get("status") != "ready":
        return ()
    points = prepared.get("chart", {}).get("points", ())
    if not isinstance(points, (tuple, list)):
        return ()
    result = []
    previous = 0
    for point in points:
        if not isinstance(point, dict):
            return ()
        lap, ms = point.get("lap"), point.get("time_ms")
        if (type(lap) is not int or lap <= previous
                or format_lap_ms(ms) == "—"):
            return ()
        previous = lap
        result.append((lap, ms))
    return tuple(result)


def compare(prepared, first_lap, second_lap):
    """Return display-only comparison of two distinct measured laps.

    A pair is valid only when both laps occur in the *same* validated
    in-memory overview. Delta convention: B minus A (negative = B faster).
    """
    if type(first_lap) is not int or type(second_lap) is not int:
        raise ValueError("Выберите номера двух измеренных кругов")
    if first_lap == second_lap:
        raise ValueError("Для сравнения выберите два разных круга")
    known = dict(options(prepared))
    if first_lap not in known or second_lap not in known:
        raise ValueError("Выбранный круг не принадлежит проверенной записи Replay")
    a, b = known[first_lap], known[second_lap]
    delta = b - a
    relation = ("одинаковое время" if delta == 0 else
                "круг B быстрее" if delta < 0 else "круг A быстрее")
    return {
        "first_lap": first_lap,
        "second_lap": second_lap,
        "first_ms": a,
        "second_ms": b,
        "delta_b_minus_a_ms": delta,
        "text": f"Круги {first_lap} / {second_lap}: "
                f"{abs(delta) / 1000:.3f} с · {relation}",
        "source": "measured",
    }
