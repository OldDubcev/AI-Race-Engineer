"""Deterministic, offline Strategy Intelligence for F1 2026 telemetry.

No outside race assumptions: only full, observed lap intervals enter models.
The '60%' tyre line is a user-facing screening threshold, NOT a pit rule.
Fields are in the 2026 UDP array order: RL, RR, FL, FR.
"""

import math
import statistics

# Tyre thresholds and basic rate checks are deliberately conservative.
KNOWN_COMPOUNDS = (7, 8, 16, 17, 18)
WEAR_REFERENCE = 60.0  # hypothetical comparison line, not a safety limit


def _number(value, low=0.0, high=1e9):
    return (type(value) in (int, float) and math.isfinite(value)
            and low <= value <= high)


def valid(data):
    """Never build a strategy on incomplete/physically implausible telemetry."""
    try:
        return (type(data['lap']) is int and 1 <= data['lap'] <= 200
                and type(data['age']) is int and 0 <= data['age'] <= 255
                and data['compound'] in KNOWN_COMPOUNDS
                and isinstance(data['wear'], (list, tuple))
                and len(data['wear']) == 4
                and all(_number(w, 0, 100) for w in data['wear'])
                and _number(data['fuel'], 0, 200))
    except (TypeError, KeyError, ValueError):
        return False


def _new_set(previous, current):
    # Tyre changes can be same-compound: compound alone is insufficient.
    return (previous['compound'] != current['compound']
            or current['age'] < previous['age']
            or any(old - new > 1.5 for old, new in zip(previous['wear'], current['wear'])))


def _is_caution(data):
    # Only use a known recorded flag. An absent flag does not establish green.
    return bool(data.get('safety', 0))


def _intervals(rows):
    """Yield fully observed consecutive laps and their contextual flags.

    Anchor is the first valid frame after crossing the start/finish line. An
    incomplete interval, clock discontinuity or skipped lap is never filled in.
    """
    anchor = None
    last = None
    last_time = None
    stint = 0
    invalid = False
    caution = False
    changed = False
    gaps = 0
    pit_changes = 0
    for t, state in rows:
        if not isinstance(state, dict):
            invalid = True
            continue
        data = state.get('data')
        if not isinstance(data, dict) or not valid(data) or not _number(t, -1e9, 1e9):
            invalid = True
            continue
        if last_time is not None and t < last_time - 0.1:
            # Uncleaned replay or flashback. Never join data across the jump.
            anchor = None
            invalid = True
            gaps += 1
        last_time = t
        if last is not None:
            if data['lap'] < last['lap'] or data['lap'] > last['lap'] + 1:
                anchor = None
                invalid = True
                gaps += 1
            if _new_set(last, data):
                stint += 1
                changed = True
                pit_changes += 1
        caution = caution or _is_caution(data)
        if last is not None and data['lap'] != last['lap']:
            if data['lap'] == last['lap'] + 1 and anchor is not None:
                a_t, a, a_stint = anchor
                elapsed = t - a_t
                if not invalid and 10 <= elapsed <= 600:
                    yield (a, data, a_stint, stint, caution, changed, elapsed, gaps, pit_changes)
            anchor = (t, data, stint)
            invalid = False
            caution = _is_caution(data)
            changed = False
        elif last is None:
            # The first snapshot may be mid-lap; waiting for a boundary
            # avoids claiming that partial first lap was observed.
            anchor = None
            invalid = False
            caution = _is_caution(data)
        last = data


def _confidence(samples):
    """Evidence description, not a calibrated probability of correctness."""
    count = len(samples)
    if count < 3:
        return 'недостаточно данных'
    med = statistics.median(samples)
    spread = statistics.median(abs(x - med) for x in samples) / max(med, 0.01)
    if count >= 8 and spread < 0.20:
        return 'средняя'  # No high confidence from these packets alone.
    return 'предварительная'


def _finish_observed(rows, data):
    """Detect the final line crossing without guessing from session time alone.

    In the 2026 packet, after crossing the final line the lap number can remain
    equal to total while current lap timer resets and tyre age increases.
    """
    if type(data.get('total')) is not int or data.get('lap') != data['total']:
        return False
    last = None
    for _, state in rows[-12:]:
        a = state.get('data', {}) if isinstance(state, dict) else {}
        if not valid(a):
            continue
        if last is not None and (a['lap'] == last['lap'] == data['total']
                              and a['age'] == last['age'] + 1
                              and _number(last.get('current'), 20000, 600000)
                              and _number(a.get('current'), 0, 3000)
                              and a['current'] < last['current'] * 0.1):
            return True
        last = a
    return False


