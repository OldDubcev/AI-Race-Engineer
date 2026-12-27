"""Optional loopback-only decision support for confirmed practice evidence.

No free-text model output enters radio, no downloads, remote endpoints,
commands, tools or game writes. The model selects one bounded, permitted
next observation/follow-up; all facts and guard decisions are deterministic.
"""
from dataclasses import dataclass
import http.client
import json
import re
from threading import Condition, Thread
import time

MODEL="qwen3:4b-instruct"
# Ollama's published Q4_K_M manifest ID. Do not silently select another model.
MODEL_DIGEST_PREFIX="0edcdef34593"
PORT=11434
MAX_REPLY=65536
MAX_REQUEST=16384
CONTEXT=2048
WAIT_SECONDS=2.0
COOLDOWN_SECONDS=45.
RETRY_SECONDS=60.
KEEP_ALIVE="5m"

SYSTEM=(
    "You are the local F1 practice engineer's decision helper. Select exactly one"
    " of the already verified choices for the current practice programme."
    " Balance: diagnose repeatable handling; race: tyre life and repeatable pace;"
    " qualifying: clean short-run preparation. Prioritize actionable evidence,"
    " confidence and observed tradeoffs. The first choice is the safe default."
    " Do not invent a setting, event, number, cause or radio text. Do not add"
    " instructions. Return only the JSON object with the permitted choice index."
)


@dataclass(frozen=True)
class Decision:
    token: tuple  # local only, never serialized to the model
    context: dict
    choices: tuple[dict,...]


def decision_schema(n):
    if not 2<=n<=6:
        raise ValueError("Decision requires 2–6 verified alternatives")
    return {"type":"object","properties":{"choice":{"type":"integer","enum":list(range(n))}},
            "required":["choice"],"additionalProperties":False}


def parse_choice(content,n):
    if not isinstance(content,str) or len(content)>256:
        raise ValueError("Invalid choice")
    value=json.loads(content)
    if (not isinstance(value,dict) or set(value)!={"choice"} or
            type(value["choice"]) is not int or not 0<=value["choice"]<n):
        raise ValueError("Unverified choice")
    return value["choice"]


class OllamaBackend:
    """A fixed native Ollama endpoint, no proxies, redirects or cloud fallback."""
    def _request(self,path,body=None,*,timeout=WAIT_SECONDS):
        payload=None if body is None else json.dumps(body,ensure_ascii=False,allow_nan=False).encode("utf-8")
        if payload is not None and len(payload)>MAX_REQUEST:
            raise ValueError("Decision payload too large")
        conn=http.client.HTTPConnection("127.0.0.1",PORT,timeout=timeout)
        try:
            conn.request("GET" if payload is None else "POST",path,body=payload,
                         headers={"Content-Type":"application/json","Accept":"application/json"})
            r=conn.getresponse()
            if r.status!=200:
                raise OSError("Local runtime unavailable")
            data=r.read(MAX_REPLY+1)
            if len(data)>MAX_REPLY:
                raise ValueError("Local response too large")
            value=json.loads(data)
            if not isinstance(value,dict):
                raise ValueError("Invalid local response")
            return value
        finally:
            conn.close()

    def model_status(self):
        try:
            rows=self._request("/api/tags",timeout=1.).get("models",())
            for item in rows:
                if not isinstance(item,dict) or item.get("name")!=MODEL:
                    continue
                digest=str(item.get("digest","")).removeprefix("sha256:")
                size=item.get("size")
                if (re.fullmatch(r"[0-9a-f]{64}",digest) and digest.startswith(MODEL_DIGEST_PREFIX) and type(size) is int
                        and 2_000_000_000<=size<=3_000_000_000):
                    return "installed"
                return "model_mismatch"
            return "model_missing"
        except (OSError,ValueError,TypeError,http.client.HTTPException):
            return "runtime_missing"

    def warmup(self):
        response=self._request("/api/generate",
            {"model":MODEL,"prompt":"","stream":False,"keep_alive":KEEP_ALIVE,
             "options":{"num_ctx":CONTEXT}},timeout=8.)
        if response.get("done") is not True or response.get("model")!=MODEL:
            raise ValueError("Unexpected warmup model")

    def choose(self,decision):
        schema=decision_schema(len(decision.choices))
        # Only a fixed set of trusted, bounded domain fields is supplied;
        # token/profile/session identifiers are never included.
        prompt=json.dumps({"programme":decision.context,"choices":decision.choices,
                           "response_schema":schema},ensure_ascii=False,allow_nan=False)
        body={"model":MODEL,"messages":[{"role":"system","content":SYSTEM},
                                      {"role":"user","content":prompt}],
              "stream":False,"think":False,"format":schema,
              "options":{"num_ctx":CONTEXT,"num_predict":24,"temperature":0},
              "keep_alive":KEEP_ALIVE}
        result=self._request("/api/chat",body)
        if (result.get("done") is not True or result.get("model")!=MODEL
                or result.get("done_reason") not in (None,"stop")):
            raise ValueError("Incomplete or unexpected model response")
        message=result.get("message")
        if not isinstance(message,dict) or message.get("role")!="assistant" or message.get("tool_calls"):
            raise ValueError("Unexpected model message")
        return parse_choice(message.get("content"),len(decision.choices))


@dataclass(frozen=True)
class Selection:
    index: int=0
    assisted: bool=False
    pending: bool=False


