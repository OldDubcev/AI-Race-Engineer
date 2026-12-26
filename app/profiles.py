"""Profile Identity foundation — local, offline, independently owned sessions.

A profile identifies the human driving, NOT the F1 driver's name/team.
No legacy race is ever automatically imported or assigned.
Database schema 1 is new and separate from the existing recordings schema.
"""
import contextlib
import dataclasses
import datetime
import json
import hashlib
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
# Informational previews only: persona-specific dialogue generation is not implemented yet.
PERSONA_DESCRIPTIONS = {
    'спокойный': (
        'Сдержанный и точный. Кратко объясняет ситуацию, сохраняет '
        'спокойствие при ошибках и критических событиях.'),
    'живой': (
        'Баланс аналитики и настоящего командного радио. '
        'Поддерживает пилота и эмоционально реагирует на борьбу, оставаясь профессиональным.'),
    'эмоциональный': (
        'Энергичный инженер: ярче радуется обгонам и переживает за результат. '
        'Важные технические команды остаются короткими и понятными.'),
}
PERSONA_EXAMPLES = {
    'спокойный': 'Темп стабилен. Продолжай работать с шинами, сейчас рисковать не требуется.',
    'живой': 'Хороший круг! Мы отыгрываем время в третьем секторе.',
    'эмоциональный': 'Вот это обгон! Отличная работа! Теперь сосредоточься на следующем повороте!',
}

