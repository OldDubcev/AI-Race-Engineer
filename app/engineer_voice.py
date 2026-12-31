"""Local nonblocking Windows radio TTS: neural Piper sidecar, male SAPI fallback.

Engine events are consumed once on the Tk polling thread, never on UDP/
SQLite worker callbacks. Windows output follows the PC's default audio
device: PS5 console headsets are NOT automatically bridged to this audio.
"""
from collections import deque
import base64
import json
from pathlib import Path
import queue
import os
import subprocess
import sys
import threading
import time

from engineer_conversation import ERS_CODES, ERS_TACTICAL, ers_tactic_valid
import voice_component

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
PRACTICE_SYNTH_TIMEOUT=12


class VoiceCancelled(Exception):
    """The radio call ceased to be relevant before or during playback."""


class PiperFailure(RuntimeError):
    """Bounded public diagnostic; no text, paths or subprocess stderr."""
    def __init__(self,stage,reason):
        self.stage=stage
        self.reason=reason
        super().__init__(f"{stage}: {reason}")


class PiperClient:
    """Persistent isolated voice process; only text and tiny JSON replies cross pipes."""
    def __init__(self, command, *, stderr=subprocess.DEVNULL):
        self.command = tuple(command)
        self.stderr = stderr
        self._lock = threading.Lock()
        self._process = None
        self._responses = None
        self._ready = False

    @staticmethod
    def _read(process, responses):
        try:
            while True:
                line = process.stdout.readline(4096)
                if not line:
                    break
                if len(line) >= 4096:
                    break
                responses.put_nowait(json.loads(line))
        except (OSError, ValueError, queue.Full):
            pass
        finally:
            # Drain/close handles and reap even if the app cancelled a request.
            try:
                process.wait(timeout=2)
            except (OSError, subprocess.SubprocessError):
                pass
            for stream in (process.stdout, process.stdin):
                try:
                    stream.close()
                except OSError:
                    pass
            try:
                responses.put_nowait(None)
            except queue.Full:
                pass

    def stop(self):
        with self._lock:
            process, self._process = self._process, None
            self._ready = False
        if process is not None:
            try:
                process.terminate()
            except OSError:
                pass

    def _wait(self, process, responses, expected, timeout, cancel):
        deadline = time.monotonic() + timeout
        reason="timeout"
        while time.monotonic() < deadline:
            if cancel is not None and cancel.is_set():
                self.stop()
                raise VoiceCancelled()
            try:
                reply = responses.get(timeout=.05)
            except queue.Empty:
                code=process.poll()
                if code is not None:
                    reason=f"process_exit_{code}"
                    break
                continue
            if cancel is not None and cancel.is_set():
                self.stop()
                raise VoiceCancelled()
            if isinstance(reply, dict) and reply.get("status") == expected:
                return reply
            if isinstance(reply,dict) and reply.get("status")=="error":
                kind=reply.get("kind")
                reason=kind if isinstance(kind,str) and len(kind)<=48 and kind.isidentifier() else "worker_error"
            else:
                code=process.poll()
                reason=(f"process_exit_{code}" if code is not None else "pipe_closed") if reply is None else "protocol_error"
            break
        self.stop()
        raise PiperFailure(expected,reason)

    def start(self, cancel=None):
        with self._lock:
            if cancel is not None and cancel.is_set():
                raise VoiceCancelled()
            if self._ready and self._process is not None and self._process.poll() is None:
                return
            process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=self.stderr, bufsize=0,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            responses = queue.Queue(maxsize=8)
            self._process, self._responses = process, responses
            self._ready = False
            threading.Thread(target=self._read, args=(process, responses), daemon=True).start()
        self._wait(process, responses, "ready", 25, cancel)
        with self._lock:
            if process is not self._process:
                raise VoiceCancelled()
            self._ready = True

    def request(self, operation, *, text=None, cancel=None, timeout=5):
        if cancel is not None and cancel.is_set():
            raise VoiceCancelled()
        with self._lock:
            process, responses = self._process, self._responses
            if process is None or not self._ready:
                raise RuntimeError("Piper voice is not ready")
            data = {"op": operation}
            if text is not None:
                data["text"] = text
            try:
                process.stdin.write((json.dumps(data, ensure_ascii=True) + "\n").encode("ascii"))
                process.stdin.flush()
            except (OSError, ValueError) as exc:
                self._ready = False
                raise RuntimeError("Piper voice pipe closed") from exc
        return self._wait(process, responses,
                          {"synth": "synthesized", "play": "played", "discard": "discarded"}[operation],
                          timeout, cancel)


