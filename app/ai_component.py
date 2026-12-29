"""ARE AI Engine: pinned, app-owned Windows runtime and local Qwen3 model.

Only normal production bootstrap enables provisioning. No system installer,
PATH edits, remote inference, global Ollama service, or execution from staging.
The immutable upstream archive is kept as an integrity anchor for the runtime.
"""
from contextlib import contextmanager
import hashlib
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
from threading import Event, Lock
import time
import urllib.request
import urllib.error
from urllib.parse import urlsplit
import zipfile

from voice_component import safe_name, _safe_dir, _linked

VERSION = "1.0.0"
RUNTIME_VERSION = "0.40.25"
RUNTIME_URL = "https://github.com/ollama/ollama/releases/download/v0.40.25/ollama-windows-amd64.zip"
RUNTIME_SHA = "200af8fb0c11526e1f35fff6302edd18908e571da77d30a228eeed49a73b0ec1"
# Same exact model as the previously accepted optional tag, not a floating model.
MODEL_NAME = "qwen3:4b-instruct"
MODEL_SHA = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
MODEL_MANIFEST = "{\"schemaVersion\":2,\"mediaType\":\"application/vnd.docker.distribution.manifest.v2+json\",\"config\":{\"mediaType\":\"application/vnd.docker.container.image.v1+json\",\"digest\":\"sha256:b72accf9724e93698c57cbd3b1af2d3341b3d05ec2089d86d273d97964853cd2\",\"size\":487},\"layers\":[{\"mediaType\":\"application/vnd.ollama.image.model\",\"digest\":\"sha256:85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9\",\"size\":2497280480},{\"mediaType\":\"application/vnd.ollama.image.template\",\"digest\":\"sha256:eade0a07cac7712787bbce23d12f9306adb4781d873d1df6e16f7840fa37afec\",\"size\":1379},{\"mediaType\":\"application/vnd.ollama.image.license\",\"digest\":\"sha256:d18a5cc71b84bc4af394a31116bd3932b42241de70c77d2b76d69a314ec8aa12\",\"size\":11338},{\"mediaType\":\"application/vnd.ollama.image.params\",\"digest\":\"sha256:0914c7781e001948488d937994217538375b4fd8c1466c5e7a625221abd3ea7a\",\"size\":119}]}".encode("ascii")
REGISTRY = "https://registry.ollama.ai/v2/library/qwen3/blobs/"
MAX_ARCHIVE = 2 * 1024**3
MAX_EXPANDED = 8 * 1024**3
MAX_FILES = 4096
CHUNK = 1024**2
SHA_RE = re.compile(r"[a-f0-9]{64}\Z")
_runtime_base = None


class AIComponentError(RuntimeError):
    def __init__(self, status):
        super().__init__(status)
        self.status = status


def enable_runtime(base):
    global _runtime_base
    _runtime_base = Path(base)


def runtime_enabled():
    return _runtime_base is not None and sys.platform == "win32"


def default_cache():
    if _runtime_base is None:
        raise AIComponentError("disabled")
    return _runtime_base / "AI Race Engineer" / "AIEngine"


def default_enabled(cache):
    path=Path(cache)/"disabled"
    try:
        return not path.exists()
    except OSError:
        return False


def check_cancel(cancel):
    if cancel.is_set():
        raise AIComponentError("cancelled")


def _mkdir(path):
    _safe_dir(path)
    path.mkdir(parents=True, exist_ok=True)
    _safe_dir(path)


def _regular(path):
    return path.is_file() and not _linked(path)


def _hash(path, cancel):
    digest = hashlib.sha256()
    if not _regular(path):
        raise AIComponentError("integrity_error")
    with path.open("rb") as stream:
        while True:
            check_cancel(cancel)
            data = stream.read(CHUNK)
            if not data:
                return digest.hexdigest()
            digest.update(data)


def _valid(path, digest, cancel, *, size=None, maximum=MAX_EXPANDED):
    return (_regular(path) and 0 < path.stat().st_size <= maximum
            and (size is None or path.stat().st_size == size)
            and _hash(path, cancel) == digest)