@dataclasses.dataclass(frozen=True)
class DeletedIdentity:
    profile_id: str
    pilot_name: str
    engineer_name: str
    deleted_at: str
    sessions_count: int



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
                # Additive table in registry schema 1. Older v0.6.0 ignores it.
                db.execute('CREATE TABLE IF NOT EXISTS deleted_profiles ('
                           'profile_id TEXT PRIMARY KEY, snapshot TEXT NOT NULL, '
                           'deleted_at TEXT NOT NULL)')
                db.execute('CREATE TABLE IF NOT EXISTS legacy_assignments ('
                           'recording_name TEXT PRIMARY KEY, '
                           'profile_id TEXT NOT NULL REFERENCES profiles(profile_id), '
                           'sha256 TEXT NOT NULL, assigned_at TEXT NOT NULL)')
                db.execute('CREATE TABLE IF NOT EXISTS legacy_reserved ('
                           'recording_name TEXT PRIMARY KEY, '
                           'deleted_profile_id TEXT NOT NULL, sha256 TEXT NOT NULL)')
                # Backward-compatible optional UI metadata; existing identities stay intact.
                db.execute('CREATE TABLE IF NOT EXISTS profile_metadata ('
                           'profile_id TEXT PRIMARY KEY REFERENCES profiles(profile_id) ON DELETE CASCADE, '
                           'imported_at TEXT, updated_at TEXT, source_created_at TEXT)')
                # Independent display title: not the driver's name or immutable UUID.
                db.execute('CREATE TABLE IF NOT EXISTS profile_titles ('
                           'profile_id TEXT PRIMARY KEY REFERENCES profiles(profile_id) '
                           'ON DELETE CASCADE, title TEXT NOT NULL)')
                db.execute('CREATE TABLE IF NOT EXISTS setup_experiments ('
                           'profile_id TEXT NOT NULL REFERENCES profiles(profile_id) ON DELETE CASCADE, '
                           'recipe_id TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL, '
                           'PRIMARY KEY(profile_id,recipe_id))')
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

    def profile_title(self, profile_id):
        """Legacy profiles default to pilot name until explicitly titled."""
        _uuid(profile_id)
        who = self.get(profile_id)
        if who is None:
            raise ProfileError('Профиль не найден')
        with self._db() as db:
            row = db.execute('SELECT title FROM profile_titles WHERE profile_id=?',
                             (profile_id,)).fetchone()
        return row[0] if row else who.pilot_name

    def set_profile_title(self, profile_id, title):
        _uuid(profile_id)
        title = _label(title, 'Название профиля')
        with self._db() as db, db:
            if not db.execute('SELECT 1 FROM profiles WHERE profile_id=?',
                              (profile_id,)).fetchone():
                raise ProfileError('Профиль не найден')
            db.execute('INSERT INTO profile_titles(profile_id,title) VALUES (?,?) '
                       'ON CONFLICT(profile_id) DO UPDATE SET title=excluded.title',
                       (profile_id, title))
            db.execute('INSERT INTO profile_metadata(profile_id,updated_at) VALUES (?,?) '
                       'ON CONFLICT(profile_id) DO UPDATE SET updated_at=excluded.updated_at',
                       (profile_id, _utc()))
        return title

    def profile_dates(self, profile_id):
        """Read display-only timestamps without changing profile identity."""
        _uuid(profile_id)
        who = self.get(profile_id)
        if who is None:
            raise ProfileError('Профиль не найден')
        with self._db() as db:
            meta = db.execute(
                'SELECT imported_at,updated_at,source_created_at '
                'FROM profile_metadata WHERE profile_id=?', (profile_id,)
            ).fetchone()
        return {
            'created_at': who.created_at,
            'imported_at': meta[0] if meta else None,
            'updated_at': (meta[1] if meta and meta[1] else who.created_at),
            'source_created_at': meta[2] if meta else None,
        }

    def choose(self, profile_id):
        if self.get(profile_id) is None:
            raise ProfileError('Профиль не найден')
        with self._db() as db, db:
            db.execute("INSERT INTO preferences(key,value) VALUES('active_profile',?) "
                       "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       (profile_id,))
        return self.get(profile_id)

    def create(self, pilot_name, engineer_name, persona='живой', profile_title=None):
        pilot_name = _label(pilot_name, 'Имя пилота')
        profile_title = _label(profile_title or pilot_name, 'Название профиля')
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
            db.execute('INSERT INTO profile_metadata VALUES (?,?,?,?)',
                       (profile_id, None, created_at, None))
            db.execute('INSERT INTO profile_titles VALUES (?,?)',
                       (profile_id, profile_title))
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
            db.execute('INSERT INTO profile_metadata(profile_id,updated_at) VALUES (?,?) '
                       'ON CONFLICT(profile_id) DO UPDATE SET updated_at=excluded.updated_at',
                       (profile_id, _utc()))
        return self.get(profile_id)

    def update_profile_details(self, profile_id, pilot_name, engineer_name, persona, profile_title=None):
        """Update pilot label and engineer atomically, retaining both UUIDs."""
        _uuid(profile_id)
        pilot_name = _label(pilot_name, 'Имя пилота')
        engineer_name = _label(engineer_name, 'Имя инженера')
        if profile_title is not None:
            profile_title = _label(profile_title, 'Название профиля')
        if persona not in PERSONAS:
            raise ProfileError('Неизвестный стиль инженера')
        with self._db() as db, db:
            changed = db.execute('UPDATE profiles SET pilot_name=? WHERE profile_id=?',
                                 (pilot_name, profile_id))
            if changed.rowcount != 1:
                raise ProfileError('Профиль не найден')
            changed = db.execute(
                'UPDATE engineers SET engineer_name=?,persona=? WHERE profile_id=?',
                (engineer_name, persona, profile_id))
            if changed.rowcount != 1:
                raise ProfileError('Инженер не найден')
            if profile_title is not None:
                db.execute('INSERT INTO profile_titles(profile_id,title) VALUES (?,?) '
                           'ON CONFLICT(profile_id) DO UPDATE SET title=excluded.title',
                           (profile_id, profile_title))
            db.execute('INSERT INTO profile_metadata(profile_id,updated_at) VALUES (?,?) '
                       'ON CONFLICT(profile_id) DO UPDATE SET updated_at=excluded.updated_at',
                       (profile_id, _utc()))
        return self.get(profile_id)

    def rename_pilot(self, profile_id, pilot_name):
        """Rename only the visible label; immutable UUID and owned files remain unchanged."""
        _uuid(profile_id)
        pilot_name = _label(pilot_name, 'Имя пилота')
        with self._db() as db, db:
            updated = db.execute('UPDATE profiles SET pilot_name=? WHERE profile_id=?',
                                 (pilot_name, profile_id))
            if updated.rowcount != 1:
                raise ProfileError('Профиль не найден')
            db.execute('INSERT INTO profile_metadata(profile_id,updated_at) VALUES (?,?) '
                       'ON CONFLICT(profile_id) DO UPDATE SET updated_at=excluded.updated_at',
                       (profile_id, _utc()))
        return self.get(profile_id)


    _SESSION_COLUMNS = ('session_id,profile_id,recording_path,game_session_uid,'
                        'packet_format,player_car_index,game_context_id,'
                        'career_save_id,car_spec_id,started_at')

    def delete_profile(self, profile_id, confirmed_name):
        """Reversibly remove a profile. No race files are deleted."""
        _uuid(profile_id)
        if not isinstance(confirmed_name, str):
            raise ProfileError('Для удаления требуется ввести имя пилота')
        with self._db() as db, db:
            row = db.execute(self._SELECT + ' WHERE p.profile_id=?', (profile_id,)).fetchone()
            if row is None:
                raise ProfileError('Профиль не найден или уже удалён')
            identity = self._identity(row)
            if confirmed_name != identity.pilot_name:
                raise ProfileError('Имя не совпадает. Введите имя пилота точно как в профиле.')
            if db.execute('SELECT 1 FROM deleted_profiles WHERE profile_id=?',
                          (profile_id,)).fetchone():
                raise ProfileError('Уже существует архив удалённого профиля')
            sessions = db.execute('SELECT ' + self._SESSION_COLUMNS +
                                  ' FROM sessions WHERE profile_id=? ORDER BY rowid',
                                  (profile_id,)).fetchall()
            snapshot = {
                'identity': dataclasses.asdict(identity),
                'sessions': [list(row) for row in sessions],
                'snapshot_format': 2,
                'profile_title': db.execute(
                    'SELECT title FROM profile_titles WHERE profile_id=?',
                    (profile_id,)).fetchone(),
                'profile_metadata': db.execute(
                    'SELECT imported_at,updated_at,source_created_at '
                    'FROM profile_metadata WHERE profile_id=?', (profile_id,)
                ).fetchone(),
                'setup_experiments': [list(row) for row in db.execute(
                    'SELECT payload,created_at FROM setup_experiments WHERE profile_id=?',
                    (profile_id,))],
                'legacy_assignments': [list(row) for row in db.execute(
                    'SELECT recording_name,profile_id,sha256,assigned_at '
                    'FROM legacy_assignments WHERE profile_id=?', (profile_id,))],
            }
            if snapshot['setup_experiments']:
                snapshot['snapshot_format']=3
            deleted_at = _utc()
            db.execute('INSERT INTO deleted_profiles VALUES(?,?,?)',
                       (profile_id, json.dumps(snapshot, ensure_ascii=False), deleted_at))
            db.execute('DELETE FROM sessions WHERE profile_id=?', (profile_id,))
            db.execute('INSERT INTO legacy_reserved '
                       '(recording_name,deleted_profile_id,sha256) '
                       'SELECT recording_name,profile_id,sha256 FROM legacy_assignments '
                       'WHERE profile_id=?', (profile_id,))
            db.execute('DELETE FROM legacy_assignments WHERE profile_id=?', (profile_id,))
            db.execute('DELETE FROM engineers WHERE profile_id=?', (profile_id,))
            db.execute('DELETE FROM profile_metadata WHERE profile_id=?', (profile_id,))
            db.execute('DELETE FROM profiles WHERE profile_id=?', (profile_id,))
            current = db.execute(
                "SELECT value FROM preferences WHERE key='active_profile'").fetchone()
            if current and current[0] == profile_id:
                replacement = db.execute(
                    'SELECT profile_id FROM profiles ORDER BY created_at,rowid LIMIT 1'
                ).fetchone()
                if replacement:
                    db.execute("UPDATE preferences SET value=? WHERE key='active_profile'",
                               (replacement[0],))
                else:
                    db.execute("DELETE FROM preferences WHERE key='active_profile'")
        return DeletedIdentity(profile_id, identity.pilot_name, identity.engineer_name,
                               deleted_at, len(sessions))

    def list_deleted(self):
        with self._db() as db:
            rows = db.execute('SELECT profile_id,snapshot,deleted_at '
                              'FROM deleted_profiles ORDER BY deleted_at DESC,rowid DESC'
                              ).fetchall()
        found = []
        for profile_id, raw, deleted_at in rows:
            try:
                payload = json.loads(raw)
                who = payload['identity']
                found.append(DeletedIdentity(
                    profile_id, who['pilot_name'], who['engineer_name'],
                    deleted_at, len(payload['sessions'])))
            except (TypeError, ValueError, KeyError) as exc:
                raise ProfileError('Нарушена целостность архива удалённых профилей') from exc
        return found

    def restore_profile(self, profile_id):
        """Restore original UUID and session ownership; never touch race bytes."""
        _uuid(profile_id)
        try:
            with self._db() as db, db:
                row = db.execute('SELECT snapshot FROM deleted_profiles '
                                 'WHERE profile_id=?', (profile_id,)).fetchone()
                if row is None:
                    raise ProfileError('Удалённый профиль не найден')
                payload = json.loads(row[0])
                if payload['snapshot_format'] not in (1, 2, 3):
                    raise ProfileError('Формат архивного профиля не поддерживается')
                if payload['snapshot_format'] == 1 and payload.get('legacy_assignments'):
                    raise ProfileError('Несовместимый снимок Legacy-записей')
                identity = Identity(**payload['identity'])
                if identity.profile_id != profile_id:
                    raise ProfileError('Идентификаторы профиля в архиве не совпадают')
                if db.execute('SELECT 1 FROM profiles WHERE profile_id=?',
                              (profile_id,)).fetchone():
                    raise ProfileError('Профиль с таким идентификатором уже существует')
                sessions = payload['sessions']
                if not isinstance(sessions, list):
                    raise ProfileError('Некорректная история сессий в архиве')
                db.execute('INSERT INTO profiles VALUES (?,?,?)',
                           (identity.profile_id, identity.pilot_name, identity.created_at))
                db.execute('INSERT INTO engineers VALUES (?,?,?,?,?)',
                           (identity.engineer_id, profile_id, identity.engineer_name,
                            identity.persona, identity.language))
                title = payload.get('profile_title')
                if title is not None:
                    if not isinstance(title, (tuple, list)) or len(title) != 1:
                        raise ProfileError('Некорректное название архивного профиля')
                    db.execute('INSERT INTO profile_titles VALUES (?,?)',
                               (profile_id, _label(title[0], 'Название профиля')))
                dates = payload.get('profile_metadata')
                if dates is not None:
                    if not isinstance(dates, (list, tuple)) or len(dates) != 3:
                        raise ProfileError('Некорректные даты архивного профиля')
                    db.execute('INSERT INTO profile_metadata VALUES (?,?,?,?)',
                               (profile_id, dates[0], dates[1], dates[2]))
                for session in sessions:
                    if not isinstance(session, list) or len(session) != 10 or session[1] != profile_id:
                        raise ProfileError('В архиве обнаружена чужая сессия')
                    relative = session[2]
                    prefix = f'profiles/{profile_id}/recordings/'
                    if (not isinstance(relative, str) or not relative.startswith(prefix) or
                        '/' in relative[len(prefix):] or '\\' in relative or
                        '..' in relative or not relative.endswith('.sqlite')):
                        raise ProfileError('Небезопасный путь записи в архиве')
                    full_path = self.data_root / relative
                    if full_path.parent.resolve() != self.recording_dir(profile_id).resolve():
                        raise ProfileError('Запись находится за пределами каталога профиля')
                    if not full_path.is_file() or full_path.is_symlink():
                        raise ProfileError('Не найдена исходная запись: '+relative)
                    db.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?,?)', session)
                from setup_experiment_store import decode, insert, MAX_EXPERIMENTS
                experiments=payload.get('setup_experiments', [])
                if not isinstance(experiments,list) or len(experiments)>MAX_EXPERIMENTS:
                    raise ProfileError('Некорректный архив экспериментов')
                for entry in experiments:
                    if not isinstance(entry,list) or len(entry)!=2 or not isinstance(entry[1],str):
                        raise ProfileError('Некорректный архив экспериментов')
                    insert(db,profile_id,decode(entry[0],profile_id),entry[1])
                for assignment in payload.get('legacy_assignments', []):
                    if (not isinstance(assignment, list) or len(assignment) != 4 or
                        assignment[1] != profile_id):
                        raise ProfileError('В архиве обнаружена чужая Legacy-запись')
                    name, _, expected, assigned_at = assignment
                    path = self._legacy_path(name)
                    if not path.is_file() or self._hash(path) != expected:
                        raise ProfileError('Исходная Legacy-запись отсутствует или изменена')
                    db.execute('INSERT INTO legacy_assignments VALUES (?,?,?,?)',
                               (name, profile_id, expected, assigned_at))
                    deleted = db.execute(
                        'DELETE FROM legacy_reserved WHERE recording_name=? '
                        'AND deleted_profile_id=? AND sha256=?',
                        (name, profile_id, expected))
                    if deleted.rowcount != 1:
                        raise ProfileError('Legacy-запись больше не зарезервирована')
                db.execute('DELETE FROM deleted_profiles WHERE profile_id=?', (profile_id,))
                current = db.execute(
                    "SELECT value FROM preferences WHERE key='active_profile'").fetchone()
                if not current:
                    db.execute("INSERT INTO preferences(key,value) VALUES('active_profile',?)",
                               (profile_id,))
            return self.get(profile_id)
        except (sqlite3.Error, ValueError, TypeError, KeyError) as exc:
            raise ProfileError('Не удалось восстановить профиль без потери данных') from exc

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


    @staticmethod
    def _hash(path):
        result = hashlib.sha256()
        with pathlib.Path(path).open('rb') as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b''):
                result.update(chunk)
        return result.hexdigest()

    def _legacy_path(self, name):
        if (not isinstance(name, str) or not name.endswith('.sqlite') or
            name in ('.sqlite', '..sqlite') or '/' in name or '\\' in name or
            '..' in name or '\x00' in name or len(name) > 200):
            raise ProfileError('Недопустимое имя Legacy-записи')
        base = self.data_root / 'recordings'
        path = base / name
        if base.is_symlink() or path.is_symlink() or path.parent.resolve() != base.resolve():
            raise ProfileError('Небезопасный путь Legacy-записи')
        return path

    @staticmethod
    def _check_recording(path):
        """Read-only integrity check; do not modify any existing SQLite file."""
        if not path.is_file() or path.is_symlink():
            raise ProfileError('Файл записи не найден')
        try:
            uri = path.resolve().as_uri() + '?mode=ro'
            with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=5)) as db:
                if db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                    raise ProfileError('Нарушена целостность SQLite')
                names = {r[0] for r in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
                if not {'packets', 'snapshots'} <= names:
                    raise ProfileError('Это не запись AI Race Engineer')
        except sqlite3.Error as exc:
            raise ProfileError('Не удалось проверить SQLite') from exc

    def unassigned_legacy(self):
        base = self.data_root / 'recordings'
        if base.is_symlink():
            raise ProfileError('Небезопасный каталог Legacy')
        with self._db() as db:
            assigned = {r[0] for r in db.execute(
                'SELECT recording_name FROM legacy_assignments UNION '
                'SELECT recording_name FROM legacy_reserved')}
        return sorted(
            (p for p in base.glob('*.sqlite') if p.name not in assigned and
             not p.is_symlink() and p.is_file()),
            key=lambda p: p.stat().st_mtime, reverse=True)

    def owned_legacy(self, profile_id):
        if self.get(profile_id) is None:
            raise ProfileError('Профиль не найден')
        with self._db() as db:
            rows = db.execute(
                'SELECT recording_name,sha256 FROM legacy_assignments '
                'WHERE profile_id=? ORDER BY assigned_at', (profile_id,)).fetchall()
        paths = []
        for name, expected in rows:
            path = self._legacy_path(name)
            if path.is_file() and self._hash(path) == expected:
                paths.append(path)
            # If missing/changed, do not claim a working recording.
        return paths

    def assign_legacy(self, profile_id, name):
        """Atomically attach a VALID existing recording without copying/moving it."""
        if self.get(profile_id) is None:
            raise ProfileError('Неизвестный владелец Legacy-записи')
        path = self._legacy_path(name)
        self._check_recording(path)
        before = self._hash(path)
        with self._db() as db, db:
            reservation = db.execute(
                'SELECT deleted_profile_id FROM legacy_reserved WHERE recording_name=?',
                (name,)).fetchone()
            if reservation:
                raise ProfileError('Legacy-запись зарезервирована за удалённым профилем')
            existing = db.execute(
                'SELECT profile_id,sha256 FROM legacy_assignments '
                'WHERE recording_name=?', (name,)).fetchone()
            if existing is not None:
                if existing == (profile_id, before):
                    return False
                raise ProfileError('Legacy-запись уже закреплена за другим профилем '
                                   'или её содержимое изменилось')
            if before != self._hash(path):
                raise ProfileError('Запись изменилась во время привязки')
            db.execute('INSERT INTO legacy_assignments VALUES (?,?,?,?)',
                       (name, profile_id, before, _utc()))
        return True

    def unassign_legacy(self, profile_id, name):
        """Revoke one assignment without changing the existing recording file."""
        if self.get(profile_id) is None:
            raise ProfileError('Неизвестный владелец Legacy-записи')
        path = self._legacy_path(name)
        with self._db() as db, db:
            owner = db.execute(
                'SELECT profile_id FROM legacy_assignments WHERE recording_name=?',
                (name,)).fetchone()
            if owner is None or owner[0] != profile_id:
                raise ProfileError('Эта запись не закреплена за выбранным пилотом')
            db.execute('DELETE FROM legacy_assignments '
                       'WHERE recording_name=? AND profile_id=?',
                       (name, profile_id))
        return path

    def legacy_assignments(self, profile_id):
        if self.get(profile_id) is None:
            raise ProfileError('Профиль не найден')
        with self._db() as db:
            return db.execute(
                'SELECT recording_name,sha256 FROM legacy_assignments '
                'WHERE profile_id=? ORDER BY assigned_at', (profile_id,)
            ).fetchall()

    def session_rows(self, profile_id):
        if self.get(profile_id) is None:
            raise ProfileError('Профиль не найден')
        with self._db() as db:
            return db.execute(
                'SELECT ' + self._SESSION_COLUMNS + ' FROM sessions '
                'WHERE profile_id=? ORDER BY started_at,rowid', (profile_id,)
            ).fetchall()

    def save_setup_experiment(self, profile_id, recipe):
        """Deduplicated recipe, not a cached result. Active profile only."""
        from setup_experiment_store import insert
        _uuid(profile_id)
        try:
            with self._db() as db, db:
                db.execute("BEGIN IMMEDIATE")
                active=db.execute("SELECT value FROM preferences WHERE key='active_profile'").fetchone()
                if active!=(profile_id,):
                    raise ProfileError('Профиль эксперимента не активен')
                return insert(db,profile_id,recipe,_utc())
        except (ValueError,TypeError) as exc:
            raise ProfileError('Эксперимент не сохранён: проверьте условия и записи') from exc

    def setup_experiments(self, profile_id):
        from setup_experiment_store import read
        _uuid(profile_id)
        try:
            with self._db() as db:
                if db.execute("SELECT 1 FROM profiles WHERE profile_id=?",(profile_id,)).fetchone() is None:
                    raise ProfileError('Профиль не найден')
                return read(db,profile_id)
        except (ValueError,TypeError) as exc:
            raise ProfileError('Сохранённые эксперименты не подтверждены') from exc

    def delete_setup_experiment(self, profile_id, recipe_id):
        _uuid(profile_id)
        if not isinstance(recipe_id,str) or not re.fullmatch('[0-9a-f]{64}',recipe_id):
            raise ProfileError('Некорректный идентификатор эксперимента')
        with self._db() as db, db:
            db.execute("BEGIN IMMEDIATE")
            active=db.execute("SELECT value FROM preferences WHERE key='active_profile'").fetchone()
            if active!=(profile_id,):
                raise ProfileError('Профиль эксперимента не активен')
            return bool(db.execute("DELETE FROM setup_experiments WHERE profile_id=? AND recipe_id=?",
                                   (profile_id,recipe_id)).rowcount)

    def legacy_count(self):
        """The old common archive is deliberately UNASSIGNED in v0.6.0."""
        return len(list((self.data_root / 'recordings').glob('*.sqlite')))

