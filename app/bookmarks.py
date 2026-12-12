"""Crash-safe Replay bookmarks, separate from immutable telemetry SQLite.

Versioned JSON sidecar beside the selected recording. No original DB writes.
"""
import json
import os
import pathlib
import tempfile
import uuid

MAX_MARKERS = 128
MAX_BYTES = 64 * 1024
FORMAT = 'are-replay-bookmarks-v1'


class BookmarkError(ValueError):
    pass


def sidecar(recording):
    path = pathlib.Path(recording)
    if path.suffix.lower() != '.sqlite' or path.is_symlink() or not path.is_file():
        raise BookmarkError('Запись Replay недоступна')
    return path.with_name(path.name + '.bookmarks.json')


def _validate(markers):
    if not isinstance(markers, list) or len(markers) > MAX_MARKERS:
        raise BookmarkError('Слишком много закладок')
    seen = set()
    for marker in markers:
        if not isinstance(marker, dict) or set(marker) != {'id', 'clock', 'label'}:
            raise BookmarkError('Неверный формат закладки')
        if (not isinstance(marker['id'], str) or len(marker['id']) != 32
            or any(ch not in '0123456789abcdef' for ch in marker['id'])
            or marker['id'] in seen):
            raise BookmarkError('Повторный или неверный идентификатор')
        seen.add(marker['id'])
        if type(marker['clock']) not in (int, float) or not 0 <= marker['clock'] <= 1e9:
            raise BookmarkError('Неверное время закладки')
        if not isinstance(marker['label'], str) or not 1 <= len(marker['label']) <= 80:
            raise BookmarkError('Недопустимое название закладки')
    return markers


def read(recording):
    path = sidecar(recording)
    if not path.exists():
        return []
    if path.is_symlink() or path.stat().st_size > MAX_BYTES:
        raise BookmarkError('Недопустимый файл закладок')
    try:
        doc = json.loads(path.read_text(encoding='utf-8'))
        if set(doc) != {'format', 'markers'} or doc['format'] != FORMAT:
            raise BookmarkError('Неизвестная версия закладок')
        return _validate(doc['markers'])
    except (OSError, UnicodeError, ValueError, TypeError, KeyError) as exc:
        raise BookmarkError('Закладки повреждены: исходная запись не затронута') from exc


def write(recording, markers):
    path = sidecar(recording)
    _validate(markers)
    content = json.dumps({'format': FORMAT, 'markers': markers},
                         ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if len(content) > MAX_BYTES:
        raise BookmarkError('Слишком много данных закладок')
    if path.is_symlink() or path.parent.is_symlink():
        raise BookmarkError('Нельзя сохранять закладки через ссылку')
    fd, name = tempfile.mkstemp(prefix='.bookmarks-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
    finally:
        pathlib.Path(name).unlink(missing_ok=True)


def add(recording, clock, label):
    label = str(label).strip()
    clock = float(clock)
    markers = read(recording)
    marker = {'id': uuid.uuid4().hex, 'clock': clock, 'label': label}
    _validate(markers + [marker])
    markers.append(marker)
    write(recording, markers)
    return marker


def delete(recording, marker_id):
    markers = read(recording)
    new = [x for x in markers if x['id'] != marker_id]
    if len(new) == len(markers):
        raise BookmarkError('Закладка уже удалена')
    write(recording, new)


def rename(recording, marker_id, label):
    markers = read(recording)
    found = False
    for marker in markers:
        if marker['id'] == marker_id:
            marker['label'] = str(label).strip()
            found = True
    if not found:
        raise BookmarkError('Закладка не найдена')
    write(recording, markers)
