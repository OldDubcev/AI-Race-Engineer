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

# Strictly plain UTF-16LE encoded PowerShell, never interpolation into shell.
_SCRIPT = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $s.SetOutputToDefaultAudioDevice()
    $ru = @($s.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'ru-RU'
    })
    if ($ru.Count -gt 0) { $s.SelectVoice($ru[0].VoiceInfo.Name) }
    $s.Rate = -1
    $s.Volume = 85
    $s.Speak([string]$env:ARE_RADIO_TEXT)
} finally { $s.Dispose() }
"""
_CODE = base64.b64encode(_SCRIPT.encode("utf-16le")).decode("ascii")


class LocalRadioVoice:
    """One daemon worker; FIFO speech, finite queue and safe shutdown."""
    def __init__(self, *, enabled=True, capacity=32, runner=None):
        if type(capacity) is not int or not 2 <= capacity <= 200:
            raise ValueError("Invalid voice capacity")
        self.supported = sys.platform == "win32" or runner is not None
        self.enabled = bool(enabled) and self.supported
        self.capacity = capacity
        self._runner = runner or self._speak
        self._queue = deque()
        self._condition = threading.Condition()
        self._thread = None
        self._closed = False
        self._seen = set()
        self._seen_order = deque(maxlen=4096)
        self.error = None
        self._active_process = None
        self._active_priority = None

    def submit(self, entry):
        """Never blocks UI on speech; one unique sequence per session."""
        identity = (entry.profile_key, entry.session_key, entry.sequence)
        with self._condition:
            if not self.enabled or self._closed or identity in self._seen:
                return False
            if len(self._queue) >= self.capacity:
                self.error = "Очередь голосовых сообщений заполнена"
                return False
            if len(self._seen_order) == self._seen_order.maxlen:
                self._seen.discard(self._seen_order[0])
            self._seen_order.append(identity)
            self._seen.add(identity)
            if entry.priority <= 1:
                # A real urgent radio call moves ahead of ordinary chatter.
                self._queue.appendleft((entry.text, entry.priority))
                if (self._active_process is not None and self._active_priority is not None
                        and self._active_priority > 1):
                    try:
                        self._active_process.terminate()
                    except OSError:
                        pass
            else:
                self._queue.append((entry.text, entry.priority))
            if self._thread is None:
                self._thread = threading.Thread(
                    target=self._work, name="ARE-Radio-TTS", daemon=True)
                self._thread.start()
            self._condition.notify()
        return True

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
        try:
            process.wait(timeout=25)
            if process.returncode != 0 and self.enabled and not self._closed:
                raise subprocess.CalledProcessError(process.returncode, "powershell.exe")
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise
        finally:
            with self._condition:
                if self._active_process is process:
                    self._active_process = None

    def _work(self):
        while True:
            with self._condition:
                while not self._queue and not self._closed:
                    self._condition.wait()
                if self._closed:
                    return
                text, priority = self._queue.popleft()
                self._active_priority = priority
            try:
                self._runner(text)
            except (OSError, subprocess.SubprocessError) as exc:
                self.error = type(exc).__name__
            finally:
                with self._condition:
                    self._active_priority = None

    def cancel_pending(self):
        """Invalidate queued speech on a race/profile boundary."""
        with self._condition:
            self._queue.clear()
            if self._active_process is not None:
                try:
                    self._active_process.terminate()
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
                        self._active_process.terminate()
                    except OSError:
                        pass

    def close(self):
        # Closing never waits for a potentially hung system speech driver.
        with self._condition:
            self._closed = True
            self._queue.clear()
            if self._active_process is not None:
                try:
                    self._active_process.terminate()
                except OSError:
                    pass
            self._condition.notify_all()
