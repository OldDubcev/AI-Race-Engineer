"""Read-only LIVE/Replay quality-of-life indicators.

No network socket ownership, SQL writes or speculative strategy estimates.
All elapsed-time calculations use a monotonic clock supplied by caller.
"""
from collections import deque
import math

class PacketHealth:
    """Tiny rolling valid UDP packet-rate window with recoverable states."""
    def __init__(self, window=3.0, stale=2.0):
        self.window = float(window)
        self.stale = float(stale)
        self.samples = deque()
        self.last = None

    def record(self, now):
        now = float(now)
        if not math.isfinite(now):
            return
        if self.last is not None and now < self.last:
            self.samples.clear()
        self.last = now
        self.samples.append(now)
        self._trim(now)

    def _trim(self, now):
        while self.samples and self.samples[0] < now - self.window:
            self.samples.popleft()

    def status(self, now, replay=False):
        if replay:
            return {'state': 'REPLAY', 'age': None, 'rate': None}
        now = float(now)
        if self.last is None:
            return {'state': 'ОЖИДАНИЕ UDP', 'age': None, 'rate': 0.0}
        if not math.isfinite(now) or now < self.last:
            self.samples.clear()
            self.last = None
            return {'state': 'ОЖИДАНИЕ UDP', 'age': None, 'rate': 0.0}
        self._trim(now)
        age = now - self.last
        if age >= self.stale:
            return {'state': 'СИГНАЛ ПОТЕРЯН', 'age': age, 'rate': 0.0}
        interval = max(1.0, min(self.window, now - self.samples[0]
                              if self.samples else self.window))
        return {'state': 'LIVE', 'age': age,
                'rate': round(len(self.samples) / interval, 1)}


def last_completed_lap(rows, current_index=None):
    """Return measured lap number/time only after a reliable lap transition.

    Inputs are (clock, snapshot) rows from retained Flashback-cleansed Replay.
    Missing start/end samples cannot support fuel/tyre/ERS consumption deltas.
    """
    if not rows:
        return None
    limit = len(rows) if current_index is None else max(0, min(len(rows), current_index + 1))
    prev = None
    result = None
    for _clock, frame in rows[:limit]:
        if not isinstance(frame, dict):
            continue
        data = frame.get('data')
        if not isinstance(data, dict):
            continue
        lap, last = data.get('lap'), data.get('lastlap')
        if type(lap) is not int or lap < 1:
            continue
        if prev is not None and lap == prev + 1 and type(last) is int and last > 0:
            result = {'lap': prev, 'time_ms': last,
                      'compound': data.get('compound') if type(data.get('compound')) is int else None,
                      'source': 'measured'}
        elif prev is not None and lap < prev:
            result = None
        prev = lap
    return result


def lap_text(record, formatter):
    if record is None:
        return 'ПОСЛЕДНИЙ ЗАВЕРШЁННЫЙ КРУГ: нет данных'
    compounds = {16: 'Soft', 17: 'Medium', 18: 'Hard', 7: 'Inter', 8: 'Wet'}
    tyre = compounds.get(record.get('compound'), 'неизвестно')
    return ('КРУГ ' + str(record['lap']) + '  •  '
            + formatter(record['time_ms']) + '  •  шины: ' + tyre
            + '  •  топливо/износ: нет подтверждённых точек')

def completed_lap_index(rows):
    """One-pass prefix index for O(1) Replay seek; no DB reads per repaint."""
    result = []
    previous = None
    current = None
    for _clock, frame in rows:
        data = frame.get('data', {}) if isinstance(frame, dict) else {}
        lap, last = data.get('lap'), data.get('lastlap')
        if type(lap) is int and lap >= 1:
            if previous is not None and lap == previous + 1 and type(last) is int and last > 0:
                current = {'lap': previous, 'time_ms': last,
                           'compound': data.get('compound')
                           if type(data.get('compound')) is int else None,
                           'source': 'measured'}
            elif previous is not None and lap < previous:
                current = None
            previous = lap
        result.append(current)
    return result

def next_completed_lap(previous_frame, current_frame, previous_result):
    """O(1) incremental LIVE projection for a newly saved snapshot."""
    previous = previous_frame.get('data', {}) if isinstance(previous_frame, dict) else {}
    current = current_frame.get('data', {}) if isinstance(current_frame, dict) else {}
    prev_lap, lap = previous.get('lap'), current.get('lap')
    if type(prev_lap) is not int or type(lap) is not int:
        return previous_result
    if lap < prev_lap:
        return None
    last = current.get('lastlap')
    if lap == prev_lap + 1 and type(last) is int and last > 0:
        return {'lap': prev_lap, 'time_ms': last,
                'compound': current.get('compound')
                if type(current.get('compound')) is int else None,
                'source': 'measured'}
    return previous_result
