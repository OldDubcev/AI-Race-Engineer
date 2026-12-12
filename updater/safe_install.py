"""Standalone code-only installer for *already signed* AI Race Engineer packages.

PROTOTYPE: not wired into the user's Version Manager and does not update manager.py.
Installs into the existing immutable versions/ layout and atomically switches the
active-version.txt pointer only when an explicit version-compatibility allowlist
is provided. Never modifies Data/, profiles, recordings or settings.

The caller MUST close the Version Manager / engineer. We acquire the same
manager.lock used by Version Manager 1.3. Older direct launches that bypass
that lock cannot be detected; do not rely on this as an all-process guard.
"""

import contextlib
import datetime
import hashlib
import json
import os
import pathlib
import tempfile
import zipfile

from .staged_download import (
    MAX_PACKAGE_BYTES, UpdateSecurityError, verify_manifest,
    validate_update_zip,
)
from .private_releases import parse_version


class InstallError(RuntimeError):
    """An install/rollback safety condition blocked the operation."""


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _manifest(folder):
    """Check every byte in a version library entry before relying on it."""
    try:
        m = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
        if set(m) != {'version', 'legacy', 'entry', 'hashes'}:
            raise ValueError('manifest keys')
        if m['legacy'] or m['entry'] != 'race.py':
            raise ValueError('legacy or wrong entry')
        hashes = m['hashes']
        if not isinstance(hashes, dict) or set(hashes) != {
            'version.json', 'race.py', 'storage.py', 'replay.py', 'strategy.py',
            'README.txt', 'QA_REPORT.txt',
        }:
            raise ValueError('file set')
        for name, digest in hashes.items():
            if '/' in name or '\\' in name or pathlib.Path(name).name != name:
                raise ValueError('path')
            if not isinstance(digest, str) or _hash((folder / name).read_bytes()) != digest:
                raise ValueError('hash')
        ver = json.loads((folder / 'version.json').read_text(encoding='utf-8'))
        if ver.get('product') != 'AI Race Engineer' or ver.get('version') != m['version']:
            raise ValueError('version metadata')
        return m, ver
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise InstallError('Повреждены файлы версии или её паспорт') from exc


