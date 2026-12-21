"""Local, profile-scoped notification preferences and conservative view policy.

No network calls, telemetry writes or profile IDs in the settings filename.
"""
import hashlib
import json
import os
from pathlib import Path
import tempfile

MODES = ("silent", "important", "all")
LABELS = {"silent": "Без уведомлений", "important": "Только важное",
          "all": "Все рекомендации"}


def select_messages(messages, *, mode="all", now=None, limit=12):
    if mode not in MODES:
        mode = "important"
    if mode == "silent":
        return ()
    visible = []
    for msg in messages:
        if mode == "important" and msg.priority > 1:
            continue
        if now is not None and getattr(msg, "expires_at", float("inf")) <= now:
            continue
        visible.append(msg)
    return tuple(sorted(visible, key=lambda x: (x.priority, -getattr(x, "created_at", 0))))[:limit]


class EngineerPreferences:
    """Tiny local preferences separate from ProfileStore and recording data."""
    def __init__(self, path=None):
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share")
        self.path = Path(path) if path is not None else root / "AI Race Engineer" / "engineer_preferences.json"

    @staticmethod
    def _key(profile_key):
        if not isinstance(profile_key, str) or not profile_key:
            return None
        return hashlib.sha256(profile_key.encode("utf-8")).hexdigest()

    def get(self, profile_key):
        key = self._key(profile_key)
        if key is None:
            return "important"
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            mode = data.get(key) if isinstance(data, dict) else None
            return mode if mode in MODES else "important"
        except (OSError, ValueError, UnicodeError, TypeError):
            return "important"

    def set(self, profile_key, mode):
        key = self._key(profile_key)
        if key is None or mode not in MODES:
            return False
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {}
        except (OSError, ValueError, UnicodeError, TypeError):
            data = {}
        data[key] = mode
        tmp = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                             dir=self.path.parent, prefix=".engineer-",
                                             suffix=".tmp", delete=False) as handle:
                tmp = Path(handle.name)
                json.dump(data, handle, ensure_ascii=False, sort_keys=True)
            os.replace(tmp, self.path)
            return True
        except OSError:
            return False
        finally:
            if tmp is not None:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
