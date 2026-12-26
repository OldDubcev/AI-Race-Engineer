"""Portable profile archives (v0.7): offline, versioned and non-destructive.

Archive contains profile identity and isolated SQLite backups. Import never
overwrites an existing file or another profile. Files are staged and verified
before changing the registry; on ordinary exceptions all new files are removed.
A power failure may leave unowned staged files, but never changes existing data.
"""
import contextlib
import dataclasses
import hashlib
import json
import os
import pathlib
import re
import shutil
import sqlite3
import stat
import tempfile
import time
import uuid
import zipfile

from profiles import Identity, PERSONAS, ProfileError, _uuid, _utc, _label
from bookmarks import read as read_bookmarks, BookmarkError, MAX_BYTES as MAX_BOOKMARK_BYTES

ARCHIVE_FORMAT = 'are-profile-v2'
BOOKMARK_ARCHIVE_FORMAT = 'are-profile-v3'
LEGACY_ARCHIVE_FORMAT = 'are-profile-v1'
EXPERIMENT_ARCHIVE_FORMAT = 'are-profile-v4'
from setup_experiment_store import (encode as encode_recipe, decode as decode_recipe,
    remap as remap_recipe, sources_match, insert as insert_recipe, MAX_EXPERIMENTS)
MAX_FILES = 400
MAX_RECORDING = 1024 * 1024 * 1024  # 1 GiB per SQLite recording
MAX_TOTAL = 5 * 1024 * 1024 * 1024  # 5 GiB expanded
_NAME = re.compile(r'recordings/[0-9]{4}\.sqlite\Z')
_SHA = re.compile(r'[0-9a-f]{64}\Z')

_BOOKMARK_NAME = re.compile(r'bookmarks/[0-9]{4}\.json\Z')


class PortabilityError(ProfileError):
    pass


def _digest(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _backup(source, target):
    """SQLite's online backup includes committed WAL data, without touching source."""
    source = pathlib.Path(source)
    if source.is_symlink() or not source.is_file():
        raise PortabilityError('Исходная SQLite-запись недоступна')
    try:
        with contextlib.closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',
                                               uri=True, timeout=15)) as src:
            with contextlib.closing(sqlite3.connect(target, timeout=15)) as dst:
                started = time.monotonic()

                def bounded_progress(status, remaining, total):
                    # Active SQLite writers can prevent a backup from finishing.
                    # Never leave the user staring at an endless compression stage.
                    if time.monotonic() - started > 120:
                        raise PortabilityError(
                            'Резервное копирование гонки заняло более двух минут. '
                            'Завершите запись текущей сессии, закройте другие '
                            'программы, работающие с SQLite, и повторите экспорт.')
                src.backup(dst, pages=256, progress=bounded_progress, sleep=0.1)
    except sqlite3.Error as exc:
        raise PortabilityError('Не удалось создать безопасную SQLite-копию') from exc
    _verify_sqlite(target)


def _verify_sqlite(path):
    try:
        with contextlib.closing(sqlite3.connect(
                pathlib.Path(path).resolve().as_uri()+'?mode=ro', uri=True,
                timeout=15)) as conn:
            if conn.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise PortabilityError('Повреждённая SQLite-запись')
            tables = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if not {'snapshots', 'packets'} <= tables:
                raise PortabilityError('Архив содержит неподдерживаемый тип записи')
    except sqlite3.Error as exc:
        raise PortabilityError('Не удалось прочитать SQLite в архиве') from exc


def _safe_file(store, relative):
    if (not isinstance(relative, str) or not re.fullmatch(
            r'profiles/[0-9a-f-]{36}/recordings/[^/\\]+\.sqlite', relative)
            or '..' in relative or '\\' in relative):
        raise PortabilityError('Небезопасный путь записи профиля')
    path = store.data_root / relative
    if (path.is_symlink() or (store.data_root / 'profiles').is_symlink()
            or path.parent.is_symlink() or path.parent.parent.is_symlink()
            or not path.is_file()):
        raise PortabilityError('Исходная запись профиля отсутствует')
    return path


def _report(progress, stage):
    """Send only plain strings; never access Tk from worker threads."""
    if progress is not None:
        progress(stage)