def _remaining_laps(data):
    total, lap = data.get('total'), data.get('lap')
    if type(total) is not int or not (1 <= total <= 200) or not (1 <= lap <= total):
        return None, False
    completed_fraction = None
    current, last = data.get('current'), data.get('lastlap')
    if _number(current, 0, 600_000) and _number(last, 20_000, 600_000):
        completed_fraction = min(1.0, max(0.0, current / last))
    if completed_fraction is None:
        return float(total - lap + 1), False  # Round up conservatively.
    return max(0.0, total - lap + 1 - completed_fraction), True


def assess(rows):
    """Pure structured strategy assessment; safe for LIVE and REPLAY.

    No driver/team/track is hardcoded. No voice, cloud, pit predictions or
    hidden calibration constants are invented from missing data.
    """
    if not rows:
        return {'status': 'empty', 'fuel': None, 'tyres': None}
    # Uncleaned Flashback data must never mix canceled history with the replay.
    # The canonical Replay module already removes canceled sections, but this
    # also fails conservatively when assess() receives a raw stream.
    cutoff = 0
    prev_clock, prev_lap = None, None
    for n, (clock, state) in enumerate(rows):
        a = state.get('data', {}) if isinstance(state, dict) else {}
        lap = a.get('lap') if valid(a) else None
        if (prev_clock is not None and _number(clock, -1e9, 1e9)
                and clock < prev_clock - 0.1):
            cutoff = n
        if prev_lap is not None and lap is not None and lap < prev_lap:
            cutoff = n
        if _number(clock, -1e9, 1e9):
            prev_clock = clock
        if lap is not None:
            prev_lap = lap
    if cutoff:
        rows = rows[cutoff:]
    data = rows[-1][1].get('data', {}) if isinstance(rows[-1][1], dict) else {}
    if not valid(data):
        return {'status': 'invalid', 'fuel': None, 'tyres': None}

    intervals = list(_intervals(rows))
    fuel_all = []
    wear_current = []
    # Current stint is identified from the latest actual boundary, including
    # same-compound changes and age resets inside a lap.
    current_stint = 0
    last = None
    for _, state in rows:
        a = state.get('data', {}) if isinstance(state, dict) else {}
        if not valid(a):
            continue
        if last is not None and _new_set(last, a):
            current_stint += 1
        last = a
    green_laps = 0
    caution_laps = 0
    for start, end, sa, sb, neutralized, changed, elapsed, gaps, changes in intervals:
        if neutralized:
            caution_laps += 1
            continue
        green_laps += 1
        consumption = start['fuel'] - end['fuel']
        # Fuel estimation remains independent of tyre changes. A full lap
        # containing a pit is eligible, but a negative refill/spike is not.
        if _number(consumption, 0.02, 8):
            fuel_all.append(consumption)
        if sa == sb == current_stint and not changed and end['age'] == start['age'] + 1:
            gains = [new - old for old, new in zip(start['wear'], end['wear'])]
            if all(_number(g, 0, 20) for g in gains):
                wear_current.append(gains)

    fuel_rate = statistics.median(fuel_all[-8:]) if len(fuel_all) >= 3 else None
    fuel_quality = _confidence(fuel_all)
    remaining, fractional = _remaining_laps(data)
    finished = _finish_observed(rows, data)
    if finished:
        remaining, fractional = 0.0, False
    surplus = data['fuel'] - fuel_rate * remaining if fuel_rate is not None and remaining is not None else None
    fuel = {'sample_laps': len(fuel_all), 'kg_per_lap': fuel_rate,
            'confidence': fuel_quality, 'remaining_laps': remaining,
            'uses_partial_lap': fractional, 'forecast_kg': surplus}

    tyre_rate = ([statistics.median(s[i] for s in wear_current[-8:]) for i in range(4)]
                 if len(wear_current) >= 3 else None)
    remaining_to_reference = None
    if tyre_rate is not None:
        possibilities = [(WEAR_REFERENCE - data['wear'][i]) / tyre_rate[i]
                         for i in range(4) if tyre_rate[i] > 0.01]
        if possibilities:
            remaining_to_reference = max(0.0, min(possibilities))
    tyres = {'sample_laps': len(wear_current), 'pp_per_lap': tyre_rate,
             'confidence': _confidence([sum(s)/4 for s in wear_current]),
             'to_reference_laps': remaining_to_reference,
             'reference_percent': WEAR_REFERENCE, 'compound': data['compound'],
             'age': data['age'], 'current_wear': list(data['wear'])}

    recommendation = 'Пока собираем полные круги для оценки стратегии.'
    if finished:
        recommendation = 'Финиш зафиксирован. Можно разобрать расход и износ по записи.'
    elif _is_caution(data):
        recommendation = 'Сейчас нейтрализация: темп и расход на зелёных кругах будут отличаться.'
    elif fuel_rate is not None and len(fuel_all) >= 3 and surplus is not None and surplus < -0.5:
        recommendation = 'По текущему расходу возможен дефицит топлива. Рассмотрим экономию.'
    elif (len(wear_current) >= 3 and remaining is not None
          and remaining_to_reference is not None
          and remaining_to_reference < remaining and max(data['wear']) >= 40):
        recommendation = 'Износ может достичь условной отметки до финиша. Проверим стратегию шин.'
    elif len(fuel_all) >= 3 and len(wear_current) >= 3:
        recommendation = 'Данные стабильнее; пока продолжаем наблюдать без команды на пит-стоп.'

    return {'status': 'ok', 'lap': data['lap'], 'total': data.get('total'),
            'finished_observed': finished,
            'fuel': fuel, 'tyres': tyres, 'complete_green_laps': green_laps,
            'excluded_caution_laps': caution_laps, 'pit_transitions_detected':
            current_stint,
            'recommendation': recommendation}


