"""Lightweight, explicit diagnostic context for bug report drafts.

No database/file scans, no profile UUIDs, hostnames, usernames, IPs, raw UDP,
network calls or telemetry recordings. This is FEAT-004's first minimal slice.
"""
import datetime
import json
import os
import platform
import sys

MAX_DIAGNOSTIC_BYTES = 100 * 1024
ALLOWED_FIELDS = ('app_version', 'os_family', 'os_release', 'runtime',
                  'created_at_utc', 'source')
SCHEMA = 'are-diagnostics-v1'


def snapshot(app_version):
    """Capture only safe, low-volume technical environment context."""
    data = {
        'app_version': str(app_version)[:40],
        'os_family': platform.system()[:40],
        'os_release': platform.release()[:40],
        'runtime': 'packaged' if getattr(sys, 'frozen', False) else 'python',
        'created_at_utc': datetime.datetime.now(
            datetime.timezone.utc).isoformat(timespec='seconds'),
        'source': 'Race Control',
    }
    return data


def format_snapshot(data):
    """Reject arbitrary fields; do not accidentally export personal data."""
    if not isinstance(data, dict) or set(data) != set(ALLOWED_FIELDS):
        raise ValueError('Некорректный набор диагностических данных')
    if any(not isinstance(value, str) or len(value) > 80 for value in data.values()):
        raise ValueError('Недопустимый размер диагностического поля')
    result = json.dumps({'schema': SCHEMA, 'context': data},
                        ensure_ascii=False, sort_keys=True, indent=2)
    if len(result.encode('utf-8')) > MAX_DIAGNOSTIC_BYTES:
        raise ValueError('Диагностический отчёт превышает предел')
    return result


def preview(app_version):
    return format_snapshot(snapshot(app_version))