def _remove_file(path):
    if path.exists() or path.is_symlink():
        if not _regular(path):
            raise AIComponentError("integrity_error")
        path.unlink()


def _space(path, required):
    if shutil.disk_usage(path).free < required + 128 * CHUNK:
        raise AIComponentError("disk_space")


def _approved_url(url):
    p = urlsplit(url)
    host = p.hostname or ""
    return (p.scheme == "https" and p.port in (None, 443)
            and not p.username and not p.password
            and (host in {"github.com", "release-assets.githubusercontent.com",
                          "objects.githubusercontent.com", "registry.ollama.ai",
                          "registry.ollama.com", "storage.googleapis.com"}
                 or host.endswith(".r2.cloudflarestorage.com")
                 or host.endswith(".ollama.ai") or host.endswith(".ollama.com")))


class _Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _approved_url(newurl):
            raise AIComponentError("download_error")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, target, digest, cancel, progress, *, size=None, maximum=MAX_ARCHIVE,
             opener=None):
    """Resume only a valid HTTP byte range, then require the complete SHA-256.

    No partial file is ever executed/used as a model. Cached files are hashed
    again before use. Interrupted downloads keep only app-owned .part files.
    """
    target = Path(target)
    _mkdir(target.parent)
    if not _approved_url(url) or not SHA_RE.fullmatch(digest):
        raise AIComponentError("integrity_error")
    if _valid(target, digest, cancel, size=size, maximum=maximum):
        progress(target.stat().st_size, target.stat().st_size)
        return target
    _remove_file(target)
    part = target.with_name(target.name + ".part")
    if part.exists() or part.is_symlink():
        if not _regular(part):
            raise AIComponentError("integrity_error")
        if part.stat().st_size > maximum or (size is not None and part.stat().st_size > size):
            _remove_file(part)
    offset = part.stat().st_size if part.is_file() else 0
    if offset and _valid(part, digest, cancel, size=size, maximum=maximum):
        part.replace(target)
        progress(offset, offset)
        return target
    if offset == maximum or (size is not None and offset == size):
        _remove_file(part)
        offset = 0
    _space(target.parent, max(0, (size if size is not None else maximum)-offset))
    headers = {"User-Agent": "AI-Race-Engineer/AIEngine-" + VERSION,
               "Accept-Encoding": "identity"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    request = urllib.request.Request(url, headers=headers)
    opener = opener or urllib.request.build_opener(_Redirect())
    deadline = time.monotonic() + 3 * 3600
    try:
        with opener.open(request, timeout=15) as response:
            if not _approved_url(response.geturl()) or response.headers.get("Content-Encoding", "identity") != "identity":
                raise AIComponentError("download_error")
            code = response.status
            if code == 206 and offset:
                match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",
                                     response.headers.get("Content-Range", ""))
                if not match:
                    raise AIComponentError("download_error")
                start, end, total = map(int, match.groups())
                if start != offset or end != total - 1 or total > maximum or (size is not None and total != size):
                    raise AIComponentError("download_error")
            elif code == 200:
                offset = 0
                total = int(response.headers["Content-Length"]) if response.headers.get("Content-Length") else size
            else:
                raise AIComponentError("download_error")
            if total is not None and (not 0 < total <= maximum or (size is not None and total != size)):
                raise AIComponentError("download_error")
            count = offset
            progress(count, total)
            with part.open("ab" if offset else "wb") as output:
                while True:
                    check_cancel(cancel)
                    if time.monotonic() > deadline:
                        raise AIComponentError("download_error")
                    data = response.read(CHUNK)
                    if not data:
                        break
                    count += len(data)
                    if count > maximum or (total is not None and count > total):
                        raise AIComponentError("integrity_error")
                    output.write(data)
                    progress(count, total)
            if total is not None and count != total:
                raise AIComponentError("download_error")
    except urllib.error.HTTPError as exc:
        # A stale/complete corrupt fragment may receive an unsatisfiable range.
        # Retry from zero on the next automatic attempt, never append blindly.
        if exc.code==416 and offset:
            _remove_file(part)
        raise AIComponentError("download_error") from exc
    except (OSError, ValueError) as exc:
        raise AIComponentError("download_error") from exc
    if not _valid(part, digest, cancel, size=size, maximum=maximum):
        _remove_file(part)
        raise AIComponentError("integrity_error")
    check_cancel(cancel)
    part.replace(target)
    return target


