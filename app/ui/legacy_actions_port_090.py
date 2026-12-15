"""Opt-in ARE 0.9 production host adapter for proven v0.8.4 services.

Do not import this from ci/preview_live_090.py: preview must never touch
ProfileStore, persistent Data/ or private GitHub issue submission.
The real production host owns recorder/replay lifetime and provides a
synchronous context-reset callback. This is the first compatibility port,
not a replacement for app/race.py.
"""
from tkinter import messagebox

from ui.onboarding_091 import choose_profile
from ui.bug_report import show_report_dialog


class LegacyActionsPort090:
    def __init__(self, *, root, store, identity, is_recording,
                 on_profile_changed, app_version, before_profile_dialog=None):
        if not callable(is_recording) or not callable(on_profile_changed):
            raise TypeError("Host must supply recorder and context callbacks")
        if not callable(getattr(store, "choose", None)):
            raise TypeError("The original ProfileStore is required")
        if identity is None or not getattr(identity, "profile_id", None):
            raise ValueError("An active, verified profile is required")
        if not isinstance(app_version, str) or not app_version:
            raise ValueError("An app version is required for bug reports")
        self.root = root
        self.store = store
        self.identity = identity
        self.is_recording = is_recording
        self.on_profile_changed = on_profile_changed
        if before_profile_dialog is not None and not callable(before_profile_dialog):
            raise TypeError("Pre-dialog context guard must be callable")
        self.before_profile_dialog = before_profile_dialog
        self.app_version = app_version
        self.shell = None

    def mount(self, shell):
        """Show actions only in the actual production host."""
        if self.shell is not None:
            raise RuntimeError("The production actions are already mounted")
        shell.install_production_actions(
            pilot=self.identity.pilot_name,
            engineer=self.identity.engineer_name,
            on_change_profile=self.change_profile,
            on_report_bug=self.report_bug)
        self.shell = shell

    def change_profile(self):
        """Keep recording immutable across an identity switch.

        choose_profile() is the ORIGINAL v0.8.4 dialog, including permanent
        ProfileStore.choose() and its create/import/restore UX. The production
        host owns all Replay/UDP resets: their absence is a release blocker.
        """
        if self.is_recording():
            messagebox.showwarning(
                "Смена профиля",
                "Сначала завершите текущую запись. Владелец начатой "
                "сессии не меняется.", parent=self.root)
            return False
        # A modal Tk dialog has its own nested event loop. Invalidate any
        # active Replay worker/view BEFORE profile selection can persist
        # a different owner. A cancellation may clear a stale preview but
        # never mutates profile records or Archive ownership.
        if self.before_profile_dialog is not None:
            self.before_profile_dialog()
        previous = self.identity
        chosen = choose_profile(self.root, self.store,
                                protected_profile_id=previous.profile_id)
        if chosen is None:
            return False
        # The original onboarding modal persists its choice before returning.
        # Modal dialogs can run nested Tk event loops: a recording may have
        # started while the user was selecting a profile. Recheck *after*
        # the modal, and compare the selected identity to the actual registry.
        active = self.store.active()
        if (active is None or active.profile_id != chosen.profile_id
                or self.store.get(chosen.profile_id) is None):
            if self.is_recording():
                raise RuntimeError(
                    "Профиль изменён при активной записи; запись должна быть "
                    "остановлена вручную перед восстановлением реестра")
            self.store.choose(previous.profile_id)
            raise RuntimeError("Реестр профилей изменился во время выбора")
        if self.is_recording():
            # Never switch owner of an in-progress archive. If the modal
            # already committed the preference, revert only the preference;
            # the existing archive and identity remain on the old owner.
            if chosen.profile_id != previous.profile_id:
                self.store.choose(previous.profile_id)
            messagebox.showwarning(
                "Смена профиля",
                "Во время выбора профиля началась запись. "
                "Смена отменена; завершите текущую запись.", parent=self.root)
            return False
        try:
            # Even unchanged UUID may have edited pilot/engineer metadata.
            # The context refreshes its identity without resetting ownership.
            self.on_profile_changed(previous, chosen)
        except Exception:
            # Original modal may already have set active_profile. Undo
            # this preference if context cleanup did not succeed.
            if chosen.profile_id != previous.profile_id:
                self.store.choose(previous.profile_id)
            raise
        self.identity = chosen
        if self.shell is not None:
            self.shell.update_production_identity(
                pilot=chosen.pilot_name,
                engineer=chosen.engineer_name)
        return True

    def report_bug(self):
        """Use local legacy form without ever sending to the public repository."""
        from ui.feedback_privacy_090 import enforce_local_only_feedback
        enforce_local_only_feedback()
        messagebox.showwarning(
            "Обратная связь: только локальное сохранение",
            "Основной GitHub-репозиторий теперь публичный. Отправка отчётов "
            "и скриншотов временно отключена; их можно сохранить на ПК "
            "и просмотреть в локальной очереди. Для приватной отправки "
            "требуется отдельный защищённый получатель.",
            parent=self.root)
        return show_report_dialog(self.root, self.app_version)
