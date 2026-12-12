"""Profile Identity foundation — local, offline, independently owned sessions.

A profile identifies the human driving, NOT the F1 driver's name/team.
No legacy race is ever automatically imported or assigned.
Database schema 1 is new and separate from the existing recordings schema.
"""
import contextlib
import dataclasses
import datetime
import pathlib
import re
import sqlite3
import uuid

from storage import ROOT as DEFAULT_DATA


class ProfileError(RuntimeError):
    pass


def _utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _uuid(value):
    try:
        if not isinstance(value, str) or str(uuid.UUID(value)) != value:
            raise ValueError('invalid')
        return value
    except (ValueError, AttributeError) as exc:
        raise ProfileError('Недопустимый идентификатор профиля') from exc


def _label(text, label, maximum=48):
    if not isinstance(text, str):
        raise ProfileError(label + ': требуется текст')
    text = ' '.join(text.split())
    if not 2 <= len(text) <= maximum or any(ord(ch) < 32 for ch in text):
        raise ProfileError(label + ': введите от 2 до ' + str(maximum) + ' символов')
    return text


@dataclasses.dataclass(frozen=True)
class Identity:
    profile_id: str
    pilot_name: str
    engineer_id: str
    engineer_name: str
    persona: str
    language: str
    created_at: str


PERSONAS = ('спокойный', 'живой', 'эмоциональный')


