"""ARE 0.9 production *composition layer* over the v0.8.4 identity/Archive.

This module is NOT a second application and it does NOT own a UDP socket.
It is an embeddable lifecycle port for the future full app/race.py host.
Recorder, Replay controller, LIVE model and strategy state have one owner,
provided by the caller. Incomplete host integrations fail at construction.
"""
from replay import Archive
from ui.legacy_actions_port_090 import LegacyActionsPort090


class ProductionContext090:
    """Single active profile, original Archive, explicit reset dependencies.

    Calling code must wire its existing Replay worker, telemetry and analysis
    reset functions. Changes never silently retain the previous pilot's data.
    """

    def __init__(self, *, store, identity, before_replay_change,
                 reset_live, reset_analysis):
        if identity is None or not getattr(identity, "profile_id", None):
            raise ValueError("A verified active profile is required")
        if not callable(getattr(store, "active", None)):
            raise TypeError("Existing ProfileStore required")
        for label, fn in (
            ("before_replay_change", before_replay_change),
            ("reset_live", reset_live),
            ("reset_analysis", reset_analysis),
        ):
            if not callable(fn):
                raise TypeError(f"Missing production host callback: {label}")
        active = store.active()
        if active is None or active.profile_id != identity.profile_id:
            raise RuntimeError("Host and persisted active profile disagree")
        self.store = store
        self.identity = identity
        self._before_replay_change = before_replay_change
        self._reset_live = reset_live
        self._reset_analysis = reset_analysis
        self.archive = Archive(store.recording_dir(identity.profile_id,
                                                   create=True))
        self._closed = False
        self._failed = False
        self._recording_probe = None

    def is_recording(self):
        # G2 can write one isolated staging Archive rather than the
        # published replay Archive. Protect nested profile dialogs using
        # that same writer's authoritative live state.
        return (self.archive.db is not None or (
            self._recording_probe is not None
            and bool(self._recording_probe())))

    def set_recording_probe(self, probe):
        if probe is not None and not callable(probe):
            raise TypeError("Recorder probe must be callable")
        if self._closed:
            raise RuntimeError("Profile context closed")
        self._recording_probe = probe

    def on_profile_changed(self, previous, chosen):
        """Post-dialog switch: fail closed until every subsystem resets.

        The original onboarding dialog has already persisted the new active
        ID. The caller (LegacyActionsPort090) reverts it if this function
        raises. Never replace/close an active recording. A failed reset marks
        the context unusable, requiring the host to restart safely rather
        than operate with mixed identity and stale state.
        """
        if self._closed or self._failed:
            raise RuntimeError("Profile context closed or requires restart")
        if previous.profile_id != self.identity.profile_id:
            raise RuntimeError("Stale profile switch request")
        if self.is_recording():
            raise RuntimeError("Cannot switch while a recording is active")
        active = self.store.active()
        if active is None or active.profile_id != chosen.profile_id:
            raise RuntimeError("Profile selection was not persisted")
        if self.store.get(chosen.profile_id) is None:
            raise RuntimeError("Unknown selected profile")
        if chosen.profile_id == previous.profile_id:
            # Profile title, pilot name or engineer persona can change in
            # the original onboarding dialog without changing immutable UUID.
            # Do not keep an outdated host identity after such an edit.
            self.identity = chosen
            return
        try:
            self._before_replay_change()
            # Host callbacks may re-enter Tk / the session dispatcher and
            # begin recording. Recheck ownership after each stage. Never
            # close an archive once its SQLite writer became active.
            if self.is_recording():
                raise RuntimeError("Recording started during Replay reset")
            self._reset_live()
            if self.is_recording():
                raise RuntimeError("Recording started during LIVE reset")
            self._reset_analysis()
            if self.is_recording():
                raise RuntimeError("Recording started during analysis reset")
            # Do not let the next pilot inherit even an idle Archive/session.
            self.archive.close()
            next_archive = Archive(self.store.recording_dir(
                chosen.profile_id, create=True))
        except Exception:
            self._failed = True
            raise
        self.archive = next_archive
        self.identity = chosen

    def mount_actions(self, *, root, shell, app_version):
        if self._closed or self._failed:
            raise RuntimeError("Profile context unavailable")
        port = LegacyActionsPort090(
            root=root, store=self.store, identity=self.identity,
            is_recording=self.is_recording,
            on_profile_changed=self.on_profile_changed,
            before_profile_dialog=self._before_replay_change,
            app_version=app_version)
        port.mount(shell)
        return port

    def close(self):
        if self._closed:
            return
        self._closed = True
        self.archive.close()