def bundled_piper_command():
    """Explicit, verified portable lookup (never on the UI thread)."""
    if sys.platform != "win32":
        return None
    try:
        spec, pack = voice_component.runtime_descriptor()
        if spec is not None and pack is not None:
            return voice_component.verify_tree(pack, spec)
    except (OSError, ValueError, voice_component.ComponentError):
        pass
    return None


class LocalRadioVoice:
    """One daemon worker; FIFO speech, finite queue and safe shutdown."""
    def __init__(self, *, enabled=True, capacity=4, runner=None, clock=time.monotonic, piper_command=None, component_installer=None):
        if type(capacity) is not int or not 2 <= capacity <= 200:
            raise ValueError("Invalid voice capacity")
        self.supported = sys.platform == "win32" or runner is not None or piper_command is not None or component_installer is not None
        self.enabled = bool(enabled) and self.supported
        self.capacity = capacity
        self._component_installer = component_installer
        if (self._component_installer is None and runner is None and piper_command is None
                and sys.platform == "win32" and voice_component.runtime_enabled()):
            self._component_installer = voice_component.provision
        # Only the production bootstrap enables async verified provisioning.
        # Explicit test commands are injected by tests, not resolved from PATH.
        command = piper_command
        self._piper = PiperClient(command) if command else None
        self._piper_command=tuple(command) if command else None
        self._retry_piper_at=0.
        self._piper_failures=0
        self._last_piper_failure=""
        self._component_thread = None
        self._component_result = None
        self._component_cancel = threading.Event()
        self._component_status = ""
        self._backend = ("Руслан · загрузка" if self._piper else
                         "Windows · Руслан готовится" if self._component_installer else "Windows")
        self._runner = runner or self._speak
        self._active_cancel = None
        self._warming = threading.Event()
        self._clock = clock
        self._values = None
        self._active_entry = None
        self._queue = deque()
        self._setup_validators = {}
        self._setup_delivery = {}
        self._condition = threading.Condition()
        self._thread = None
        self._closed = False
        self._seen = set()
        self._seen_order = deque(maxlen=4096)
        self.error = None
        self._active_process = None
        self._active_priority = None
        self._cancelled_process = None

    @property
    def backend(self):
        return self._backend

    @property
    def component_status(self):
        return self._component_status

    def _start_component_locked(self):
        if self._component_installer is None or self._component_thread is not None or self._closed:
            return
        self._component_status = "Проверка голосового пакета «Руслан»…"
        self._component_thread = threading.Thread(target=self._provision_component,
            name="ARE-Voice-Install", daemon=True)
        self._component_thread.start()

    def _provision_component(self):
        def progress(done, total):
            self._component_status = f"Загрузка Руслана: {done * 100 // total}%"
        try:
            command = self._component_installer(self._component_cancel, progress)
        except Exception:
            # Optional dependency failure must never stop the live engineer.
            with self._condition:
                if not self._closed:
                    self._backend = "Windows · резерв"
                    self._component_status = "Руслан недоступен. Повторите установку кнопкой «Проверить голос»."
            return
        with self._condition:
            if not self._closed:
                self._component_result = command
                self._component_status = "Руслан установлен. Запуск…"
                self._condition.notify_all()

    def retry_component(self):
        with self._condition:
            if (self._closed or not self.enabled or self._component_installer is None
                    or self._piper is not None or self._component_result is not None
                    or self._component_thread is not None and self._component_thread.is_alive()):
                return False
            self._component_thread = None
            self._backend = "Windows · Руслан готовится"
            # Reuse the already verified installed command on explicit retry.
            # The worker will warm it before taking the following voice test.
            if self._piper_command is not None:
                self._component_result=self._piper_command
                self._condition.notify_all()
            else:
                self._start_component_locked()
            self._start_worker_locked()
            return True

    def warmup(self):
        # No model loading, pipe I/O or audio on the UI thread.
        with self._condition:
            if self.enabled and not self._closed and (self._piper is not None or self._component_installer is not None):
                self._start_component_locked()
                self._start_worker_locked()

    def _start_worker_locked(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._work, name="ARE-Radio-TTS", daemon=True)
            self._thread.start()

    @staticmethod
    def _identity(entry):
        return (entry.profile_key,entry.session_key,entry.sequence)

    def setup_delivery(self,entry):
        with self._condition:
            return self._setup_delivery.get(self._identity(entry))

    def practice_delivery(self,owner):
        """Sidecar acknowledgement, not an audio-device or audibility test."""
        if owner is None:
            return ""
        profile,uid,player,_=owner
        with self._condition:
            states=[v for (p,s,_),v in self._setup_delivery.items()
                    if p==profile and s==f"{uid}:{player}"]
            if not states:
                return ""
            last={"queued":"ожидает безопасного окна","started":"начато, подтверждение ожидается",
                  "played":"воспроизведение подтверждено","dropped":"отменено до воспроизведения",
                  "uncertain":"воспроизведение не подтверждено"}.get(states[-1],"")
            text=f"Радио практики: подтверждено {states.count('played')}. Последнее: {last}."
            if self._piper_failures:
                text+=f" Сбоев Руслана: {self._piper_failures}; последний: {self._last_piper_failure}."
            return text

    def _mark_setup(self,entry,status):
        if entry.code=="SETUP_CHECK":
            self._setup_delivery[self._identity(entry)]=status
            while len(self._setup_delivery)>128:
                self._setup_delivery.pop(next(iter(self._setup_delivery)))

    def _drop(self,entry):
        self._mark_setup(entry,"dropped")
        self._setup_validators.pop(self._identity(entry),None)

    def _prune_locked(self,now):
        kept=deque()
        for entry in self._queue:
            if self._valid(entry,now,active=entry.code=="SETUP_CHECK"):
                kept.append(entry)
            else:
                self._drop(entry)
        self._queue=kept

    def _wait_play_locked(self,entry,cancel):
        # Synthesis and playback are separate. A temporary corner is not a
        # cancellation; the exact guarded report waits for a fresh straight.
        while (entry is not None and self.enabled and not self._closed
                and not cancel.is_set()):
            now=self._clock()
            if not self._valid(entry,now,active=entry.code=="SETUP_CHECK"):
                return False
            if self._valid(entry,now):
                self._mark_setup(entry,"started")
                return True
            if entry.code!="SETUP_CHECK":
                return False
            self._condition.wait(.1)
        return False

    def submit(self, entry, *, validator=None):
        """Never blocks UI on speech; one unique sequence per session."""
        identity = (entry.profile_key, entry.session_key, entry.sequence)
        with self._condition:
            if not self.enabled or self._closed or (identity in self._seen and
                    self._setup_delivery.get(identity)!="dropped"):
                return False
            now = self._clock()
            self._prune_locked(now)
            # Only one short-lived setup instruction may wait or speak.
            # No ungated SETUP_TRIAL can pass through generic voice submission.
            if entry.code in ("SETUP_TRIAL","SETUP_CHECK"):
                if not callable(validator) or any(e.code in ("SETUP_TRIAL","SETUP_CHECK") for e in self._queue) or (
                        self._active_entry is not None and self._active_entry.code in ("SETUP_TRIAL","SETUP_CHECK")):
                    return False
                self._setup_validators[identity]=validator
            if not self._valid(entry, now, active=entry.code=="SETUP_CHECK"):
                self._setup_validators.pop(identity,None)
                return False
            if len(self._queue) >= self.capacity:
                worst = max(self._queue, key=lambda e: (e.priority, -e.created_at))
                if entry.priority > worst.priority:
                    self._setup_validators.pop(identity,None)
                    return False
                self._queue.remove(worst)
                self._drop(worst)
            if identity not in self._seen:
                if len(self._seen_order) == self._seen_order.maxlen:
                    self._seen.discard(self._seen_order[0])
                self._seen_order.append(identity)
                self._seen.add(identity)
            self._mark_setup(entry,"queued")
            if entry.priority <= 1:
                # A real urgent radio call moves ahead of ordinary chatter.
                self._queue.appendleft(entry)
                if self._active_priority is not None and self._active_priority > 1:
                    try:
                        self._cancel_active_locked()
                    except OSError:
                        pass
            else:
                self._queue.append(entry)
            self._start_component_locked()
            self._start_worker_locked()
            self._condition.notify()
        return True

    def _valid(self, entry, now, *, active=False):
        if entry.code == "VOICE_TEST":
            return True
        if entry.code in ("SETUP_TRIAL","SETUP_CHECK"):
            guard=self._setup_validators.get((entry.profile_key,entry.session_key,entry.sequence))
            try:
                if not callable(guard) or guard() is not True:
                    return False
            except Exception:
                return False
        if now - entry.created_at > (90 if entry.code=="SETUP_CHECK" else 5 if entry.priority == 1 else 3):
            return False
        if self._values is None:
            return entry.code!="SETUP_CHECK"
        v = self._values
        if not v:
            return False
        if entry.code=="SETUP_CHECK":
            briefing="qualifying_briefing" in entry.evidence
            from weekend_engineering import QUALIFYING,SPRINT_QUALIFYING
            stages={1,2,3,4}|(QUALIFYING|SPRINT_QUALIFYING if briefing else set())
            if (v.get("session_type_id") not in stages or v.get("safety_car")!=0
                    or briefing and (v.get("driver_status")!=0 or not 0<=v.get("speed",-1)<=2)
                    or v.get("result_status") in (3,4,5,6,7)):
                return False
            resource_box="practice_resource_box" in entry.evidence
            if resource_box and (v.get("pit_status")!=0 or v.get("driver_status") not in (1,4)):
                return False
            if not active and not (0<=v.get("speed",-1)<=2 and v.get("driver_status")==0):
                if (v.get("pit_status")!=0 or v.get("driver_status") not in (1,4)
                        or v.get("speed",0)<(20 if resource_box else 80) or abs(v.get("steer",1))>.08
                        or v.get("brake",1)>.10 or (not resource_box and v.get("throttle",0)<.35)):
                    return False
        from engineer_conversation import RACE_ONLY, race_context_confirmed
        if entry.code in RACE_ONLY and not race_context_confirmed(v):
            return False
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
            self._prune_locked(self._clock())
            self._condition.notify_all()
            # Active messages get predicate validation, not queue age expiry.
            if self._active_entry is not None and not self._valid(
                    self._active_entry, self._active_entry.created_at, active=True):
                self._cancel_active_locked()

    def _cancel_active_locked(self):
        if self._active_cancel is not None:
            self._active_cancel.set()
        try:
            self._terminate_active()
        except OSError:
            pass

    def _terminate_active(self):
        if self._active_process is not None:
            self._cancelled_process = self._active_process
            self._active_process.terminate()

    def _piper_failed(self,stage,exc):
        reason=exc.reason if isinstance(exc,PiperFailure) else type(exc).__name__
        winerror=getattr(exc,"winerror",None)
        if type(winerror) is int:
            reason+=f" (WinError {winerror})"
        self._piper_failures+=1
        self._last_piper_failure=f"{stage} / {reason}"
        self.error=f"Руслан: {stage} / {reason}."
        self._component_status=f"Руслан: {stage} / {reason}. Автоматическое восстановление."
        self._backend="Windows · резерв"

    def _speak(self, text):
        from engineer_conversation import normalize_radio_speech
        text=normalize_radio_speech(text)
        cancel = self._active_cancel
        if cancel is None or cancel.is_set():
            return
        if self._piper is None and self._piper_command and self._clock()>=self._retry_piper_at:
            self._piper=PiperClient(self._piper_command)
        if self._piper is not None:
            # Two attempts at startup/synthesis only. No sound has started,
            # so recovery can replay the SAME entry safely. Never duplicate
            # an utterance once the play request may have reached Windows.
            for attempt in range(2):
                stage="запуск"
                try:
                    self._piper.start(cancel)
                    self._backend="Руслан"
                    with self._condition:
                        entry=self._active_entry
                        if (cancel.is_set() or not self.enabled or self._closed or entry is None
                                or not self._valid(entry,self._clock(),active=entry.code=="SETUP_CHECK")):
                            return
                    stage="синтез"
                    self._piper.request("synth",text=text,cancel=cancel,timeout=PRACTICE_SYNTH_TIMEOUT if entry.code in ("SETUP_CHECK","VOICE_TEST") else 5)
                    with self._condition:
                        valid=self._wait_play_locked(entry,cancel)
                    if not valid:
                        stage="отмена"
                        self._piper.request("discard",cancel=cancel,timeout=1)
                        return
                    stage="воспроизведение"
                    self._piper.request("play",cancel=cancel,timeout=25)
                    with self._condition:
                        self._mark_setup(entry,"played")
                    self.error=None
                    self._component_status=""
                    return
                except VoiceCancelled:
                    return
                except (OSError,RuntimeError,subprocess.SubprocessError) as exc:
                    self._piper.stop()
                    self._piper_failed(stage,exc)
                    if stage in ("воспроизведение","отмена"):
                        self._piper=None
                        self._retry_piper_at=self._clock()+15.
                        return
                    if cancel.is_set():
                        return
                    with self._condition:
                        entry=self._active_entry
                        if (entry is None or not self.enabled or self._closed
                                or not self._valid(entry,self._clock(),active=entry.code=="SETUP_CHECK")):
                            return
                    if attempt==0:
                        continue
                    self._piper=None
                    self._retry_piper_at=self._clock()+15.
                    self._component_status+=" Резерв: эта же реплика."
            # Both failures happened before playback. Try the same current
            # message in Windows SAPI, not only the next engineer call.
        if not cancel.is_set():
            self._speak_sapi(text)

    def _speak_sapi(self, text):
        with self._condition:
            if (self._active_entry is not None and self._active_entry.code in ("SETUP_TRIAL","SETUP_CHECK")
                    and not self._wait_play_locked(self._active_entry,self._active_cancel)):
                return
        env = dict(os.environ, ARE_RADIO_TEXT=text)
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        # No shell=True, no network, no voice files, bounded child lifetime.
        try:
            process = subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-NonInteractive",
                 "-EncodedCommand", _CODE],
                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=creationflags)
        except OSError as exc:
            with self._condition:
                if self._active_entry is not None:
                    self._mark_setup(self._active_entry,"dropped")
            self.error=f"Резерв SAPI: запуск / {type(exc).__name__}."
            return
        with self._condition:
            self._active_process = process
            if not self.enabled or self._closed or self._active_entry is None or self._active_cancel is None or self._active_cancel.is_set() or not self._valid(self._active_entry,self._clock(),active=self._active_entry.code=="SETUP_CHECK"):
                self._terminate_active()
        try:
            process.wait(timeout=25)
            if process.returncode == 0:
                with self._condition:
                    if self._active_entry is not None:
                        self._mark_setup(self._active_entry,"played")
                self.error = None
            elif process.returncode == 42:
                with self._condition:
                    if self._active_entry is not None:
                        self._mark_setup(self._active_entry,"dropped")
                self.error = "Резерв SAPI: мужской русский голос не установлен."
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

    def _warm_piper(self):
        if self._piper is not None:
            try:
                self._piper.start(self._warming)
                self._backend = "Руслан"
                self._component_status = ""
            except VoiceCancelled:
                pass
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                self._piper_failed("прогрев",exc)
                self._piper.stop()
                self._piper = None
                self._retry_piper_at=self._clock()+15.

    def _work(self):
        self._warm_piper()
        while True:
            warm = False
            with self._condition:
                while not self._queue and self._component_result is None and not self._closed:
                    self._condition.wait()
                if self._closed:
                    return
                if self._component_result is not None:
                    self._piper_command=tuple(self._component_result)
                    self._piper = PiperClient(self._piper_command)
                    self._component_result = None
                    self._backend = "Руслан · загрузка"
                    warm = True
                else:
                    entry = self._queue.popleft()
                    if not self._valid(entry, self._clock(),active=entry.code=="SETUP_CHECK"):
                        self._drop(entry)
                        continue
                    self._active_entry = entry
                    self._active_cancel = threading.Event()
                    self._active_priority = entry.priority
            if warm:
                self._warm_piper()
                continue
            try:
                if self._runner!=self._speak and entry.code=="SETUP_CHECK":
                    with self._condition:
                        if not self._wait_play_locked(entry,self._active_cancel):
                            continue
                self._runner(entry.text)
            except (OSError, subprocess.SubprocessError) as exc:
                self.error = type(exc).__name__
            finally:
                with self._condition:
                    delivery=self._setup_delivery.get(self._identity(entry))
                    if delivery=="queued":
                        self._drop(entry)
                    elif delivery=="started" and self._runner==self._speak:
                        self._mark_setup(entry,"uncertain")
                    self._setup_validators.pop(self._identity(entry),None)
                    self._active_priority = None
                    self._active_entry = None
                    self._active_cancel = None

    def cancel_pending(self):
        """Invalidate queued/active speech on race/profile boundaries."""
        with self._condition:
            for entry in self._queue:
                self._drop(entry)
            self._queue.clear()
            self._setup_validators.clear()
            self._condition.notify_all()
            self._cancel_active_locked()
            self._active_entry = None

    def set_enabled(self, enabled):
        with self._condition:
            self.enabled = bool(enabled) and self.supported and not self._closed
            if self.enabled:
                self.error = None
                if self._piper is not None or self._component_installer is not None:
                    self._start_component_locked()
                    self._start_worker_locked()
            else:
                for entry in self._queue:
                    self._drop(entry)
                self._queue.clear()
                self._setup_validators.clear()
                self._condition.notify_all()
                self._cancel_active_locked()

    def close(self):
        with self._condition:
            self._closed = True
            for entry in self._queue:
                self._drop(entry)
            self._queue.clear()
            self._setup_validators.clear()
            self._condition.notify_all()
            self._warming.set()
            self._component_cancel.set()
            self._cancel_active_locked()
            self._active_entry = None
            piper = self._piper
            if piper is not None:
                piper.stop()
            self._condition.notify_all()

