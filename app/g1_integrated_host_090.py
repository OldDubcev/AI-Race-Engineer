"""G1 integrated Windows UI host over the REAL v0.8.4 services.

This is an isolated, **offline** integration harness for the future full
production host, not a 0.9 release entrypoint. It never binds UDP, signs a
release, opens a second ProfileStore, or migrates user data. The caller must
explicitly provide an already verified store and identity. The next G2/G3
integration will connect its single LIVE/recorder and complete Replay player.
"""
from pathlib import Path

from live_service_090 import LiveTelemetryService090
from production_context_090 import ProductionContext090
from production_live_090 import ProductionLive090
from ui.app_shell_090 import AppShell090
from ui.live_screens_090 import LiveScreens090
from ui.owned_replay_host_090 import OwnedReplayHost090


class G1IntegratedHost090:
    """Owns the Tk shell, profile boundary and Replay browser lifecycle.

    There is no new database: every identity operation goes to the same
    ProfileStore used by v0.8.4. No socket is created until LIVE is explicitly
    integrated in G2. All Tk callbacks run on the original GUI thread.
    """

    def __init__(self, root, *, store, identity, app_version="v0.9.0-dev"):
        if not callable(getattr(store, "active", None)):
            raise TypeError("Existing ProfileStore required")
        active = store.active()
        if active is None or identity is None or (
                active.profile_id != getattr(identity, "profile_id", None)):
            raise RuntimeError("Existing active profile is not verified")
        if not isinstance(app_version, str) or not app_version:
            raise ValueError("Invalid app version")
        self.root = root
        self.store = store
        self._closed = False
        self.shell = None
        self.service = None
        self.screens = None
        self.replay = None
        self.context = None
        self.actions = None
        self.live = None
        try:
            self.shell = AppShell090(
                root, version=app_version + " · G1 ИНТЕГРАЦИЯ")
            self.shell.pack(fill="both", expand=True)
            # Created but NEVER started or bound: genuine in-memory status
            # model. No fabricated LIVE or synthetic telemetry.
            self.service = LiveTelemetryService090(host="127.0.0.1")
            self.screens = LiveScreens090(self.shell, self.service)
            self.replay = OwnedReplayHost090(
                self.shell, store,
                is_recording_active=self._is_recording_active)
            self.context = ProductionContext090(
                store=store, identity=identity,
                before_replay_change=self.replay.before_profile_change,
                reset_live=self._reset_live,
                reset_analysis=self._reset_analysis)
            self.actions = self.context.mount_actions(
                root=root, shell=self.shell, app_version=app_version)
            # Original profile modal may re-enter Tk. No live receiver is
            # permitted to run while choosing a different session owner.
            self.actions.before_profile_dialog = self._prepare_profile_dialog
            self.shell.set_source_status(
                "G1 · рабочие профили / баг-репорты · UDP отключён")
            self.shell.select("race_control")
            self.screens.start()
        except BaseException:
            self.close()
            raise

    def _is_recording_active(self, path):
        """Return explicit idle proof only for a file not being written."""
        if self.context is None or self.context._closed:
            return None
        if self.context._failed:
            return None
        try:
            # The original Archive can switch SQLite file on session UID.
            # Refuse any Replay load while it owns a SQLite writer.
            if self.context.is_recording():
                return True
            return False
        except (OSError, RuntimeError):
            return None

    def start_live(self, *, host="127.0.0.1", port=20777):
        """Explicit G2 session launch. Does not alter G1 offline startup."""
        if self._closed or self.context is None or self.context._failed:
            raise RuntimeError("Host is closed or identity is unsafe")
        if self.live is not None:
            raise RuntimeError("LIVE already attached; stop before restarting")
        live = ProductionLive090(
            context=self.context, host=host, port=port)
        try:
            live.start()
        except BaseException:
            # ProductionLive cleans its own socket and writer on failure.
            raise
        self.live = live
        self.screens.service = live
        self.shell.set_source_status("LIVE · F1 25 · UDP " + str(port))
        return live

    def stop_live(self):
        """Join writer before clearing LIVE; never close SQLite from Tk."""
        if self.live is not None:
            self.live.stop()
            self.live = None
        if self.screens is not None:
            self.screens.service = self.service
        if self.service is not None:
            self.service.invalidate()
        if self.shell is not None and not self._closed:
            self.shell.set_source_status("LIVE отключён · запись завершена")

    def _prepare_profile_dialog(self):
        # LegacyActionsPort already refuses opening if Archive.db is active.
        # When LIVE has started without packets, disconnect it to prevent
        # a recording starting inside the original nested Tk modal.
        if self.live is not None:
            self.stop_live()
        self.replay.before_profile_change()

    def _reset_live(self):
        if self.live is not None:
            self.stop_live()
        elif self.service is not None:
            self.service.invalidate()

    def _reset_analysis(self):
        """Rebuild the view after verified source snapshot invalidation."""
        if self.shell is not None:
            self.shell.select("race_control")

    def close(self):
        if self._closed:
            return
        self._closed = True
        errors = []
        # Timers/workers first, Archive last. Keep operation idempotent.
        for item in (self.screens, self.replay, self.live, self.service, self.context):
            if item is not None:
                try:
                    item.close()
                except Exception as exc:
                    errors.append(exc)
        if errors:
            raise RuntimeError(
                "G1 host could not release all resources") from errors[0]