def _unique_copy_name(name, taken):
    """Reserve a human-readable name without relying on SQLite ASCII-only lower()."""
    used = {value.casefold() for value in taken}
    for number in range(1, 10001):
        suffix = ' (копия)' if number == 1 else f' (копия {number})'
        candidate = name[:48-len(suffix)].rstrip() + suffix
        if candidate.casefold() not in used:
            return candidate
    raise PortabilityError('Не удалось подобрать имя копии профиля')


def export_profile_archive(store, profile_id, target, progress=None):
    """Back up every owned SQLite, including explicitly attached Legacy races.

    Do not overwrite or alter any race file. Create ZIP fully before replacing
    requested output. A single profile export is not a full-Data backup.
    """
    _report(progress, 'Проверка выбранного профиля и списка гонок…')
    person = store.get(profile_id)
    if person is None:
        raise PortabilityError('Профиль для экспорта не найден')
    root = store.recording_dir(profile_id)
    sessions = store.session_rows(profile_id)
    experiments = store.setup_experiments(profile_id)
    native = {r[2]: list(r) for r in sessions}
    original = list(root.glob('*.sqlite')) if root.is_dir() else []
    native_files={p.relative_to(store.data_root).as_posix() for p in original}
    if not set(native) <= native_files:
        raise PortabilityError('В реестре профиля отсутствует исходная запись')
    for relative in native:
        _safe_file(store, relative)
    if any(p.is_symlink() for p in original):
        raise PortabilityError('Небезопасная ссылка в каталоге записей')
    legacy = store.legacy_assignments(profile_id)
    if len(original)+len(legacy) > MAX_FILES:
        raise PortabilityError('Слишком много записей для одного архива')
    if not original and not legacy:
        original = []
    # Account for any recording written before its owner was added to the
    # registry, rather than silently dropping it from the export.
    contents = [(p, 'owned', native.get(p.relative_to(store.data_root).as_posix()))
                for p in sorted(original)]
    for name, expected in legacy:
        p = store._legacy_path(name)
        if not p.is_file() or store._hash(p) != expected:
            raise PortabilityError('Legacy-запись отсутствует либо изменилась: '+name)
        contents.append((p, 'legacy', None))
    total = sum(p.stat().st_size for p, _, _ in contents)
    if total > MAX_TOTAL or any(p.stat().st_size > MAX_RECORDING
                              for p, _, _ in contents):
        raise PortabilityError('Размер профиля превышает лимит безопасного экспорта')
    target = pathlib.Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        raise PortabilityError('Нельзя записать архив по символической ссылке')
    temp_output = target.with_name(target.name+'.part-'+uuid.uuid4().hex)
    try:
        with tempfile.TemporaryDirectory(prefix='are-profile-export-') as tmp:
            manifest = {
                'format': ARCHIVE_FORMAT, 'profile': dataclasses.asdict(person),
                'profile_title': store.profile_title(profile_id),
                'exported_at': _utc(), 'records': [],
            }
            with zipfile.ZipFile(temp_output, 'w', compression=zipfile.ZIP_DEFLATED,
                                 compresslevel=1, allowZip64=True) as z:
                for index, (source, kind, session) in enumerate(contents):
                    name = f'recordings/{index:04d}.sqlite'
                    snapshot = pathlib.Path(tmp) / f'{index:04d}.sqlite'
                    _report(progress, f'SQLite-копия гонки {index+1} из {len(contents)}…')
                    _backup(source, snapshot)
                    size = snapshot.stat().st_size
                    if size > MAX_RECORDING:
                        raise PortabilityError('SQLite-копия превышает ограничение размера')
                    _report(progress, f'Контрольная сумма {index+1} из {len(contents)}…')
                    digest = _digest(snapshot)
                    _report(progress, f'Сжатие гонки {index+1} из {len(contents)}…')
                    done = 0
                    with snapshot.open('rb') as source_file, z.open(name, 'w', force_zip64=True) as entry:
                        while True:
                            chunk = source_file.read(8 * 1024 * 1024)
                            if not chunk:
                                break
                            entry.write(chunk)
                            done += len(chunk)
                            if done == size or done // (64 * 1024 * 1024) != (
                                    (done - len(chunk)) // (64 * 1024 * 1024)):
                                _report(progress, (
                                    f'Сжатие гонки {index+1}/{len(contents)}: '
                                    f'{done / (1024*1024):.1f} из '
                                    f'{size / (1024*1024):.1f} МиБ…'))
                    manifest['records'].append({
                        'path': name,
                        'kind': kind,
                        'original': source.name,
                        'session': session,
                        'sha256': digest,
                        'size': size,
                    })
                extras = []
                for index, (source, _kind, _session) in enumerate(contents):
                    sidecar = source.with_name(source.name + '.bookmarks.json')
                    if not sidecar.exists():
                        continue
                    if sidecar.is_symlink() or sidecar.stat().st_size > MAX_BOOKMARK_BYTES:
                        raise PortabilityError('Небезопасный файл закладок')
                    try:
                        read_bookmarks(source)
                        data = sidecar.read_bytes()
                    except (OSError, BookmarkError) as exc:
                        raise PortabilityError('Закладки не могут быть экспортированы') from exc
                    name = f'bookmarks/{index:04d}.json'
                    z.writestr(name, data)
                    extras.append({'record_index': index, 'path': name,
                                   'sha256': hashlib.sha256(data).hexdigest(),
                                   'size': len(data)})
                if extras:
                    manifest['format'] = BOOKMARK_ARCHIVE_FORMAT
                    manifest['bookmarks'] = extras
                if experiments:
                    manifest['format'] = EXPERIMENT_ARCHIVE_FORMAT
                    manifest['bookmarks'] = extras
                    manifest['experiments'] = [
                        {'payload':encode_recipe(recipe,profile_id),'created_at':created}
                        for _,recipe,created in experiments]
                    # Match the exact session ledger embedded in the archive.
                    for _,recipe,_ in experiments:
                        sources_match(recipe,[r['session'] for r in manifest['records']
                                              if r['session'] is not None])
                _report(progress, 'Сохранение манифеста профиля…')
                document=json.dumps(manifest,ensure_ascii=False,sort_keys=True,indent=2).encode('utf-8')
                if len(document)>256*1024:
                    raise PortabilityError('Манифест слишком большой')
                z.writestr('manifest.json',document)
        _report(progress, 'Завершение экспорта…')
        os.replace(temp_output, target)
    finally:
        if temp_output.exists():
            temp_output.unlink()
    return len(contents)


