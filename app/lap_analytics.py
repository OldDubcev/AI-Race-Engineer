"""Deterministic, read-only lap-pace analytics for retained F1 Replay snapshots.

This module deliberately does not infer a laptime from packet timestamps:
the only accepted value is the game's positive integer `lastlap` on a
consecutive lap-number transition. Keep it independent of Tk and SQLite so
it can be tested using synthetic and historical Replay snapshots.
"""
import math
import statistics

MAX_LAP_TIME_MS = 3_600_000


def completed_laps(rows):
    """Return unique, measured completed laps in chronological order.

    `rows` is an iterable of (clock, snapshot) pairs from `replay.load(clean=True)`.
    Invalid frames are ignored. A rewind invalidates later seen lap numbers;
    no data are written back to the source recording.

    Compound at the crossing snapshot is metadata only; it is not taken as
    proof of the tyre worn throughout the preceding lap.
    """
    result = []
    previous_lap = None
    previous_clock = None

    for item in rows:
        try:
            clock, frame = item
        except (TypeError, ValueError):
            continue
        if type(clock) not in (int, float) or not math.isfinite(clock):
            continue
        if previous_clock is not None and clock < previous_clock:
            # Timeline discontinuity: do not mix measurements on either side.
            result.clear()
            previous_lap = None
        previous_clock = clock

        data = frame.get('data') if isinstance(frame, dict) else None
        if not isinstance(data, dict):
            continue
        lap = data.get('lap')
        if type(lap) is not int or lap < 1:
            continue

        if previous_lap is not None and lap < previous_lap:
            # A Flashback may undo previously observed completed laps.
            result[:] = [entry for entry in result if entry['lap'] < lap]
            previous_lap = lap
            continue

        if previous_lap is not None and lap == previous_lap + 1:
            ms = data.get('lastlap')
            if type(ms) is int and 0 < ms <= MAX_LAP_TIME_MS:
                result[:] = [entry for entry in result if entry['lap'] != previous_lap]
                result.append({'lap': previous_lap,
                               'time_ms': ms,
                               'crossing_clock': clock,
                               'source': 'measured'})
        previous_lap = lap

    return result


def pace_summary(laps):
    """Return measured statistics, or explicit unavailable values.

    Does not silently filter pit/in/out laps: without verified pit markers
    we must not pretend to know a representative clean-air stint pace.
    """
    valid = []
    for lap in laps:
        if not isinstance(lap, dict):
            continue
        ms = lap.get('time_ms')
        number = lap.get('lap')
        if type(number) is int and number >= 1 and type(ms) is int and 0 < ms <= MAX_LAP_TIME_MS:
            valid.append((number, ms))
    if not valid:
        return {'count': 0, 'best_lap': None, 'best_ms': None,
                'mean_ms': None, 'median_ms': None, 'spread_ms': None,
                'stdev_ms': None, 'source': 'unavailable'}
    times = [ms for _, ms in valid]
    best_lap, best = min(valid, key=lambda x: x[1])
    return {'count': len(valid), 'best_lap': best_lap, 'best_ms': best,
            'mean_ms': statistics.fmean(times),
            'median_ms': statistics.median(times),
            'spread_ms': max(times) - min(times),
            'stdev_ms': statistics.pstdev(times),
            'source': 'measured',
            'note': 'Все завершённые круги; пит-стопы и in/out laps не исключены без данных.'}
