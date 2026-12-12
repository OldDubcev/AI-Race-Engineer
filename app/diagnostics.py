"""Lightweight in-memory event diagnostics for opt-in bug reports.

Never scan files/SQLite, capture packets, include a path or UUID, or upload
without explicit user confirmation. Only allowlisted state changes are stored.
"""
import datetime
import json
import platform
import sys
from collections import deque

MAX_DIAGNOSTIC_BYTES = 100 * 1024
ALLOWED_FIELDS = ('app_version','os_family','os_release','runtime',
                  'created_at_utc','source','events')
SCHEMA = 'are-diagnostics-v1'
EVENTS = frozenset({'UDP_WAITING','UDP_LIVE','UDP_LOST','REPLAY_OPEN',
                    'REPLAY_CLOSE','REPLAY_BOOKMARK','LAP_COMPLETED',
                    'REPORT_LOCAL','UDP_ERROR','REPLAY_ERROR'})
_history = deque(maxlen=32)


def record_event(event):
    """Append only a fixed constant; never pass user text to this function."""
    if event not in EVENTS or not isinstance(event, str):
        raise ValueError('Неизвестный код диагностического события')
    _history.append({
        'kind': event,
        'at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec='seconds'),
    })


def snapshot(app_version):
    """A tiny, deterministic-context diagnostic record with no private data."""
    return {
        'app_version': str(app_version)[:40],
        'os_family': platform.system()[:40],
        'os_release': platform.release()[:40],
        'runtime': 'packaged' if getattr(sys,'frozen',False) else 'python',
        'created_at_utc': datetime.datetime.now(
            datetime.timezone.utc).isoformat(timespec='seconds'),
        'source': 'Race Control',
        'events': list(_history),
    }


def format_snapshot(data):
    """Strict schema, capped history, only known states and UTC timestamps."""
    if not isinstance(data, dict) or set(data) != set(ALLOWED_FIELDS):
        raise ValueError('Некорректный набор диагностических данных')
    for key in ALLOWED_FIELDS:
        if key == 'events':
            continue
        value = data[key]
        if not isinstance(value, str) or len(value) > 80:
            raise ValueError('Недопустимое диагностическое поле')
    events = data['events']
    if not isinstance(events,list) or len(events) > 32:
        raise ValueError('Недопустимое число событий')
    for event in events:
        if (not isinstance(event,dict) or set(event) != {'kind','at_utc'}
            or event['kind'] not in EVENTS
            or not isinstance(event['at_utc'],str)
            or len(event['at_utc']) > 40
            or not event['at_utc'].endswith('+00:00')):
            raise ValueError('Неизвестное диагностическое событие')
    result=json.dumps({'schema':SCHEMA,'context':data},ensure_ascii=False,
                      sort_keys=True,indent=2)
    if len(result.encode('utf-8')) > MAX_DIAGNOSTIC_BYTES:
        raise ValueError('Диагностика превышает предел 100 КиБ')
    return result


def preview(app_version):
    return format_snapshot(snapshot(app_version))