class LocalDecisionWorker:
    """At most one pending decision, no inference on UDP/Tk/voice threads.

    A deadline freezes fallback; even a valid late answer cannot change
    an already published message. Disconnection invalidates the epoch.
    """
    def __init__(self,*,backend=None,enabled=True,wait=WAIT_SECONDS,
                 cooldown=COOLDOWN_SECONDS,clock=time.monotonic):
        self.backend=backend or OllamaBackend()
        self._enabled=bool(enabled)
        self._clock=clock
        self._wait=wait
        self._cooldown=cooldown
        self._cv=Condition()
        self._stop=False
        self._epoch=0
        self._owner=None
        # Runtime readiness is independent of the LIVE advice generation.
        # Warm the explicitly installed model as soon as the service starts.
        self._probe=self._enabled
        self._probe_epoch=0
        self._work=None
        self._token=None
        self._deadline=0.
        self._selection=Selection()
        self._last_request=-float("inf")
        self._last_probe=-float("inf")
        self._status="checking" if enabled else "disabled"
        self._last_latency_ms=None
        self._thread=Thread(target=self._loop,name="ARE-local-AI",daemon=True)
        self._thread.start()

    @property
    def status(self):
        with self._cv:
            return self._enabled,self._status,self._last_latency_ms

    def set_enabled(self,enabled):
        with self._cv:
            self._enabled=bool(enabled)
            self._invalidate_locked()
            self._probe_epoch+=1
            self._probe=self._enabled
            self._status="checking" if self._enabled else "disabled"
            self._last_probe=-float("inf")
            self._last_latency_ms=None
            self._cv.notify()

    def _invalidate_locked(self):
        self._epoch+=1
        self._work=None
        self._token=None
        self._selection=Selection()

    def prepare(self,owner):
        """Only schedule local probing/preload; never block the packet worker."""
        with self._cv:
            if self._stop:
                return
            changed=owner!=self._owner
            if changed:
                self._invalidate_locked()
                self._owner=owner
            if not self._enabled or owner is None:
                return
            now=self._clock()
            # Native rewinds invalidate decisions, never cancel a model
            # preload. Retry unavailable runtimes while collecting, before
            # the first analytical finding; refresh the five-minute lease.
            if (self._status not in ("loading","checking")
                    and now-self._last_probe>=(180. if self._status=="ready" else RETRY_SECONDS)):
                self._probe=True
                self._status="checking"
                self._last_probe=now
                self._cv.notify()

    def cancel_decision(self):
        with self._cv:
            self._work=None
            self._token=None
            self._selection=Selection()

    def offer(self,decision):
        with self._cv:
            if self._stop or decision.token==self._token:
                return
            self._token=decision.token
            self._work=None
            self._selection=Selection()
            now=self._clock()
            if (not self._enabled or self._owner is None or self._status!="ready"
                    or now-self._last_request<self._cooldown or len(decision.choices)<2):
                return
            self._last_request=now
            self._deadline=now+self._wait
            self._selection=Selection(pending=True)
            self._work=(self._epoch,decision,self._deadline)
            self._cv.notify()

    def resolve(self,token):
        with self._cv:
            if token!=self._token:
                return Selection()
            if self._selection.pending and self._clock()>=self._deadline:
                self._selection=Selection()
            return self._selection

    def _loop(self):
        while True:
            with self._cv:
                while not self._stop and not self._probe and self._work is None:
                    self._cv.wait()
                if self._stop:
                    return
                if self._probe:
                    self._probe=False
                    probe_epoch=self._probe_epoch
                    probe=True
                    task=None
                else:
                    task=self._work
                    self._work=None
                    probe=False
            if probe:
                try:
                    status=self.backend.model_status()
                    if status=="installed":
                        with self._cv:
                            if self._stop or probe_epoch!=self._probe_epoch or not self._enabled:
                                continue
                            self._status="loading"
                        self.backend.warmup()
                        status="ready"
                except (OSError,ValueError,TypeError,RuntimeError,http.client.HTTPException):
                    status="runtime_error"
                with self._cv:
                    if probe_epoch==self._probe_epoch and self._enabled and not self._stop:
                        self._status=status
                        self._last_probe=self._clock()
                continue
            epoch,decision,deadline=task
            start=self._clock()
            if start>=deadline:
                continue
            try:
                # Recheck exact locally installed model before sending data.
                if self.backend.model_status()!="installed":
                    raise ValueError("Local model unavailable")
                with self._cv:
                    if (self._stop or epoch!=self._epoch or decision.token!=self._token
                            or self._clock()>=deadline):
                        continue
                index=self.backend.choose(decision)
                if type(index) is not int or not 0<=index<len(decision.choices):
                    raise ValueError("Choice out of range")
                ok=True
            except (OSError,ValueError,TypeError,RuntimeError,http.client.HTTPException):
                ok=False
                index=0
            now=self._clock()
            with self._cv:
                if epoch!=self._epoch or decision.token!=self._token or self._stop:
                    continue
                self._last_latency_ms=round((now-start)*1000)
                if self._selection.pending:
                    self._selection=Selection(index,True) if ok and now<deadline else Selection()
                if not ok:
                    self._status="runtime_error"
                    self._last_probe=now

    def close(self):
        with self._cv:
            self._stop=True
            self._invalidate_locked()
            self._cv.notify_all()
        # A local runtime may be warming; don't hold app shutdown on it.
        self._thread.join(timeout=.15)
