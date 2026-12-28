"""G1 integrated Windows UI host over the REAL v0.8.4 services.

This is an isolated, **offline** integration harness for the future full
production host, not a 0.9 release entrypoint. It never binds UDP, signs a
release, opens a second ProfileStore, or migrates user data. The caller must
explicitly provide an already verified store and identity. The next G2/G3
integration will connect its single LIVE/recorder and complete Replay player.
"""
from pathlib import Path
import time
import tkinter as tk

from live_service_090 import LiveTelemetryService090
from production_context_090 import ProductionContext090
from production_live_090 import ProductionLive090
from ui.app_shell_090 import AppShell090
from ui.live_screens_090 import LiveScreens090
from ui.owned_replay_host_090 import OwnedReplayHost090
from ui.setup_lab_screen import SetupLabHost


class G1IntegratedHost090:
    """Owns the Tk shell, profile boundary and Replay browser lifecycle.

    There is no new database: every identity operation goes to the same
    ProfileStore used by v0.8.4. No socket is created until LIVE is explicitly
    integrated in G2. All Tk callbacks run on the original GUI thread.
    """

    def __init__(self, root, *, store, identity, app_version="v0.9.0-dev",
                 shell_label="G1 ИНТЕГРАЦИЯ"):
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
        self.setup_lab = None
        self.context = None
        self.actions = None
        self.live = None
        self._live_status_after = None
        self._recording_badge = None
        self._recording_saved_count = 0
        self._recording_discarded_count = 0
        self._recording_recovery_count = 0
        self._recording_popup = None
        try:
            self.shell = AppShell090(
                root, version=app_version + " · " + shell_label)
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
            self.setup_lab = SetupLabHost(self.shell, store,
                                          is_recording_active=self._setup_recording_active,
                                          live_provider=self._setup_live_snapshot,
                                          send_setup=self.screens.publish_setup_trial)
            self.actions = self.context.mount_actions(
                root=root, shell=self.shell, app_version=app_version)
            # Original profile modal may re-enter Tk. No live receiver is
            # permitted to run while choosing a different session owner.
            self.actions.before_profile_dialog = self._prepare_profile_dialog
            self.shell.set_source_status(
                "G1 · рабочие профили / баг-репорты · UDP отключён")
            self.shell.select("live_race")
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

    def _setup_live_snapshot(self):
        # Callable from voice worker: only the thread-safe receiver snapshot,
        # never Tk nor a second UDP consumer.
        live=self.live
        if self._closed or live is None or live.error is not None:
            return None
        snapshot=live.latest()
        return live,snapshot,time.monotonic(),bool(self.screens.simulation)

    def _setup_recording_active(self, path):
        """Allow published native records while the only writer uses .pending.

        Never relax the existing general Replay guard. Setup history still
        requires the active-profile ledger and the actual completed-only sink.
        """
        state = self._is_recording_active(path)
        if state is not True:
            return state
        try:
            sink = self.live.sink if self.live is not None else None
            if (self.context.archive.db is None and sink is not None
                    and sink.completed_only
                    and sink.identity.profile_id == self.context.identity.profile_id
                    and Path(path).parent == self.store.recording_dir(
                        self.context.identity.profile_id, create=False).resolve()):
                return False
        except (AttributeError, OSError, RuntimeError, ValueError):
            pass
        return True

    def start_live(self, *, host="127.0.0.1", port=20777,
                   completed_only=False):
        """Explicit G2 session launch. Does not alter G1 offline startup."""
        if self._closed or self.context is None or self.context._failed:
            raise RuntimeError("Host is closed or identity is unsafe")
        if self.live is not None:
            raise RuntimeError("LIVE already attached; stop before restarting")
        live = ProductionLive090(
            context=self.context, host=host, port=port,
            completed_only=completed_only)
        try:
            live.start()
        except BaseException:
            # ProductionLive cleans its own socket and writer on failure.
            raise
        self.live = live
        if completed_only:
            self._recording_badge = tk.Label(
                self.shell.topbar, text="● ЗАПИСЬ · ОЖИДАНИЕ",
                bg="#17243a", fg="#e7b770",
                font=("Segoe UI", 10, "bold"), padx=12)
            self._recording_badge.pack(side="right", pady=16)
        self.screens.service = live
        self.shell.set_source_status("LIVE · ожидание F1 25 · UDP " + str(port))
        self._poll_live_status()
        return live

    def _poll_live_status(self):
        """Reflect verified LIVE/NO SIGNAL/WRITE ERROR, never stale green."""
        self._live_status_after = None
        if self._closed or self.live is None:
            return
        try:
            if self.live.error:
                if self.setup_lab is not None:
                    self.setup_lab.offline()
                label = "ОШИБКА LIVE / ЗАПИСИ · приём остановлен"
            else:
                snap = self.live.latest()
                if self.setup_lab is not None:
                    self.setup_lab.sync(snap, profile_id=self.context.identity.profile_id,
                                        source=self.live, simulation=getattr(self.screens, 'simulation', False))
                if snap.status == "LIVE":
                    source = "СИМУЛЯЦИЯ UDP" if getattr(self.screens, "simulation", False) else "LIVE · F1 25"
                    label = f"{source} · {snap.packet_rate:.0f} пак/с"
                elif snap.status == "СИГНАЛ ПОТЕРЯН":
                    label = "LIVE · СИГНАЛ ПОТЕРЯН"
                else:
                    label = "LIVE · ОЖИДАНИЕ UDP"
            self.shell.set_source_status(label)
            self._poll_recording_status()
        except (RuntimeError, ValueError):
            if self.setup_lab is not None:
                self.setup_lab.offline()
            self.shell.set_source_status("LIVE · источник недоступен")
        if not self._closed and self.live is not None:
            self._live_status_after = self.root.after(
                500, self._poll_live_status)

    def _show_recording_notice(self, message, *, error=False):
        """Non-modal Tk notification, always on main UI thread."""
        if self._closed:
            return
        if self._recording_popup is not None:
            try:
                self._recording_popup.destroy()
            except tk.TclError:
                pass
        popup = tk.Toplevel(self.root)
        popup.title("AI Race Engineer · запись")
        popup.configure(bg="#17243a")
        popup.transient(self.root)
        tk.Label(popup, text=message, bg="#17243a",
                 fg="#ffb4b4" if error else "#8aebbb",
                 font=("Segoe UI", 11, "bold"), padx=22, pady=17
                 ).pack()
        popup.geometry("+{}+{}".format(
            self.root.winfo_rootx() + 40, self.root.winfo_rooty() + 85))
        popup.after(5000, popup.destroy)
        self._recording_popup = popup

    def _poll_recording_status(self):
        if self.live is None or self._recording_badge is None:
            return
        sink = self.live.sink
        if sink is None:
            return
        state = sink.status()
        elapsed = state["elapsed_seconds"]
        if state["recording"]:
            value = "● ЗАПИСЬ · {:02d}:{:02d}:{:02d}".format(
                elapsed // 3600, (elapsed // 60) % 60, elapsed % 60)
            color = "#ff7979"
        elif state["saved_count"]:
            value, color = "✓ ЗАПИСЬ СОХРАНЕНА", "#8aebbb"
        elif state["discarded_count"]:
            value, color = "! ЗАПИСЬ НЕ СОХРАНЕНА", "#ffb4b4"
        else:
            value, color = "● ЗАПИСЬ · ОЖИДАНИЕ", "#e7b770"
        self._recording_badge.configure(text=value, fg=color)
        if state["saved_count"] > self._recording_saved_count:
            self._show_recording_notice("Сессия сохранена в Replay")
        recovered=state.get("recovery_count",0)
        if recovered > getattr(self,"_recording_recovery_count",0):
            self._show_recording_notice(
                "Завершение не подтверждено. Запись оставлена для восстановления.", error=True)
        elif state["discarded_count"] > self._recording_discarded_count:
            self._show_recording_notice(
                "Запись не сохранена. Проверьте диагностику QA.", error=True)
        self._recording_recovery_count=recovered
        self._recording_saved_count = state["saved_count"]
        self._recording_discarded_count = state["discarded_count"]

    def stop_live(self):
        """Join writer before clearing LIVE; never close SQLite from Tk."""
        if self._live_status_after is not None:
            self.root.after_cancel(self._live_status_after)
            self._live_status_after = None
        if self.live is not None:
            self.live.stop()
            self.live = None
        if self.setup_lab is not None:
            self.setup_lab.offline()
        if self._recording_badge is not None:
            self._recording_badge.destroy()
            self._recording_badge = None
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
        if self.setup_lab is not None:
            self.setup_lab.before_profile_change()
        self.replay.before_profile_change()

    def _reset_live(self):
        if self.live is not None:
            self.stop_live()
        elif self.service is not None:
            self.service.invalidate()

    def _reset_analysis(self):
        """Rebuild the view after verified source snapshot invalidation."""
        if self.setup_lab is not None:
            self.setup_lab.reset()
        if self.shell is not None:
            self.shell.select("live_race")

    def close(self):
        if self._closed:
            return
        if self._live_status_after is not None:
            self.root.after_cancel(self._live_status_after)
            self._live_status_after = None
        # The receiver owns the SQLite writer. A failed join MUST abort
        # shutdown before ProductionContext can close its Archive from Tk.
        # Do not mark _closed on failure: permit a safe shutdown retry.
        if self.screens is not None:
            self.screens.close()
        if self.live is not None:
            self.live.close()
        if self.setup_lab is not None:
            self.setup_lab.close()
        if self.replay is not None:
            self.replay.close()
        if self.service is not None:
            self.service.close()
        if self.context is not None:
            self.context.close()
        self._closed = True