@contextmanager
def _cache_lock(root):
    _mkdir(root)
    path = root / ".install.lock"
    if (path.exists() or path.is_symlink()) and not _regular(path):
        raise AIComponentError("integrity_error")
    with path.open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise AIComponentError("busy") from exc
        try:
            yield
        finally:
            lock.seek(0)
            if sys.platform == "win32":
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock, fcntl.LOCK_UN)


def _members(z):
    files, directories, names = {}, {}, {}
    total = 0
    infos = z.infolist()
    if not 0 < len(infos) <= MAX_FILES:
        raise AIComponentError("integrity_error")
    for info in infos:
        name = info.filename.rstrip("/") if info.is_dir() else info.filename
        mode = stat.S_IFMT(info.external_attr >> 16)
        # Reparse (junction) attribute also forbidden for Windows archives.
        if (not safe_name(name) or info.flag_bits & 1
                or info.external_attr & 0x400
                or mode not in (0, stat.S_IFDIR if info.is_dir() else stat.S_IFREG)
                or name.casefold() in names):
            raise AIComponentError("integrity_error")
        names[name.casefold()] = name
        for parent in PurePosixPath(name).parents:
            if str(parent) == ".":
                continue
            value = str(parent)
            if directories.setdefault(value.casefold(), value) != value:
                raise AIComponentError("integrity_error")
        if info.is_dir():
            if directories.setdefault(name.casefold(), name) != name:
                raise AIComponentError("integrity_error")
        else:
            files[name] = info
            total += info.file_size
    if (total > MAX_EXPANDED or not files or
            {name.casefold() for name in files}.intersection(directories)
            or "ollama.exe" not in files):
        raise AIComponentError("integrity_error")
    return files, total


def _runtime_tree_matches(root, files, z, cancel, progress):
    _safe_dir(root)
    if not root.is_dir():
        return False
    seen = set()
    done = 0
    total = sum(info.file_size for info in files.values())
    for directory, dirs, names in os.walk(root, followlinks=False):
        check_cancel(cancel)
        if any(_linked(Path(directory)/d) for d in dirs):
            raise AIComponentError("integrity_error")
        for name in names:
            path = Path(directory)/name
            rel = path.relative_to(root).as_posix()
            if rel not in files or not _regular(path) or path.stat().st_size != files[rel].file_size:
                return False
            # Compare to the cryptographically anchored upstream zip, not an
            # unauthenticated local receipt. No altered DLL may be loaded.
            with z.open(files[rel]) as original, path.open("rb") as installed:
                while True:
                    check_cancel(cancel)
                    data = original.read(CHUNK)
                    if data != installed.read(CHUNK):
                        return False
                    if not data:
                        break
                    done += len(data)
                    progress(done, total)
            seen.add(rel)
    return seen == set(files)