class ProfileStore:
    """Atomic identity registry. No external accounts, passwords or telemetry writes."""

    def __init__(self, data_root=None):
        self.data_root = pathlib.Path(data_root or DEFAULT_DATA)
        self.data_root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_root / 'registry.sqlite'
        if self.db_path.is_symlink():
            raise ProfileError('Небезопасный путь к реестру профилей')
        self._create_tables()

    @contextlib.contextmanager
    def _db(self):
        with contextlib.closing(sqlite3.connect(self.db_path, timeout=5)) as db:
            db.execute('PRAGMA foreign_keys = ON')
            db.execute('PRAGMA busy_timeout = 5000')
            yield db

    def _create_tables(self):
        with self._db() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0, 1):
                raise ProfileError('Неизвестный формат реестра профилей. Требуется совместимая версия.')
            with db:
                db.execute('CREATE TABLE IF NOT EXISTS profiles ('
                           'profile_id TEXT PRIMARY KEY, pilot_name TEXT NOT NULL, '
                           'created_at TEXT NOT NULL)')
                db.execute('CREATE TABLE IF NOT EXISTS engineers ('
                           'engineer_id TEXT PRIMARY KEY, profile_id TEXT NOT NULL UNIQUE '
                           'REFERENCES profiles(profile_id), engineer_name TEXT NOT NULL, '
                           'persona TEXT NOT NULL, language TEXT NOT NULL)')
                db.execute('CREATE TABLE IF NOT EXISTS preferences ('
                           'key TEXT PRIMARY KEY, value TEXT NOT NULL)')
                db.execute('CREATE TABLE IF NOT EXISTS sessions ('
                           'session_id TEXT PRIMARY KEY, profile_id TEXT NOT NULL '
                           'REFERENCES profiles(profile_id), recording_path TEXT NOT NULL UNIQUE, '
                           'game_session_uid TEXT, packet_format INTEGER, '
                           'player_car_index INTEGER, game_context_id TEXT, '
                           'career_save_id TEXT, car_spec_id TEXT, '
                           'started_at TEXT NOT NULL)')
                if version == 0:
                    db.execute('PRAGMA user_version=1')

    @staticmethod
    def _identity(row):
        return Identity(*row) if row else None

    _SELECT = ('SELECT p.profile_id, p.pilot_name, e.engineer_id, '
               'e.engineer_name, e.persona, e.language, p.created_at '
               'FROM profiles p JOIN engineers e ON e.profile_id=p.profile_id')

    def list_profiles(self):
        with self._db() as db:
            rows = db.execute(self._SELECT + ' ORDER BY p.created_at, p.rowid').fetchall()
        return [self._identity(row) for row in rows]

    def get(self, profile_id):
        _uuid(profile_id)
        with self._db() as db:
            row = db.execute(self._SELECT + ' WHERE p.profile_id=?', (profile_id,)).fetchone()
        return self._identity(row)

    def active(self):
        with self._db() as db:
            row = db.execute("SELECT value FROM preferences WHERE key='active_profile'").fetchone()
        return self.get(row[0]) if row else None

    def choose(self, profile_id):
        if self.get(profile_id) is None:
            raise ProfileError('Профиль не найден')
        with self._db() as db, db:
            db.execute("INSERT INTO preferences(key,value) VALUES('active_profile',?) "
                       "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       (profile_id,))
        return self.get(profile_id)

    def create(self, pilot_name, engineer_name, persona='живой'):
        pilot_name = _label(pilot_name, 'Имя пилота')
        engineer_name = _label(engineer_name, 'Имя инженера')
        if persona not in PERSONAS:
            raise ProfileError('Неизвестный стиль инженера')
        profile_id = str(uuid.uuid4())
        engineer_id = str(uuid.uuid4())
        created_at = _utc()
        # Directory is profile-owned and is independent of the installed app version.
        self.recording_dir(profile_id, create=True)
        with self._db() as db, db:
            db.execute('INSERT INTO profiles VALUES (?,?,?)',
                       (profile_id, pilot_name, created_at))
            db.execute('INSERT INTO engineers VALUES (?,?,?,?,?)',
                       (engineer_id, profile_id, engineer_name, persona, 'ru'))
            count = db.execute('SELECT count(*) FROM profiles').fetchone()[0]
            if count == 1:
                db.execute("INSERT OR REPLACE INTO preferences VALUES('active_profile',?)",
                           (profile_id,))
        return self.get(profile_id)

    def update_engineer(self, profile_id, engineer_name, persona):
        if self.get(profile_id) is None:
            raise ProfileError('Профиль не найден')
        engineer_name = _label(engineer_name, 'Имя инженера')
        if persona not in PERSONAS:
            raise ProfileError('Неизвестный стиль инженера')
        with self._db() as db, db:
            db.execute('UPDATE engineers SET engineer_name=?,persona=? WHERE profile_id=?',
                       (engineer_name, persona, profile_id))
        return self.get(profile_id)

    def recording_dir(self, profile_id, create=False):
        _uuid(profile_id)
        base = self.data_root / 'profiles'
        target = base / profile_id / 'recordings'
        if base.is_symlink() or (base / profile_id).is_symlink() or target.is_symlink():
            raise ProfileError('Небезопасный каталог профиля')
        if create:
            target.mkdir(parents=True, exist_ok=True)
        return target

    def register_recording(self, profile_id, path, session_uid, packet_format, player_car_index):
        """One new recording is bound to the human profile selected at start."""
        if self.get(profile_id) is None:
            raise ProfileError('Неизвестный владелец записи')
        _uuid(profile_id)
        path = pathlib.Path(path)
        root = self.recording_dir(profile_id)
        if path.is_symlink() or path.parent.resolve() != root.resolve() or path.suffix != '.sqlite':
            raise ProfileError('Запись должна находиться в каталоге выбранного профиля')
        if not isinstance(session_uid, str) or not re.fullmatch('[0-9a-f]{16}', session_uid):
            raise ProfileError('Некорректный ID игровой сессии')
        if not isinstance(packet_format, int) or not isinstance(player_car_index, int):
            raise ProfileError('Неизвестный формат заголовка игры')
        relative = path.relative_to(self.data_root).as_posix()
        with self._db() as db, db:
            owner = db.execute('SELECT profile_id FROM sessions WHERE recording_path=?', (relative,)).fetchone()
            if owner:
                if owner[0] != profile_id:
                    raise ProfileError('Запись уже принадлежит другому профилю')
                return
            db.execute('INSERT INTO sessions(session_id,profile_id,recording_path,'
                       'game_session_uid,packet_format,player_car_index,started_at) '
                       'VALUES(?,?,?,?,?,?,?)',
                       (str(uuid.uuid4()), profile_id, relative, session_uid,
                        packet_format, player_car_index, _utc()))

    def sessions(self, profile_id):
        _uuid(profile_id)
        with self._db() as db:
            return db.execute('SELECT recording_path FROM sessions '
                              'WHERE profile_id=? ORDER BY started_at', (profile_id,)).fetchall()

    def legacy_count(self):
        """The old common archive is deliberately UNASSIGNED in v0.6.0."""
        return len(list((self.data_root / 'recordings').glob('*.sqlite')))
