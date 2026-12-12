"""Fail-closed ownership gate for read-only ARE 0.9 Replay analytics.

This adapter intentionally reuses ProfileStore's existing session/legacy
ownership semantics. It does not assign, import, create or alter recordings.
Run only in the Replay worker, never directly from a Tk event callback.

Security boundary: reject unknown profiles, unassigned legacy, symlinked
files/directories, wrong directories, invalid extensions, deleted profiles and
currently written sessions. Access is rechecked before each worker load.
"""
from pathlib import Path


class ReplayAccessGuard:
    def __init__(self, store, *, is_recording_active=None, require_active_profile=True):
        if store is None or not callable(getattr(store, "get", None)):
            raise TypeError("Требуется хранилище профилей")
        if not callable(is_recording_active):
            raise TypeError("Проверка активной записи должна быть вызываемой")
        self.store = store
        self.is_recording_active = is_recording_active
        self.require_active_profile = bool(require_active_profile)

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
            # idle. None/unknown/misconfigured states fail closed.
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
            # owned_legacy rechecks the recorded SHA-256; unlike
            # unassigned_legacy it excludes unclaimed and reserved files.
            return any(resolved == Path(p).resolve() for p in
                       self.store.owned_legacy(profile_id))
        except (OSError, ValueError, TypeError, RuntimeError):
            return False