def install_runtime(cache, cancel, notify, *, fetch=download,
                    url=RUNTIME_URL, digest=RUNTIME_SHA):
    """Stage verified runtime files atomically; never install system-wide."""
    root = Path(cache)/("ollama-"+RUNTIME_VERSION+"-"+digest)
    _mkdir(root)
    archive = root/"upstream.zip"
    notify("verify_runtime", 0, None)
    fetch(url, archive, digest, cancel, lambda a,b: notify("download_runtime",a,b),
          maximum=MAX_ARCHIVE)
    # Custom/offline test fetchers are also required to supply exact bytes.
    if fetch is not download and not _valid(archive, digest, cancel, maximum=MAX_ARCHIVE):
        raise AIComponentError("integrity_error")
    target = root/"runtime"
    try:
        with zipfile.ZipFile(archive) as z:
            files, total = _members(z)
            notify("verify_runtime", 0, total)
            if _runtime_tree_matches(target,files,z,cancel,
                                     lambda a,b: notify("verify_runtime",a,b)):
                return target/"ollama.exe"
            _space(root,total)
            with tempfile.TemporaryDirectory(prefix=".stage-",dir=root) as tmp:
                stage = Path(tmp)/"runtime"
                stage.mkdir()
                done = 0
                for name, info in files.items():
                    check_cancel(cancel)
                    dest=stage.joinpath(*PurePosixPath(name).parts)
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    count=0
                    with z.open(info) as source, dest.open("xb") as out:
                        while True:
                            check_cancel(cancel)
                            data=source.read(CHUNK)
                            if not data:
                                break
                            count+=len(data)
                            if count>info.file_size:
                                raise AIComponentError("integrity_error")
                            out.write(data)
                            done+=len(data)
                            notify("extract_runtime",done,total)
                    if count!=info.file_size:
                        raise AIComponentError("integrity_error")
                check_cancel(cancel)
                if target.exists() or target.is_symlink():
                    if _linked(target) or not target.is_dir():
                        raise AIComponentError("integrity_error")
                    target.rename(Path(tmp)/"damaged")
                stage.rename(target)
    except zipfile.BadZipFile as exc:
        raise AIComponentError("integrity_error") from exc
    return target/"ollama.exe"


def install_model(cache, cancel, notify, *, fetch=download,
                  manifest=MODEL_MANIFEST, digest=MODEL_SHA):
    """Install only the pinned OCI content. No floating tag pull or code execution."""
    if hashlib.sha256(manifest).hexdigest() != digest:
        raise AIComponentError("integrity_error")
    spec=json.loads(manifest)
    layers=[spec["config"],*spec["layers"]]
    if spec["schemaVersion"]!=2 or len(layers)>16:
        raise AIComponentError("integrity_error")
    root=Path(cache)/("model-"+digest)
    blobs=root/"blobs"
    _mkdir(blobs)
    total=sum(x["size"] for x in layers)
    if total>3_000_000_000:
        raise AIComponentError("integrity_error")
    done=0
    for item in layers:
        blob_digest=item["digest"].removeprefix("sha256:")
        size=item["size"]
        if not SHA_RE.fullmatch(blob_digest) or type(size) is not int or not 0<size<=3_000_000_000:
            raise AIComponentError("integrity_error")
        path=blobs/("sha256-"+blob_digest)
        notify("verify_model",done,total)
        fetch(REGISTRY+"sha256:"+blob_digest,path,blob_digest,cancel,
              lambda a,b: notify("download_model",done+a,total),size=size,maximum=size)
        if fetch is not download and not _valid(path,blob_digest,cancel,size=size,maximum=size):
            raise AIComponentError("integrity_error")
        done+=size
    check_cancel(cancel)
    target=root/"manifests"/"registry.ollama.ai"/"library"/"qwen3"/"4b-instruct"
    _mkdir(target.parent)
    if target.exists() or target.is_symlink():
        if not _regular(target):
            raise AIComponentError("integrity_error")
        if target.stat().st_size==len(manifest) and target.read_bytes()==manifest:
            return root
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(manifest)
    try:
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    return root


def provision(cache,cancel,notify):
    cache=Path(cache)
    with _cache_lock(cache):
        exe=install_runtime(cache,cancel,notify)
        models=install_model(cache,cancel,notify)
    return exe,models


def free_port():
    # A private loopback port avoids attaching to a user's Ollama installation.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        return sock.getsockname()[1]


