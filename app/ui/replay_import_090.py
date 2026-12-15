"""G3 owner-approved registration for a copied, inactive QA Replay SQLite.

Never copy, rewrite or claim a recording by directory listing alone.
All SQLite integrity/packet reads run in a worker (not Tk). Only the
authoritative ProfileStore registry is modified after independent checks.
"""
from pathlib import Path
import contextlib
import sqlite3

from replay_stream_090 import _verified_packet


class ReplayImportError090(RuntimeError):
    pass


def register_existing_qa_recording_090(store, profile_id, path, *, is_recording_active):
    if not callable(is_recording_active):
        raise ReplayImportError090("Нет проверки активной записи")
    try:
        if not isinstance(profile_id, str) or not profile_id:
            raise ReplayImportError090("Профиль не выбран")
        person = store.active()
        if person is None or person.profile_id != profile_id:
            raise ReplayImportError090("Профиль изменился")
        candidate = Path(path)
        root = Path(store.data_root)
        home = Path(store.recording_dir(profile_id, create=False))
        if (candidate.suffix.lower() != ".sqlite"
                or candidate.is_symlink() or root.is_symlink()
                or home.is_symlink() or not candidate.is_file()
                or any(parent.is_symlink() for parent in candidate.parents)):
            raise ReplayImportError090("Небезопасный путь к SQLite")
        resolved = candidate.resolve(strict=True)
        if resolved.parent != home.resolve(strict=True):
            raise ReplayImportError090(
                "Выберите SQLite из recordings текущего QA-профиля")
        if is_recording_active(resolved) is not False:
            raise ReplayImportError090("Запись ещё активна либо статус неизвестен")
        if (resolved.parent / ".pending" / resolved.name).exists():
            raise ReplayImportError090("Запись находится в процессе сохранения")
        before = resolved.stat()
        fingerprint = (before.st_dev, before.st_ino, before.st_size,
                       before.st_mtime_ns, before.st_ctime_ns)
        # Read-only SQLite, no journals created. Bounded header extraction,
        # while integrity_check does the full scan for large race archives.
        with contextlib.closing(sqlite3.connect(
                resolved.as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
            db.execute("PRAGMA query_only=ON")
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ReplayImportError090("Нарушена целостность SQLite")
            tables = {r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"packets", "snapshots"} <= tables:
                raise ReplayImportError090("Это не запись AI Race Engineer")
            row = db.execute(
                "SELECT b FROM packets ORDER BY rowid LIMIT 1").fetchone()
            if row is None:
                raise ReplayImportError090("В SQLite нет RAW-телеметрии")
            packet = _verified_packet(row[0])
            session_uid = packet[7:15].hex()
            player_index = int(packet[27])
            # Validate tail too, to catch incomplete/truncated archives.
            last = db.execute(
                "SELECT b FROM packets ORDER BY rowid DESC LIMIT 1").fetchone()
            if last is None:
                raise ReplayImportError090("Нет последнего пакета")
            tail = _verified_packet(last[0])
            if tail[7:15].hex() != session_uid:
                raise ReplayImportError090("Разные игровые сессии в одном SQLite")
        after = resolved.stat()
        current = (after.st_dev, after.st_ino, after.st_size,
                   after.st_mtime_ns, after.st_ctime_ns)
        if current != fingerprint or is_recording_active(resolved) is not False:
            raise ReplayImportError090("Файл изменился или запись возобновилась")
        now = store.active()
        if now is None or now.profile_id != profile_id:
            raise ReplayImportError090("Активный профиль сменился")
        # Windows can resolve RUNNER~1 into runneradmin even though the
        # ProfileStore root still uses its short-path spelling. The
        # registered candidate MUST retain the authoritative store root
        # spelling for ProfileStore.register_recording.relative_to(), and
        # must resolve back to precisely the already validated file.
        owned_path = Path(store.recording_dir(
            profile_id, create=False)) / candidate.name
        if owned_path.resolve(strict=True) != resolved:
            raise ReplayImportError090("Путь записи изменился")
        # No blob writes, no migration: add one QA ownership ledger row.
        store.register_recording(
            profile_id, owned_path, session_uid=session_uid,
            packet_format=2026, player_car_index=player_index)
        return owned_path
    except ReplayImportError090:
        raise
    except (OSError, sqlite3.Error, ValueError, TypeError, RuntimeError) as exc:
        raise ReplayImportError090("Не удалось подтвердить SQLite: " + str(exc)) from exc