def _atomic_write(path, data):
    """Atomic pointer/metadata write on the same filesystem."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='wb', dir=path.parent, prefix='.__are_',
                                         suffix='.tmp', delete=False) as f:
            temp = pathlib.Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


@contextlib.contextmanager
def manager_lock(base):
    """Cross-process lock compatible with the Version Manager 1.3 lock file."""
    base.mkdir(parents=True, exist_ok=True)
    with (base / 'manager.lock').open('a+b') as f:
        f.seek(0, os.SEEK_END)
        if f.tell() == 0:
            f.write(b'0')
            f.flush()
        f.seek(0)
        if os.name == 'nt':
            import msvcrt
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise InstallError('Закройте менеджер и гоночный инженер перед обновлением') from exc
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise InstallError('Закройте менеджер и гоночный инженер перед обновлением') from exc
            try:
                yield
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def _active_key(base):
    active = base / 'active-version.txt'
    try:
        key = active.read_text(encoding='utf-8').strip()
    except OSError as exc:
        raise InstallError('Нет основной установленной версии') from exc
    if not key or len(key) != 20 or any(x not in '0123456789abcdef' for x in key):
        raise InstallError('Неверный идентификатор основной версии')
    if not (base / 'versions' / key).is_dir():
        raise InstallError('Основная версия отсутствует в архиве')
    return key


def _new_record(base, old_key, new_key, tag, digest, kind='activate'):
    records = base / 'update-history'
    records.mkdir(parents=True, exist_ok=True)
    import uuid
    name = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ_') + uuid.uuid4().hex + '.json'
    payload = {'kind': kind, 'old_key': old_key, 'new_key': new_key,
               'tag': tag, 'package_sha256': digest, 'time_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    target = records / name
    _atomic_write(target, json.dumps(payload, sort_keys=True, ensure_ascii=False).encode('utf-8'))
    return target


def install_signed_package(package_path, manifest_bytes, trusted_keys, expected_tag,
                           base, compatible_versions=(), *, activate=False,
                           before_activation=None):
    """Verify, register immutable code and optionally activate with explicit compatibility.

    Without an explicit compatible_versions allowlist this is a safe dry-stage,
    not an activated update. Activation will never downgrade the current version.
    A persistent journal entry is created BEFORE switching the active pointer;
    it doubles as the rollback checkpoint even after process interruption.
    """
    base = pathlib.Path(base)
    signed = verify_manifest(manifest_bytes, trusted_keys, expected_tag)
    package_path = pathlib.Path(package_path)
    if package_path.is_symlink() or not package_path.is_file():
        raise InstallError('Файл обновления отсутствует или является ссылкой')
    if package_path.stat().st_size != signed['size'] or package_path.stat().st_size > MAX_PACKAGE_BYTES:
        raise InstallError('Размер пакета не соответствует подписи')
    # Snapshot external package into a private work directory to avoid TOCTOU.
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.are-installer-', dir=base) as td:
        private = pathlib.Path(td) / 'payload.areupdate'
        hasher = hashlib.sha256()
        with package_path.open('rb') as src, private.open('wb') as dst:
            while block := src.read(1024 * 1024):
                hasher.update(block)
                dst.write(block)
        if hasher.hexdigest() != signed['sha256']:
            raise UpdateSecurityError('Контрольная сумма пакета не совпадает с подписью')
        validate_update_zip(private, signed)
        with zipfile.ZipFile(private) as z:
            files = {name: z.read(name) for name in z.namelist()}
        hashes = {name: _hash(data) for name, data in files.items()}
        new_key = _hash(json.dumps(hashes, sort_keys=True).encode('utf-8'))[:20]
        if new_key in ('.', '..'):
            raise InstallError('Некорректный идентификатор версии')
        with manager_lock(base):
            current_key = _active_key(base)
            current_manifest, current_meta = _manifest(base / 'versions' / current_key)
            if current_meta.get('data_schema', 1) != signed['data_schema']:
                raise InstallError('Схема данных несовместима; обновление остановлено')
            if activate:
                if expected_tag not in compatible_versions:
                    raise InstallError('Текущий менеджер не подтвердил совместимость новой версии')
                try:
                    current_version = parse_version('v' + current_meta['version'])
                except ValueError as exc:
                    raise InstallError('Не удалось проверить версию установленного приложения') from exc
                if parse_version(expected_tag) < current_version:
                    raise InstallError('Автоматическое понижение версии запрещено')
            versions = base / 'versions'
            new_folder = versions / new_key
            if new_folder.exists():
                existing, _ = _manifest(new_folder)
                if existing['hashes'] != hashes:
                    raise InstallError('Конфликт идентификаторов пакетов')
            else:
                stage = pathlib.Path(td) / 'version'
                stage.mkdir()
                for name, content in files.items():
                    if name.endswith('.py'):
                        compile(content, name, 'exec')
                    (stage / name).write_bytes(content)
                (stage / 'manifest.json').write_text(
                    json.dumps({'version': expected_tag[1:], 'legacy': False,
                                'entry': 'race.py', 'hashes': hashes}, sort_keys=True),
                    encoding='utf-8')
                _manifest(stage)
                stage.rename(new_folder)
            if activate and new_key != current_key:
                _new_record(base, current_key, new_key, expected_tag, signed['sha256'])
                if before_activation is not None:
                    before_activation()  # Test injection; no production side effects.
                _atomic_write(base / 'active-version.txt', new_key.encode('utf-8'))
            return {'version': expected_tag, 'key': new_key, 'activated': bool(activate),
                    'previous_key': current_key}


def rollback_last_activation(base):
    """Switch only the active-version pointer; do not touch user data or delete code."""
    base = pathlib.Path(base)
    with manager_lock(base):
        current = _active_key(base)
        records = base / 'update-history'
        if not records.is_dir():
            raise InstallError('Нет резервной версии для отката')
        for file in sorted(records.glob('*.json'), reverse=True):
            try:
                record = json.loads(file.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if record.get('kind') != 'activate' or record.get('new_key') != current:
                continue
            old_key = record.get('old_key')
            if not isinstance(old_key, str) or len(old_key) != 20:
                raise InstallError('Повреждён журнал отката')
            _manifest(base / 'versions' / old_key)
            _new_record(base, current, old_key, 'rollback', '', kind='rollback')
            _atomic_write(base / 'active-version.txt', old_key.encode('utf-8'))
            return old_key
        raise InstallError('Нет подходящей точки отката для текущей версии')