def metrics(rows):
    """Legacy-compatible (wear samples, fuel samples) API for diagnostics."""
    if not rows:
        return [], []
    result = assess(rows)
    if result['status'] != 'ok':
        return [], []
    # Legacy API returned individual lap samples, so recalculate without
    # exposing mutable internal state to future callers.
    valid_fuel = []
    wear = []
    last = None
    stint = 0
    for _, state in rows:
        a = state.get('data', {}) if isinstance(state, dict) else {}
        if valid(a):
            if last is not None and _new_set(last, a):
                stint += 1
            last = a
    current_stint = stint
    for a, b, sa, sb, neutralized, changed, _, _, _ in _intervals(rows):
        if neutralized: continue
        f = a['fuel'] - b['fuel']
        if _number(f, 0.02, 8): valid_fuel.append(f)
        if sa == sb == current_stint and not changed and b['age'] == a['age'] + 1:
            w = [y-x for x,y in zip(a['wear'],b['wear'])]
            if all(_number(x,0,20) for x in w):wear.append(w)
    return wear, valid_fuel


def analyse(rows, engineer_name='Инженер'):
    """Compact, cautious Russian output for the existing Tkinter analytics tab."""
    r = assess(rows)
    if r['status'] == 'empty':
        return 'Ожидание телеметрии.'
    if r['status'] != 'ok':
        return 'Недостаточно достоверных данных текущего состояния.'
    f, t = r['fuel'], r['tyres']
    lines = [f'Полные круги: топливо {f["sample_laps"]} · шины {t["sample_laps"]} (этот комплект)']
    if f['kg_per_lap'] is None:
        lines.append('Топливо: недостаточно полных зелёных кругов.')
    else:
        text = f'Расход: {f["kg_per_lap"]:.2f} кг/кр.'
        if f['forecast_kg'] is not None:
            if r['finished_observed']:
                text += f' · финишный остаток {f["forecast_kg"]:.2f} кг'
            else:
                text += f' · прогноз на финише {f["forecast_kg"]:+.2f} кг'
            if not f['uses_partial_lap'] and not r['finished_observed']:
                text += ' (консервативно)'
        lines.append(text)
    if t['pp_per_lap'] is None:
        lines.append('Износ шин: ожидаем полные круги на текущем комплекте.')
    else:
        lines.append('Износ ЗЛ / ЗП / ПЛ / ПП: ' + ' / '.join(f'{v:.2f}' for v in t['pp_per_lap']) + ' п.п./кр.')
        if t['to_reference_laps'] is not None:
            lines.append(f'До условных {t["reference_percent"]:.0f}%: ~{t["to_reference_laps"]:.1f} кр. (не пит-окно)')
    lines.append(f'Достоверность: топливо — {f["confidence"]}; шины — {t["confidence"]}.')
    if r['excluded_caution_laps']:
        lines.append(f'Исключено нейтрализованных кругов: {r["excluded_caution_laps"]}.')
    lines.append(str(engineer_name).strip()[:48] + ': ' + r['recommendation'])
    return '\n'.join(lines)