def _inspect_archive(source):
    """Parse ZIP structure and manifest without trusting names or sizes."""
    try:
        with zipfile.ZipFile(source) as z:
            items = z.infolist()
            if len(items) > MAX_FILES*2+1 or not items or any(
                    i.is_dir() or i.flag_bits & 1 or i.file_size > MAX_RECORDING
                    or (i.create_system == 3 and stat.S_ISLNK(i.external_attr >> 16))
                    for i in items):
                raise PortabilityError('Недопустимая структура ZIP')
            names = [i.filename for i in items]
            if len(names) != len(set(names)) or names.count('manifest.json') != 1:
                raise PortabilityError('Повторяющиеся или отсутствующие файлы')
            if any(name != 'manifest.json' and not _NAME.fullmatch(name)
                   and not _BOOKMARK_NAME.fullmatch(name) for name in names):
                raise PortabilityError('Недопустимое имя файла в ZIP')
            if sum(i.file_size for i in items) > MAX_TOTAL:
                raise PortabilityError('Архив слишком большой')
            info = z.getinfo('manifest.json')
            if info.file_size > 256*1024:
                raise PortabilityError('Манифест слишком большой')
            data = json.loads(z.read('manifest.json'))
            if not isinstance(data, dict) or not isinstance(data.get('records'), list):
                raise PortabilityError('Неподдерживаемый формат архива')
            if data.get('format') in (ARCHIVE_FORMAT, BOOKMARK_ARCHIVE_FORMAT, EXPERIMENT_ARCHIVE_FORMAT):
                required = {'format', 'profile', 'profile_title', 'exported_at', 'records'}
                if data['format'] in (BOOKMARK_ARCHIVE_FORMAT, EXPERIMENT_ARCHIVE_FORMAT):
                    required.add('bookmarks')
                if data['format'] == EXPERIMENT_ARCHIVE_FORMAT:
                    required.add('experiments')
                if set(data) != required:
                    raise PortabilityError('Неверные поля архива профиля')
                title = _label(data['profile_title'], 'Название профиля')
            elif data.get('format') == LEGACY_ARCHIVE_FORMAT:
                if set(data) != {'format', 'profile', 'exported_at', 'records'}:
                    raise PortabilityError('Неверные поля старого архива')
                title = None
            else:
                raise PortabilityError('Неподдерживаемый формат архива')
            person = Identity(**data['profile'])
            _uuid(person.profile_id)
            _uuid(person.engineer_id)
            if person.persona not in PERSONAS or person.language != 'ru':
                raise PortabilityError('Неподдерживаемые настройки инженера')
            records = data['records']
            extras = data.get('bookmarks', [])
            if not isinstance(extras, list) or len(extras) > MAX_FILES:
                raise PortabilityError('Некорректный список закладок')
            extra_names = {e.get('path') for e in extras if isinstance(e, dict)}
            if len(extra_names) != len(extras):
                raise PortabilityError('Повторяющиеся закладки')
            if len(records) > MAX_FILES or set(names) != (
                    {'manifest.json'} | {r['path'] for r in records} | extra_names):
                raise PortabilityError('Несовпадение списка файлов')
            if len({r['path'] for r in records}) != len(records):
                raise PortabilityError('Дублирующиеся записи в манифесте')
            for item in records:
                if set(item) != {'path', 'kind', 'original', 'session', 'sha256', 'size'}:
                    raise PortabilityError('Неверные поля записи')
                if (not _NAME.fullmatch(item['path']) or
                    item['kind'] not in ('owned', 'legacy') or
                    not _SHA.fullmatch(item['sha256']) or
                    type(item['size']) is not int or
                    item['size'] != z.getinfo(item['path']).file_size):
                    raise PortabilityError('Некорректная запись манифеста')
                if item['session'] is not None and (
                    not isinstance(item['session'], list) or len(item['session']) != 10
                    or item['session'][1] != person.profile_id):
                    raise PortabilityError('Некорректное владение в манифесте')
            for entry in extras:
                if (not isinstance(entry, dict) or
                    set(entry) != {'record_index','path','sha256','size'} or
                    type(entry['record_index']) is not int or
                    not 0 <= entry['record_index'] < len(records) or
                    not _BOOKMARK_NAME.fullmatch(entry['path']) or
                    entry['path'] != f"bookmarks/{entry['record_index']:04d}.json" or
                    not isinstance(entry['sha256'], str) or
                    not _SHA.fullmatch(entry['sha256']) or
                    type(entry['size']) is not int or
                    not 0 < entry['size'] <= MAX_BOOKMARK_BYTES or
                    z.getinfo(entry['path']).file_size != entry['size']):
                    raise PortabilityError('Некорректное вложение закладок')
            experiment_entries=data.get('experiments',[])
            if not isinstance(experiment_entries,list) or len(experiment_entries)>MAX_EXPERIMENTS:
                raise PortabilityError('Некорректный список экспериментов')
            sessions=[r['session'] for r in records if r['session'] is not None]
            if experiment_entries and len({r[0] for r in sessions})!=len(sessions):
                raise PortabilityError('Повторяющиеся UUID сессий')
            experiments=[]
            seen=set()
            for entry in experiment_entries:
                if (not isinstance(entry,dict) or set(entry)!={'payload','created_at'}
                        or not isinstance(entry['created_at'],str) or not 1<=len(entry['created_at'])<=40):
                    raise PortabilityError('Некорректный эксперимент')
                recipe=decode_recipe(entry['payload'],person.profile_id)
                sources_match(recipe,sessions)
                raw=encode_recipe(recipe,person.profile_id)
                if raw in seen:
                    raise PortabilityError('Повторяющийся эксперимент')
                seen.add(raw)
                experiments.append((recipe,entry['created_at']))
            return person, records, (title or person.pilot_name), extras, experiments
    except (OSError, zipfile.BadZipFile, KeyError, TypeError, ValueError,
            UnicodeDecodeError, sqlite3.Error) as exc:
        if isinstance(exc, PortabilityError):
            raise
        raise PortabilityError('ZIP-профиль повреждён или несовместим') from exc