def runtime_environment(models, port, home):
    # No inherited Ollama settings may enable a cloud or externally bound server.
    env={k:v for k,v in os.environ.items() if not k.upper().startswith("OLLAMA_")}
    env.update(OLLAMA_HOST=f"127.0.0.1:{port}",OLLAMA_MODELS=str(models),
               OLLAMA_NO_CLOUD="1",OLLAMA_NUM_PARALLEL="1",OLLAMA_MAX_LOADED_MODELS="1",
               OLLAMA_CONTEXT_LENGTH="2048",OLLAMA_KEEP_ALIVE="5m",
               OLLAMA_NOPRUNE="1",OLLAMA_NOHISTORY="1",
               HOME=str(home),USERPROFILE=str(home),APPDATA=str(home),LOCALAPPDATA=str(home))
    return env


class _WindowsJob:
    """Kill only the owned process tree, including GPU runner, on close."""
    def __init__(self, process):
        import ctypes as c
        from ctypes import wintypes as w
        class Basic(c.Structure):
            _fields_=[("PerProcessUserTimeLimit",c.c_int64),("PerJobUserTimeLimit",c.c_int64),
                ("LimitFlags",w.DWORD),("MinimumWorkingSetSize",c.c_size_t),
                ("MaximumWorkingSetSize",c.c_size_t),("ActiveProcessLimit",w.DWORD),
                ("Affinity",c.c_size_t),("PriorityClass",w.DWORD),("SchedulingClass",w.DWORD)]
        class IO(c.Structure):
            _fields_=[(k,c.c_uint64) for k in
                ("ReadOperationCount","WriteOperationCount","OtherOperationCount",
                 "ReadTransferCount","WriteTransferCount","OtherTransferCount")]
        class Extended(c.Structure):
            _fields_=[("BasicLimitInformation",Basic),("IoInfo",IO),
                      ("ProcessMemoryLimit",c.c_size_t),("JobMemoryLimit",c.c_size_t),
                      ("PeakProcessMemoryUsed",c.c_size_t),("PeakJobMemoryUsed",c.c_size_t)]
        api=c.WinDLL("kernel32",use_last_error=True)
        api.CreateJobObjectW.argtypes=[c.c_void_p,w.LPCWSTR]
        api.CreateJobObjectW.restype=w.HANDLE
        api.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
        api.SetInformationJobObject.restype=w.BOOL
        api.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
        api.AssignProcessToJobObject.restype=w.BOOL
        api.CloseHandle.argtypes=[w.HANDLE]
        api.CloseHandle.restype=w.BOOL
        self.handle=api.CreateJobObjectW(None,None)
        self.api=api
        if not self.handle:
            raise OSError(c.get_last_error(),"Cannot create private AI job")
        info=Extended()
        info.BasicLimitInformation.LimitFlags=0x2000
        if (not api.SetInformationJobObject(self.handle,9,c.byref(info),c.sizeof(info))
                or not api.AssignProcessToJobObject(self.handle,w.HANDLE(int(process._handle)))):
            self.close()
            raise OSError(c.get_last_error(),"Cannot isolate private AI process tree")

    def close(self):
        if self.handle:
            self.api.CloseHandle(self.handle)
            self.handle=None


