"""Local nonblocking Windows radio TTS: SAPI via System.Speech, no API keys.

Engine events are consumed once on the Tk polling thread, never on UDP/
SQLite worker callbacks. Windows output follows the PC's default audio
device: PS5 console headsets are NOT automatically bridged to this audio.
"""
from collections import deque
import base64
import os
import subprocess
import sys
import threading
import time

from engineer_conversation import ERS_CODES, ERS_TACTICAL, ers_tactic_valid

# Strictly plain UTF-16LE encoded PowerShell, never interpolation into shell.
_SCRIPT = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $s.SetOutputToDefaultAudioDevice()
    $ru = @($s.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'ru-RU' -and $_.VoiceInfo.Gender -eq 'Male'
    })
    if ($ru.Count -eq 0) { exit 42 }
    $s.SelectVoice($ru[0].VoiceInfo.Name)
    $s.Rate = 0
    $s.Volume = 85
    $s.Speak([string]$env:ARE_RADIO_TEXT)
} finally { $s.Dispose() }
"""
_CODE = base64.b64encode(_SCRIPT.encode("utf-16le")).decode("ascii")


class LocalRadioVoice:
    """One daemon worker; FIFO speech, finite queue and safe shutdown."""
    def __init__(self, *, enabled=True, capacity=4, runner=None, clock=time.monotonic):
        if type(capacity) is not int or not 2 <= capacity <= 200:
            raise ValueError("Invalid voice capacity")
        self.supported = sys.platform == "win32" or runner is not None
        self.enabled = bool(enabled) and self.supported
        self.capacity = capacity
        self._runner = runner or self._speak
        self._clock = clock
        self._values = None
        self._active_entry = None
        self._queue = deque()
        self._condition = threading.Condition()
        self._thread = None
        self._closed = False
        self._seen = set()
        self._seen_order = deque(maxlen=4096)
        self.error = None
        self._active_process = None
        self._active_priority = None
        self._cancelled_process = None

    def submit(self, entry):
        """Never blocks UI on speech; one unique sequence per session."""
        identity = (entry.profile_key, entry.session_key, entry.sequence)
        with self._condition:
            if not self.enabled or self._closed or identity in self._seen:
                return False
            now = self._clock()
            self._queue = deque(e for e in self._queue if self._valid(e, now))
            if not self._valid(entry, now):
                return False
            if len(self._queue) >= self.capacity:
                worst = max(self._queue, key=lambda e: (e.priority, -e.created_at))
                if entry.priority > worst.priority:
                    return False
                self._queue.remove(worst)
            if len(self._seen_order) == self._seen_order.maxlen:
                self._seen.discard(self._seen_order[0])
            self._seen_order.append(identity)
            self._seen.add(identity)
            if entry.priority <= 1:
                # A real urgent radio call moves ahead of ordinary chatter.
                self._queue.appendleft(entry)
                if (self._active_process is not None and self._active_priority is not None
                        and self._active_priority > 1):
                    try:
                        self._terminate_active()
                    except OSError:
                        pass
            else:
                self._queue.append(entry)
            if self._thread is None:
                self._thread = threading.Thread(
                    target=self._work, name="ARE-Radio-TTS", daemon=True)
                self._thread.start()
            self._condition.notify()
        return True

    def _valid(self, entry, now, *, active=False):
        if entry.code == "VOICE_TEST":
            return True
        if now - entry.created_at > (5 if entry.priority == 1 else 3):
            return False
        if self._values is None:
            return True
        v = self._values
        if not active:
            for channel, original in entry.measurements:
                if channel in ("gap_ahead", "gap_behind") and entry.code not in ERS_TACTICAL:
                    current = v.get(channel)
                    if current is None or abs(current - original) > .5:
                        return False
                if channel in ("lap", "position") and v.get(channel) != original:
                    return False
        if entry.code in ("DEFEND", "ATTACK", "CLOSING", "ENERGY_LIMITED") and (v.get("safety_car") != 0 or v.get("pit_status") != 0):
            return False
        if entry.code in ERS_CODES:
            if entry.code in ERS_TACTICAL and any(
                    k == "position" and v.get(k) != original for k, original in entry.measurements):
                return False
            return ers_tactic_valid(entry.code, v, active=active)
        if entry.code == "SAFETY_CAR":
            return v.get("safety_car") in (1, 2)
        if entry.code == "GREEN_FLAG":
            return v.get("safety_car") == 0
        if entry.code == "DEFEND":
            return v.get("gap_behind", 100) <= 1.5
        if entry.code in ("ATTACK", "CLOSING"):
            return v.get("gap_ahead", 100) <= 2.2
        if entry.code == "FUEL_DEFICIT":
            return v.get("reserve", 100) < 0
        if entry.code == "PIT_APPROACH":
            return v.get("tyre_wear_max", 0) >= 45 and v.get("pit_status") == 0 and v.get("safety_car") == 0
        if entry.code == "PIT_COMPLETE":
            return v.get("pit_status") == 0
        if entry.code.startswith("TYRES"):
            return v.get("tyre_wear_max", 0) >= 55
        if entry.code == "CAR_DAMAGE":
            return v.get("damage_max", 0) >= 15
        return True

    def refresh(self, facts):
        """Discard superseded queued/active advice before it reaches the pilot."""
        with self._condition:
            self._values = {f.channel: f.value for f in facts}
            self._queue = deque(e for e in self._queue if self._valid(e, self._clock()))
            # Active messages get predicate validation, not queue age expiry.
            if self._active_entry is not None and not self._valid(
                    self._active_entry, self._active_entry.created_at, active=True):
                if self._active_process is not None:
                    try:
                        self._terminate_active()
                    except OSError:
                        pass

    def _terminate_active(self):
        if self._active_process is not None:
            self._cancelled_process = self._active_process
            self._active_process.terminate()

    def _speak(self, text):
        env = dict(os.environ, ARE_RADIO_TEXT=text)
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        # No shell=True, no network, no voice files, bounded child lifetime.
        process = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive",
             "-EncodedCommand", _CODE],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=creationflags)
        with self._condition:
            self._active_process = process
            if not self.enabled or self._closed or self._active_entry is None or not self._valid(self._active_entry, self._clock()):
                self._terminate_active()
        try:
            process.wait(timeout=25)
            if process.returncode == 42:
                self.error = "Установите мужской русский голос Windows (SAPI)."
            elif process.returncode != 0 and self.enabled and not self._closed and self._cancelled_process is not process:
                raise subprocess.CalledProcessError(process.returncode, "powershell.exe")
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise
        finally:
            with self._condition:
                if self._active_process is process:
                    self._active_process = None
                if self._cancelled_process is process:
                    self._cancelled_process = None

    def _work(self):
        while True:
            with self._condition:
                while not self._queue and not self._closed:
                    self._condition.wait()
                if self._closed:
                    return
                entry = self._queue.popleft()
                if not self._valid(entry, self._clock()):
                    continue
                self._active_entry = entry
                self._active_priority = entry.priority
            try:
                self._runner(entry.text)
            except (OSError, subprocess.SubprocessError) as exc:
                self.error = type(exc).__name__
            finally:
                with self._condition:
                    self._active_priority = None
                    self._active_entry = None

    def cancel_pending(self):
        """Invalidate queued speech on a race/profile boundary."""
        with self._condition:
            self._queue.clear()
            self._active_entry = None
            if self._active_process is not None:
                try:
                    self._terminate_active()
                except OSError:
                    pass

    def set_enabled(self, enabled):
        with self._condition:
            self.enabled = bool(enabled) and self.supported and not self._closed
            if self.enabled:
                self.error = None
            if not self.enabled:
                self._queue.clear()
                if self._active_process is not None:
                    try:
                        self._terminate_active()
                    except OSError:
                        pass

    def close(self):
        # Closing never waits for a potentially hung system speech driver.
        with self._condition:
            self._closed = True
            self._queue.clear()
            self._active_entry = None
            if self._active_process is not None:
                try:
                    self._terminate_active()
                except OSError:
                    pass
            self._condition.notify_all()

