"""FEAT-014: read-only, same-recording comparison of measured completed laps.

This intentionally does *not* draw speed/throttle/brake curves or a distance
delta. Historical Replay snapshots do not currently retain a validated,
continuous lap-distance coordinate. Aligning sparse telemetry by guessed
distance or normalized elapsed time would produce unjustified conclusions.
"""
from lap_analytics import completed_laps


class LapComparisonError(ValueError):
    """The source cannot support the requested measured lap comparison."""


def compare_two_laps(rows, first_lap, second_lap):
    """Compare two different fully completed laps from the SAME clean Replay.

    `rows` must be from replay.load(recording, clean=True): the caller is
    responsible for applying ownership checks when opening that recording.
    No SQLite, timestamps or snapshots are modified.
    """
    for lap in (first_lap, second_lap):
        if type(lap) is not int or lap < 1:
            raise LapComparisonError('Номер круга должен быть целым положительным числом')
    if first_lap == second_lap:
        raise LapComparisonError('Выберите два разных завершённых круга')

    measured = completed_laps(rows)
    by_lap = {item['lap']: item for item in measured}
    if first_lap not in by_lap or second_lap not in by_lap:
        raise LapComparisonError(
            'Один из кругов не завершён или не имеет подтверждённого времени')

    a = by_lap[first_lap]
    b = by_lap[second_lap]
    delta = b['time_ms'] - a['time_ms']
    return {
        'first': {'lap': a['lap'], 'time_ms': a['time_ms']},
        'second': {'lap': b['lap'], 'time_ms': b['time_ms']},
        'delta_b_minus_a_ms': delta,
        'faster': 'first' if delta > 0 else 'second' if delta < 0 else 'tie',
        'source': 'measured',
        'scope': 'same_recording',
        'alignment': 'lap_time_only',
        'distance_aligned_channels': None,
        'explanation': (
            'Разница измеренных времён завершённых кругов. '
            'Сравнение скорости, газа, тормоза и ERS по расстоянию '
            'недоступно без проверенных координат телеметрии.'
        ),
    }