class ManagedBackend:
    """Provision in the existing worker; decision API can only use our process."""
    def __init__(self,cache,*,installer=provision,spawn=subprocess.Popen,
                 job_factory=_WindowsJob,port_factory=free_port):
        self.cache=Path(cache)
        self.installer=installer
        self.spawn=spawn
        self.job_factory=job_factory
        self.port_factory=port_factory
        self._lock=Lock()
        self._cancel=Event()
        self._process=None
        self._job=None
        self._client=None
        self.progress=("checking",0,None)
        self.last_timing=()
        self.last_counts=()

    def _notify(self,stage,done,total):
        self.progress=(stage,done,total)

    def _stop_locked(self):
        self._cancel.set()
        if self._job:
            self._job.close()
        elif self._process and self._process.poll() is None:
            try:
                self._process.terminate()
            except OSError:
                pass
        self._process=self._job=self._client=None

    def set_enabled(self,enabled):
        with self._lock:
            self._stop_locked()
            if enabled:
                self._cancel=Event()
                self.progress=("checking",0,None)
        # An explicit toggle persists across profile/app restarts. Closing
        # the app only cancels the instance, it does not change the preference.
        try:
            _mkdir(self.cache)
            flag=self.cache/"disabled"
            if enabled:
                _remove_file(flag)
            elif not flag.exists():
                with flag.open("xb") as f:
                    f.write(b"1")
        except (OSError,RuntimeError):
            pass

    def close(self):
        with self._lock:
            self._stop_locked()

    def _active_client(self):
        with self._lock:
            client=self._client
            if self._cancel.is_set() or not self._process or self._process.poll() is not None or client is None:
                raise AIComponentError("runtime_error")
            return client

    def _connect(self,cancel):
        from local_engineer_ai import OllamaBackend
        exe,models=self.installer(self.cache,cancel,self._notify)
        check_cancel(cancel)
        home=self.cache/("home-"+VERSION)
        _mkdir(home)
        self._notify("starting",0,None)
        for _ in range(3):
            check_cancel(cancel)
            port=self.port_factory()
            with self._lock:
                check_cancel(cancel)
                if cancel is not self._cancel:
                    raise AIComponentError("cancelled")
                process=self.spawn([str(exe),"serve"],cwd=str(exe.parent),
                    env=runtime_environment(models,port,home),
                    stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),shell=False)
                self._process=process
                try:
                    self._job=self.job_factory(process)
                except BaseException:
                    try:
                        process.terminate()
                    finally:
                        self._process=None
                    raise
            client=OllamaBackend(port=port,digest=MODEL_SHA,warmup_timeout=120.)
            deadline=time.monotonic()+20.
            while time.monotonic()<deadline and process.poll() is None:
                check_cancel(cancel)
                try:
                    version=client._request("/api/version",timeout=1.).get("version")
                    # This endpoint is not used for a decision until the owned
                    # process has started and the exact model is recognized.
                    if version==RUNTIME_VERSION and client.model_status()=="installed":
                        with self._lock:
                            check_cancel(cancel)
                            if self._process is process and process.poll() is None:
                                self._client=client
                                return client
                except (OSError,ValueError,RuntimeError,http.client.HTTPException):
                    pass
                cancel.wait(.25)
            with self._lock:
                if self._process is process:
                    if self._job:
                        self._job.close()
                    self._process=self._job=None
        raise AIComponentError("runtime_error")

    def model_status(self):
        if sys.platform=="win32" and platform.machine().lower() not in ("amd64","x86_64"):
            return "unsupported"
        try:
            status=self._active_client().model_status()
            if status=="installed":
                return status
            with self._lock:
                if not self._cancel.is_set():
                    self._stop_locked()
                    self._cancel=Event()
        except AIComponentError:
            pass
        with self._lock:
            cancel=self._cancel
            if self._client is None or self._process is None or self._process.poll() is not None:
                if self._job:
                    self._job.close()
                self._job=self._process=self._client=None
        try:
            return self._connect(cancel).model_status()
        except AIComponentError as exc:
            return exc.status
        except (OSError, ValueError, RuntimeError, zipfile.BadZipFile,http.client.HTTPException):
            return "runtime_error"

    def decision_status(self):
        # Recheck only the already-owned running server. Never download during
        # a deadline-bound request, even if the runtime has crashed.
        try:
            return self._active_client().model_status()
        except AIComponentError:
            return "runtime_missing"

    def warmup(self):
        self._active_client().warmup()

    def choose(self,decision,*,timeout=None):
        # Never provision in a time-critical decision: only the ready process.
        self.last_timing=()
        self.last_counts=()
        client=self._active_client()
        try:
            return client.choose(decision) if timeout is None else client.choose(decision,timeout=timeout)
        finally:
            self.last_timing=getattr(client,"last_timing",())
            self.last_counts=getattr(client,"last_counts",())

