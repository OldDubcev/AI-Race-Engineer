"""Fail-closed ownership gate for read-only ARE 0.9 Replay analytics.

This adapter intentionally reuses ProfileStore's existing session/legacy
ownership semantics. It does not assign, import, create or alter recordings.
Run only in the Replay worker, never directly from a Tk event callback.

Security boundary: reject unknown profiles, unassigned legacy, symlinked
files/directories, wrong directories, invalid extensions, deleted profiles and
currently written sessions. Access is rechecked before each worker load.
"""
from pathlib import Path


def recording_active_for_path(context, sink, store, path):
    """Prove that a published profile archive is separate from the writer.

    Completed-only recording writes exclusively under .pending, then seals
    SQLite, moves to the profile root and registers the completed file.
    Legacy writers do not have this isolation; keep blocking their reads.
    Ownership/ledger membership is independently checked by ReplayAccessGuard.
    """
    if context is None or context._closed or context._failed:
        return None
    try:
        if not context.is_recording():
            return False
        if context.archive.db is not None or sink is None or not sink.completed_only:
            return True
        if sink.identity.profile_id != context.identity.profile_id:
            return True
        home = Path(store.recording_dir(context.identity.profile_id, create=False)).resolve()
        candidate = Path(path)
        if (Path(sink.archive.root).resolve() == home / ".pending"
                and candidate.suffix.lower() == ".sqlite"
                and candidate.resolve().parent == home
                and not candidate.is_symlink()
                and not any(parent.is_symlink() for parent in candidate.parents)):
            return False
        return True
    except (AttributeError, OSError, RuntimeError, TypeError, ValueError):
        return None


class ReplayAccessGuard:
    def __init__(self, store, *, is_recording_active=None, require_active_profile=True):
        if store is None or not callable(getattr(store, "get", None)):
            raise TypeError("Требуется хранилище профилей")
        if not callable(is_recording_active):
            raise TypeError("Проверка активной записи должна быть вызываемой")
        self.store = store
        self.is_recording_active = is_recording_active
        self.require_active_profile = bool(require_active_profile)
        self._legacy_verified = {}

    def __call__(self, profile_id, path):
        """Return True ONLY for a verified recording owned by current profile.

        Reject on *any* ProfileStore/OS error. Never expose local paths to UI.
        A host must call controller.invalidate() synchronously when switching
        the selected recording/profile, before invoking ProfileStore.choose().
        """
        try:
            if not isinstance(profile_id, str) or not profile_id:
                return False
            candidate = Path(path)
            if candidate.suffix.lower() != ".sqlite" or not candidate.is_file():
                return False
            if candidate.is_symlink() or any(parent.is_symlink() for parent in candidate.parents):
                return False
            resolved = candidate.resolve(strict=True)

            person = self.store.get(profile_id)
            if person is None:
                return False
            if self.require_active_profile:
                current = self.store.active()
                if current is None or current.profile_id != profile_id:
                    return False

            # Only an explicit False from the host proves the recorder is
            # not writing this candidate. None/unknown/misconfigured states fail closed.
            if self.is_recording_active(resolved) is not False:
                return False

            data_root = Path(self.store.data_root)
            if data_root.is_symlink():
                return False
            home = Path(self.store.recording_dir(profile_id, create=False))
            if (resolved.parent == home.resolve()
                    and not home.is_symlink()):
                # A file found in the directory is NOT by itself owned:
                # the profile's session ledger must contain this path.
                relative = resolved.relative_to(data_root.resolve()).as_posix()
                for (registered,) in self.store.sessions(profile_id):
                    if registered == relative:
                        return True
                return False

            legacy = data_root / "recordings"
            if resolved.parent != legacy.resolve() or legacy.is_symlink():
                return False
            # A large legacy SQLite may exceed 875 MiB. Calling
            # owned_legacy() before every 256-row read would hash the
            # ENTIRE file thousands of times. For actual ProfileStore,
            # recheck its authoritative ledger on every read and cache
            # a successful full-file SHA only while OS file identity,
            # ctime/mtime and expected ledger hash remain unchanged.
            # Synthetic/foreign stores still use their public API.
            if (not callable(getattr(self.store, "_db", None))
                    or not callable(getattr(self.store, "_hash", None))):
                return any(resolved == Path(p).resolve() for p in
                           self.store.owned_legacy(profile_id))
            with self.store._db() as db:
                row = db.execute(
                    "SELECT sha256 FROM legacy_assignments "
                    "WHERE recording_name=? AND profile_id=?",
                    (resolved.name, profile_id)).fetchone()
            if row is None:
                return False
            stat = resolved.stat()
            fingerprint = (
                stat.st_dev, stat.st_ino, stat.st_size,
                stat.st_mtime_ns, stat.st_ctime_ns)
            key = (profile_id, str(resolved), row[0], fingerprint)
            if self._legacy_verified.get(key) is True:
                return True
            if self.store._hash(resolved) != row[0]:
                return False
            check = resolved.stat()
            if fingerprint != (
                    check.st_dev, check.st_ino, check.st_size,
                    check.st_mtime_ns, check.st_ctime_ns):
                return False
            if len(self._legacy_verified) >= 8:
                self._legacy_verified.clear()
            self._legacy_verified[key] = True
            return True
        except (OSError, ValueError, TypeError, RuntimeError):
            return False