def inspect_profile_archive(source):
    """Display identity and count before making a user-controlled import choice."""
    person, records, _title, _extras, _experiments = _inspect_archive(source)
    return person, len(records)


def import_profile_archive(store, source, mode='preserve', target_profile_id=None,
                           progress=None):
    """Import as original identity, explicit copy, or safe merge with same UUID.

    Never silently merge by pilot/team name. Entire ZIP validated and staged
    before any registry or profile files are touched.
    """
    if mode not in ('preserve', 'copy', 'merge'):
        raise PortabilityError('Неизвестный режим импорта')
    _report(progress, 'Проверка структуры архива…')
    original, records, archive_title, bookmarks_meta, experiments = _inspect_archive(source)
    source = pathlib.Path(source)
    if not source.is_file() or source.is_symlink():
        raise PortabilityError('Файл ZIP не найден')
    if mode == 'copy':
        profile_id = str(uuid.uuid4())
        engineer_id = str(uuid.uuid4())
    else:
        profile_id = original.profile_id
        engineer_id = original.engineer_id
    if target_profile_id is not None and (
        mode != 'merge' or target_profile_id != profile_id):
        raise PortabilityError('Объединять можно только тот же UUID профиля')
    current = store.get(profile_id)
    if mode == 'merge':
        if current is None or current.engineer_id != original.engineer_id:
            raise PortabilityError('Для объединения требуется исходный профиль и инженер')
    else:
        if current is not None:
            raise PortabilityError('Этот UUID уже существует. Выберите «Копия».')
        with store._db() as db:
            if db.execute('SELECT 1 FROM deleted_profiles WHERE profile_id=?',
                          (profile_id,)).fetchone():
                raise PortabilityError('Этот UUID находится в архиве удалённых профилей')
    root = store.recording_dir(profile_id)
    if mode != 'merge' and root.exists() and any(root.iterdir()):
        raise PortabilityError('На диске уже есть записи с этим UUID. Импорт остановлен.')
    copied = []
    inserted = 0
    with tempfile.TemporaryDirectory(prefix='.profile-stage-', dir=store.data_root) as tmp:
        stage = pathlib.Path(tmp)
        with zipfile.ZipFile(source) as z:
            for index, item in enumerate(records):
                path = stage / f'{index:04d}.sqlite'
                _report(progress, f'Распаковка гонки {index+1} из {len(records)}…')
                with z.open(item['path']) as src, path.open('wb') as dst:
                    shutil.copyfileobj(src, dst, length=1024*1024)
                _report(progress, f'Проверка гонки {index+1} из {len(records)}…')
                if path.stat().st_size != item['size'] or _digest(path) != item['sha256']:
                    raise PortabilityError('Контрольная сумма записи не совпадает')
                _verify_sqlite(path)
            for entry in bookmarks_meta:
                index = entry['record_index']
                target = stage / f'markers_{index:04d}.json'
                with z.open(entry['path']) as src, target.open('wb') as dst:
                    shutil.copyfileobj(src, dst)
                data = target.read_bytes()
                if (len(data) != entry['size'] or
                    hashlib.sha256(data).hexdigest() != entry['sha256']):
                    raise PortabilityError('Контрольная сумма закладок не совпадает')
                try:
                    document = json.loads(data)
                    from bookmarks import FORMAT, _validate
                    if set(document) != {'format','markers'} or document['format'] != FORMAT:
                        raise ValueError('schema')
                    _validate(document['markers'])
                except (ValueError, TypeError, KeyError, UnicodeError) as exc:
                    raise PortabilityError('Повреждённые закладки в архиве') from exc
        bookmark_indices = {entry['record_index'] for entry in bookmarks_meta}
        root.mkdir(parents=True, exist_ok=True)
        try:
            _report(progress, 'Проверка существующих записей и UUID…')
            with store._db() as db, db:
                if mode != 'merge':
                    now = _utc()
                    label = original.pilot_name
                    title = archive_title
                    created_at = original.created_at
                    if mode == 'copy':
                        taken = [row[0] for row in db.execute(
                            'SELECT t.title FROM profile_titles t '
                            'UNION SELECT p.pilot_name FROM profiles p '
                            'WHERE NOT EXISTS(SELECT 1 FROM profile_titles t '
                            'WHERE t.profile_id=p.profile_id)')]
                        title = _unique_copy_name(title, taken)
                        created_at = now
                    db.execute('INSERT INTO profiles VALUES (?,?,?)',
                               (profile_id, label, created_at))
                    db.execute('INSERT INTO profile_titles VALUES (?,?)',
                               (profile_id, title))
                    db.execute('INSERT INTO engineers VALUES (?,?,?,?,?)',
                               (engineer_id, profile_id, original.engineer_name,
                                original.persona, original.language))
                    db.execute('INSERT INTO profile_metadata VALUES (?,?,?,?)',
                               (profile_id, now, now,
                                original.created_at if mode == 'copy' else None))
                existing = {}
                existing_ids = {}
                native = db.execute('SELECT '+store._SESSION_COLUMNS+
                                    ' FROM sessions WHERE profile_id=?',
                                    (profile_id,)).fetchall()
                for index, row in enumerate(native):
                    p = store.data_root / row[2]
                    if not p.is_file() or p.is_symlink():
                        raise PortabilityError('Отсутствует существующая запись профиля')
                    snapshot = stage / f'existing_{index:04d}.sqlite'
                    _backup(p, snapshot)
                    canonical = _digest(snapshot)
                    existing.setdefault(canonical,set()).add(row[0])
                    snapshot.unlink()
                    existing_ids[row[0]]=canonical
                # A legacy race already assigned to this profile can be in an
                # imported archive too. Compare canonical SQLite backups.
                legacy = db.execute(
                    'SELECT recording_name,sha256 FROM legacy_assignments '
                    'WHERE profile_id=?', (profile_id,)).fetchall()
                for index, (name, raw_digest) in enumerate(legacy):
                    p = store._legacy_path(name)
                    if not p.is_file() or store._hash(p) != raw_digest:
                        raise PortabilityError('Legacy-запись изменилась: '+name)
                    snapshot = stage / f'legacy_{index:04d}.sqlite'
                    _backup(p, snapshot)
                    existing.setdefault(_digest(snapshot),set()).add(None)
                    snapshot.unlink()
                recording_map={}
                for index, item in enumerate(records):
                    _report(progress, f'Регистрация гонки {index+1} из {len(records)}…')
                    digest = item['sha256']
                    session = item['session']
                    source_session = session[0] if session else None
                    if mode != 'copy' and source_session in existing_ids:
                        if existing_ids[source_session] != digest:
                            raise PortabilityError('UUID сессии занят другими данными')
                        recording_map[source_session]=source_session
                        continue
                    # For same-content data without a stable session UUID,
                    # duplicates are safe to skip. Distinct session UUIDs
                    # remain separate even if SQLite bytes happen to match.
                    if (source_session is None or item['kind'] == 'legacy') and digest in existing:
                        continue
                    src = stage / f'{index:04d}.sqlite'
                    filename = 'import_'+digest[:24]+f'_{index:04d}.sqlite'
                    dst = root / filename
                    if dst.exists() or dst.is_symlink():
                        raise PortabilityError('Файл уже существует. Импорт остановлен: '+filename)
                    os.replace(src, dst)
                    copied.append(dst)
                    if index in bookmark_indices:
                        marker_dst = dst.with_name(dst.name + '.bookmarks.json')
                        if marker_dst.exists() or marker_dst.is_symlink():
                            raise PortabilityError('Закладки назначения уже существуют')
                        os.replace(stage / f'markers_{index:04d}.json', marker_dst)
                        copied.append(marker_dst)
                    sid = source_session if mode != 'copy' and source_session else str(uuid.uuid4())
                    relative = dst.relative_to(store.data_root).as_posix()
                    metadata = session[3:] if session else [None]*7
                    db.execute(
                        'INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?,?)',
                        (sid, profile_id, relative, metadata[0], metadata[1],
                         metadata[2], metadata[3], metadata[4], metadata[5],
                         metadata[6] or _utc()))
                    if source_session is not None:
                        recording_map[source_session]=sid
                    existing_ids[sid] = digest
                    existing.setdefault(digest,set()).add(sid)
                    inserted += 1
                try:
                    for recipe,created in experiments:
                        insert_recipe(db,profile_id,remap_recipe(recipe,profile_id,recording_map),created)
                except (ValueError,TypeError) as exc:
                    raise PortabilityError('Эксперименты не соответствуют импортируемым записям') from exc
                active = db.execute(
                    "SELECT value FROM preferences WHERE key='active_profile'").fetchone()
                if not active:
                    db.execute("INSERT INTO preferences(key,value) VALUES('active_profile',?)",
                               (profile_id,))
        except Exception:
            for p in copied:
                if p.exists():
                    p.unlink()
            raise
    _report(progress, 'Импорт завершён. Проверка итогов…')
    return {'profile_id': profile_id, 'imported': inserted,
            'duplicates': len(records)-inserted, 'mode': mode}

