"""Optional loopback-only decision support for confirmed practice evidence.

No free-text model output enters radio, no remote inference, commands,
tools or game writes. Provisioning belongs to the dedicated AI component. The model evaluates bounded measured lap evidence and selects a grounded
observation plus a permitted next check. All numeric facts and guard decisions remain deterministic.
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
MODEL_DIGEST="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
PORT=11434
MAX_REPLY=65536
MAX_REQUEST=16384
CONTEXT=2048
ANALYSIS_CONTEXT=4096
# Inference is independent of the immediate factual radio path. The longer
# budget is a provisional protective ceiling, not a GPU benchmark. A result
# also needs current owner, generation, setup and decision token. Tune on
# measured target hardware; do not gate immediate factual radio on inference.
WAIT_SECONDS=75.0
REQUEST_TIMEOUT=2.0
DECISION_TIMEOUT=60.0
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


# These are driving checks, not setup changes or diagnoses. The model may
# compose an additional check only for its selected measured observation.
CHECK_TEXT = {
    "repeat_line": "На следующем круге повтори траекторию и скорость входа.",
    "smooth_steering": "На следующем круге проверь плавность руления.",
    "smooth_throttle": "На следующем круге плавнее открывай газ на выходе.",
    "repeat_braking": "Повтори точку торможения и плавно отпускай тормоз.",
    "compare_pace": "Следующие два зачётных круга проедь в одном ритме, сравним разброс.",
    "check_clear_track": "Повтори этот участок без близкой машины, проверим влияние трафика.",
    "observe_wear": "Сохрани стабильный темп на следующей серии, проверим изменение износа.",
    "observe_temperature": "На следующей серии сохрани ритм, сравним температуру этой пары шин.",
    "observe_fuel": "На следующей серии проверим, повторяется ли измеренный расход.",
    "repeat_conditions": "Повтори серию в сопоставимых условиях, прежде чем менять настройки.",
    "none": "",
}


@dataclass(frozen=True)
class Assessment:
    index: int
    check: str


def permitted_checks(code):
    topic=code.removeprefix("driving_").rsplit(":",1)[-1].removeprefix("driving_")
    if topic in ("steering_response","loaded_steering_reversal","vertical_load_change"):
        return ("repeat_line","smooth_steering","check_clear_track","none")
    if topic=="exit_throttle_lift" or topic.startswith("rear_rotation_excess_"):
        return ("smooth_throttle","check_clear_track","none")
    if topic=="brake_reapplication" or topic.startswith("wheel_rotation_drop_"):
        return ("repeat_braking","check_clear_track","none")
    if topic=="pace":
        return ("compare_pace","none")
    if topic=="fuel":
        return ("observe_fuel","none")
    if topic.startswith("tyre_surface_"):
        return ("observe_temperature","none")
    if topic in ("wear","front_wear","rear_wear") or topic.startswith("tyre_wear_"):
        return ("observe_wear","none")
    if topic=="setup_pace" or code.startswith("effect:"):
        return ("repeat_conditions","none")
    return ("none",)


def assessment_schema(choices):
    if not 1<=len(choices)<=6:
        raise ValueError("Assessment requires measured observations")
    checks=sorted({check for c in choices for check in permitted_checks(c["code"])})
    return {"type":"object","properties":{
        "choice":{"type":"integer","enum":list(range(len(choices)))},
        "check":{"type":"string","enum":checks}},
        "required":["choice","check"],"additionalProperties":False}


def parse_assessment(content,choices):
    if not isinstance(content,str) or len(content)>256:
        raise ValueError("Invalid assessment")
    row=json.loads(content)
    if (not isinstance(row,dict) or set(row)!={"choice","check"}
            or type(row["choice"]) is not int or not 0<=row["choice"]<len(choices)
            or row["check"] not in permitted_checks(choices[row["choice"]]["code"])):
        raise ValueError("Unverified assessment")
    return Assessment(row["choice"],row["check"])


# Versioned engineering reasoning contract. The model links independently
# measured facts, competing hypotheses and a qualified experiment. It cannot
# authorize a new parameter, physical fact, menu range or numerical adjustment.
@dataclass(frozen=True)
class EngineeringAssessment:
    hypothesis_id: str
    status: str
    evidence_ids: tuple
    alternative_id: str
    parameter: str | None
    direction: str | None
    test_id: str


def engineering_schema(hypotheses):
    if not 1<=len(hypotheses)<=4:
        raise ValueError("Bounded engineering context required")
    return {"type":"object","properties":{
        "hypothesis_id":{"type":"string","enum":[h["id"] for h in hypotheses]},
        "status":{"type":"string","enum":["directional_trial","inspect","insufficient"]},
        "evidence_ids":{"type":"array","items":{"type":"string","enum":sorted({e["id"] for h in hypotheses for e in h["evidence"]})},"minItems":2,"maxItems":6,"uniqueItems":True},
        "alternative_id":{"type":"string","enum":sorted({a["id"] for h in hypotheses for a in h["alternatives"]})},
        "parameter":{"type":["string","null"],"enum":[None]+sorted({h["parameter"] for h in hypotheses if h["parameter"] is not None})},
        "direction":{"type":["string","null"],"enum":["increase","decrease",None]},
        "test_id":{"type":"string","enum":sorted({t for h in hypotheses for t in h.get("test_ids",(h["test_id"],))})}},
        "required":["hypothesis_id","status","evidence_ids","alternative_id","parameter","direction","test_id"],
        "additionalProperties":False}


def validate_engineering(row,hypotheses):
    if not isinstance(row,EngineeringAssessment):
        raise ValueError("Engineering assessment required")
    h=next((h for h in hypotheses if h["id"]==row.hypothesis_id),None)
    if h is None or row.status not in ("directional_trial","inspect","insufficient"):
        raise ValueError("Unknown engineering hypothesis")
    if (not isinstance(row.evidence_ids,tuple) or not 2<=len(row.evidence_ids)<=6
            or any(type(v) is not str for v in row.evidence_ids)
            or len(set(row.evidence_ids))!=len(row.evidence_ids)):
        raise ValueError("Missing independent evidence")
    valid={e["id"]:e for e in h["evidence"]}
    if any(v not in valid for v in row.evidence_ids):
        raise ValueError("Cross-hypothesis or invented evidence")
    if row.alternative_id not in {a["id"] for a in h["alternatives"]} or row.test_id not in h.get("test_ids",(h["test_id"],)):
        raise ValueError("Unverified alternative or experiment")
    if row.status=="directional_trial":
        if (not h["directional_allowed"] or row.parameter!=h["parameter"] or row.direction!=h["direction"]
                or row.test_id!=h["test_id"] or len({valid[v]["lap"] for v in row.evidence_ids})<3):
            raise ValueError("Unqualified engineering direction")
    elif row.direction is not None or row.parameter not in (None,h["parameter"]):
        raise ValueError("Non-directional response cannot propose an edit")
    return row


def parse_engineering(content,hypotheses):
    if not isinstance(content,str) or len(content)>4096:
        raise ValueError("Invalid engineering response")
    r=json.loads(content)
    keys={"hypothesis_id","status","evidence_ids","alternative_id","parameter","direction","test_id"}
    if not isinstance(r,dict) or set(r)!=keys or not isinstance(r["evidence_ids"],list):
        raise ValueError("Invalid engineering schema")
    if any(type(r[k]) is not str for k in ("hypothesis_id","status","alternative_id","test_id")):
        raise ValueError("Invalid engineering identifiers")
    if any(r[k] is not None and type(r[k]) is not str for k in ("parameter","direction")):
        raise ValueError("Invalid parameter or direction")
    r["evidence_ids"]=tuple(r["evidence_ids"])
    return validate_engineering(EngineeringAssessment(**r),hypotheses)


ENGINEERING_SYSTEM=(
    "You are the F1 practice engineer, not a radio phrase selector. Analyse the measured "
    "phase, actual setup, conditions, lap-level signals, alternative explanations and previous "
    "test outcome. Compare hypotheses and choose the most useful falsifiable trial for the programme. "
    "Choose directional_trial only if the listed rule permits it, cite at least three distinct laps "
    "from that hypothesis, and give the exact supported parameter and direction. If confounded choose "
    "inspect/insufficient with a null direction. Identify one plausible alternative to check and the "
    "test_id for the primary metric and guard. Do not infer physical units of wire signals or causes "
    "from co-occurrence. No invented facts, numeric settings, free text or instructions. Output only JSON."
)


ANALYSIS_SYSTEM=(
    "You are the F1 practice engineer. Evaluate the measured lap evidence and its limitations. "
    "Prioritize the most useful observation for the current programme and select a next driving "
    "check from that observation's permitted_checks. Missing values mean unknown. Traffic, incomplete "
    "coverage or differing conditions prohibit causal setup claims, not measured timing or resource "
    "observations. Do not invent facts, settings, causes or free text. Return the JSON choice and check."
)


class OllamaBackend:
    """Only a selected loopback port; production always uses its owned server."""
    def __init__(self,*,port=PORT,digest=MODEL_DIGEST,warmup_timeout=8.):
        if type(port) is not int or not 1<=port<=65535 or not re.fullmatch(r"[a-f0-9]{64}",digest):
            raise ValueError("Invalid local model descriptor")
        self.port=port
        self.digest=digest
        self.warmup_timeout=warmup_timeout
        self.last_timing=()
        self.last_counts=()

    def _request(self,path,body=None,*,timeout=REQUEST_TIMEOUT):
        payload=None if body is None else json.dumps(body,ensure_ascii=False,allow_nan=False).encode("utf-8")
        if payload is not None and len(payload)>MAX_REQUEST:
            raise ValueError("Decision payload too large")
        conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=timeout)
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
                if (re.fullmatch(r"[0-9a-f]{64}",digest) and digest==self.digest and type(size) is int
                        and 2_000_000_000<=size<=3_000_000_000):
                    return "installed"
                return "model_mismatch"
            return "model_missing"
        except (OSError,ValueError,TypeError,http.client.HTTPException):
            return "runtime_missing"

    def warmup(self):
        response=self._request("/api/generate",
            {"model":MODEL,"prompt":"","stream":False,"keep_alive":KEEP_ALIVE,
             "options":{"num_ctx":ANALYSIS_CONTEXT}},timeout=self.warmup_timeout)
        if response.get("done") is not True or response.get("model")!=MODEL:
            raise ValueError("Unexpected warmup model")

    def choose(self,decision,*,timeout=DECISION_TIMEOUT):
        self.last_timing=()
        self.last_counts=()
        deep=decision.context.get("analysis_hypotheses",())
        structured="measured_laps" in decision.context
        schema=engineering_schema(deep) if deep else assessment_schema(decision.choices) if structured else decision_schema(len(decision.choices))
        choices=tuple(dict(c,permitted_checks=permitted_checks(c["code"])) for c in decision.choices) if structured else decision.choices
        # Only a fixed set of trusted, bounded domain fields is supplied;
        # token/profile/session identifiers are never included.
        # Deep reasoning receives facts/hypotheses, not ready radio phrases.
        payload={"programme":decision.context} if deep else {"programme":decision.context,"choices":choices,
                           "response_schema":schema}
        prompt=json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(",",":"))
        body={"model":MODEL,"messages":[{"role":"system","content":ENGINEERING_SYSTEM if deep else ANALYSIS_SYSTEM if structured else SYSTEM},
                                      {"role":"user","content":prompt}],
              "stream":False,"think":False,"format":schema,
              "options":{"num_ctx":ANALYSIS_CONTEXT if structured else CONTEXT,"num_predict":256 if deep else 64 if structured else 24,"temperature":0},
              "keep_alive":KEEP_ALIVE}
        result=self._request("/api/chat",body,timeout=timeout)
        # Optional runtime-reported data, not synthetic timing or GPU proof.
        # Ollama duration fields are nanoseconds. Missing/invalid fields are
        # omitted rather than presented as zero; keep only bounded numbers.
        self.last_timing=tuple((label,round(result[key]/1_000_000)) for key,label in (
            ("load_duration","загрузка"),("prompt_eval_duration","контекст"),
            ("eval_duration","генерация"),("total_duration","всего")) if type(result.get(key)) is int
            and 0<=result[key]<=600_000_000_000)
        self.last_counts=tuple((label,result[key]) for key,label in (("prompt_eval_count","вход"),("eval_count","выход"))
                               if type(result.get(key)) is int and 0<=result[key]<=100000)
        if (result.get("done") is not True or result.get("model")!=MODEL
                or result.get("done_reason") not in (None,"stop")):
            raise ValueError("Incomplete or unexpected model response")
        message=result.get("message")
        if not isinstance(message,dict) or message.get("role")!="assistant" or message.get("tool_calls"):
            raise ValueError("Unexpected model message")
        if deep:
            return parse_engineering(message.get("content"),deep)
        return (parse_assessment(message.get("content"),decision.choices) if structured
                else parse_choice(message.get("content"),len(decision.choices)))


@dataclass(frozen=True)
class Selection:
    index: int=0
    assisted: bool=False
    pending: bool=False
    check: str="none"
    analysis: EngineeringAssessment | None=None


class LocalDecisionWorker:
    """At most one pending decision, no inference on UDP/Tk/voice threads.

    A deadline discards enrichment; the baseline is always independent.
    A late answer cannot change a published message. Disconnection invalidates the epoch.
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
        self._last_timing=()
        self._last_counts=()
        self._requests=0
        self._assisted=0
        self._timeouts=0
        self._rejected=0
        self._cancelled=0
        self._runtime_errors=0
        self._last_topic=None
        self._thread=Thread(target=self._loop,name="ARE-local-AI",daemon=True)
        self._thread.start()

    @property
    def status(self):
        with self._cv:
            status=self._status
            if status=="checking" and self._enabled:
                progress=getattr(self.backend,"progress",None)
                if progress is not None:
                    stage,done,total=progress
                    status=stage
                    if type(total) is int and total>0:
                        status+=f":{max(0,min(100,int(100*done/total)))}"
            return self._enabled,status,self._last_latency_ms

    @property
    def activity(self):
        with self._cv:
            text=f"Локальный ИИ: запросов {self._requests}, принятых ответов {self._assisted}."
            if self._timeouts or self._rejected:
                text+=f" Таймауты: {self._timeouts}, отклонено: {self._rejected}."
            if self._cancelled or self._runtime_errors:
                text+=f" Отозвано: {self._cancelled}, ошибок модели: {self._runtime_errors}."
            if self._selection.pending:
                text+=" Анализ выполняется."
            if self._last_timing:
                text+=" Последний ответ: "+", ".join(f"{k} {v} мс" for k,v in self._last_timing)+"."
            if self._last_counts:
                text+=" Токены: "+", ".join(f"{k} {v}" for k,v in self._last_counts)+"."
            if self._last_topic:
                text+=" Последний запрос: "+self._last_topic+"."
            return text

    def set_enabled(self,enabled):
        with self._cv:
            self._enabled=bool(enabled)
            setter=getattr(self.backend,"set_enabled",None)
            if callable(setter):
                setter(self._enabled)
            self._invalidate_locked()
            self._probe_epoch+=1
            self._probe=self._enabled
            self._status="checking" if self._enabled else "disabled"
            self._last_probe=-float("inf")
            self._last_latency_ms=None
            self._last_timing=()
            self._last_counts=()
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
            if (self._status not in ("loading","checking","integrity_error","unsupported")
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
            if self._stop:
                return False
            if decision.token==self._token:
                return True  # already offered, never resend the same attempt
            # New evidence revokes the previous decision, but a request that
            # never reached the ready queue must not consume the new token.
            self._token=None
            self._work=None
            self._selection=Selection()
            now=self._clock()
            if (not self._enabled or self._owner is None or self._status!="ready"
                    or now-self._last_request<self._cooldown or not decision.choices):
                return False
            self._token=decision.token
            self._last_request=now
            self._deadline=now+self._wait
            self._selection=Selection(pending=True)
            self._work=(self._epoch,decision,self._deadline)
            self._cv.notify()
            return True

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
                    self._cv.wait(timeout=1.)
                    # Initial network failure before the PS5 sends anything
                    # must recover automatically, including in the garage.
                    if (self._enabled and hasattr(self.backend,"progress")
                            and self._status in ("download_error","runtime_error","runtime_missing","busy","disk_space")
                            and self._clock()-self._last_probe>=RETRY_SECONDS):
                        self._probe=True
                        self._status="checking"
                        self._last_probe=self._clock()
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
            failure=None
            sent=False
            try:
                # Recheck exact locally installed model before sending data.
                check=getattr(self.backend,"decision_status",self.backend.model_status)
                if check()!="installed":
                    raise OSError("Local model unavailable")
                with self._cv:
                    if (self._stop or epoch!=self._epoch or decision.token!=self._token
                            or self._clock()>=deadline):
                        continue
                with self._cv:
                    remaining=deadline-self._clock()
                    if (remaining<=0 or self._stop or epoch!=self._epoch
                            or decision.token!=self._token):
                        continue
                    self._requests+=1
                    sent=True
                    self._last_topic={"pace":"темп", "fuel":"топливо", "wear":"шины"}.get(
                        decision.choices[0]["code"].rsplit(":",1)[-1],"аналитическое наблюдение")
                result=self.backend.choose(decision,timeout=min(DECISION_TIMEOUT,remaining))
                deep=decision.context.get("analysis_hypotheses",())
                analysis=None
                if deep:
                    analysis=validate_engineering(result,deep)
                    index,action=0,"none"
                else:
                    index=result.index if isinstance(result,Assessment) else result
                    action=result.check if isinstance(result,Assessment) else "none"
                    if (type(index) is not int or not 0<=index<len(decision.choices)
                            or action not in permitted_checks(decision.choices[index]["code"])):
                        raise ValueError("Choice out of range")
                ok=True
            except TimeoutError:
                ok=False
                index=0
                failure="timeout"
            except (ValueError,TypeError):
                ok=False
                index=0
                failure="rejected"
            except (OSError,RuntimeError,http.client.HTTPException):
                ok=False
                index=0
                failure="runtime"
            now=self._clock()
            with self._cv:
                if epoch!=self._epoch or decision.token!=self._token or self._stop:
                    if sent and not self._stop:
                        self._cancelled+=1
                    continue
                self._last_latency_ms=round((now-start)*1000)
                self._last_timing=tuple(getattr(self.backend,"last_timing",())) if sent else ()
                self._last_counts=tuple(getattr(self.backend,"last_counts",())) if sent else ()
                if self._selection.pending:
                    self._selection=Selection(index,True,False,action,analysis) if ok and now<deadline else Selection()
                    if self._selection.assisted:
                        self._assisted+=1
                if failure=="timeout" or now>=deadline:
                    self._timeouts+=1
                elif failure=="rejected":
                    self._rejected+=1
                if failure=="runtime":
                    self._runtime_errors+=1
                    self._status="runtime_error"
                    self._last_probe=now

    def close(self):
        with self._cv:
            self._stop=True
            self._invalidate_locked()
            self._cv.notify_all()
        # The managed process is ours; terminate its job and cancel downloads.
        closer=getattr(self.backend,"close",None)
        if callable(closer):
            closer()
        self._thread.join(timeout=.15)
