"""Read-only view of the existing profile registry for opt-in ARE 0.9 preview.

IMPORTANT: never instantiate ProfileStore or import storage in this module:
their constructors create user folders and may migrate registry tables.
All SQLite connections here use mode=ro and are deterministically closed.
Legacy records are deliberately not exposed by the offline preview.
"""
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
import sqlite3
import uuid


class OfflineRegistryError(RuntimeError):
    pass


def _valid_profile_id(value):
    try:
        if not isinstance(value, str) or str(uuid.UUID(value)) != value:
            raise ValueError("invalid UUID")
    except (ValueError, TypeError, AttributeError) as exc:
        raise OfflineRegistryError("Некорректный ID профиля") from exc
    return value


class OfflineProfileRegistry090:
    def __init__(self, data_root):
        root = Path(data_root).expanduser().absolute()
        if not root.is_dir() or root.is_symlink():
            raise OfflineRegistryError("Укажите существующий безопасный каталог Data")
        path = root / "registry.sqlite"
        if path.is_symlink() or not path.is_file():
            raise OfflineRegistryError("Реестр профилей не найден")
        self.data_root = root
        self.db_path = path
        with self._connect() as db:
            if db.execute("PRAGMA user_version").fetchone()[0] != 1:
                raise OfflineRegistryError("Неподдерживаемая версия реестра")
            tables = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"profiles", "sessions", "preferences"} <= tables:
                raise OfflineRegistryError("Реестр профилей неполный")

    def _connect(self):
        # SQLite mode=ro will not create or migrate a registry.
        # Caller must use contextlib.closing() on this connection.
        return closing(sqlite3.connect(
            self.db_path.resolve(strict=True).as_uri() + "?mode=ro",
            uri=True, timeout=1))

    def get(self, profile_id):
        _valid_profile_id(profile_id)
        with self._connect() as db:
            row = db.execute(
                "SELECT profile_id, pilot_name FROM profiles WHERE profile_id=?",
                (profile_id,)).fetchone()
        return SimpleNamespace(profile_id=row[0], pilot_name=row[1]) if row else None

    def active(self):
        with self._connect() as db:
            row = db.execute(
                "SELECT value FROM preferences WHERE key='active_profile'"
            ).fetchone()
        if not row:
            return None
        return self.get(row[0])

    def sessions(self, profile_id):
        _valid_profile_id(profile_id)
        with self._connect() as db:
            return db.execute(
                "SELECT recording_path FROM sessions WHERE profile_id=? "
                "ORDER BY started_at", (profile_id,)).fetchall()

    def recording_dir(self, profile_id, create=False):
        if create:
            raise OfflineRegistryError("Офлайн-просмотр не создаёт папки")
        _valid_profile_id(profile_id)
        base = self.data_root / "profiles"
        directory = base / profile_id / "recordings"
        if any(path.is_symlink() for path in (base, base / profile_id, directory)):
            raise OfflineRegistryError("Каталог профиля содержит ссылку")
        return directory

    def owned_legacy(self, profile_id):
        # This phase intentionally does not handle historic Legacy assignments.
        _valid_profile_id(profile_id)
        return ()
