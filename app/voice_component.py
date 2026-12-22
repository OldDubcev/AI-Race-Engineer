"""Versioned Windows Ruslan sidecar, independently provisioned by ARE.

The release descriptor is in the authenticated app version.json. Never trust
remote ZIP metadata, execute from staging, or relax Launcher update limits.
All disk hashing, HTTP and extraction run outside the UI/telemetry threads.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tempfile
import time
import urllib.request
import zipfile

COMPONENT = "ruslan"
COMPONENT_VERSION = "1.0.0"
EXE = "ARE-Piper.exe"
MODEL = "ru_RU-ruslan-medium.onnx"
REQUIRED = {EXE, MODEL, MODEL + ".json", "MODEL_CARD", "source/RUSLAN-NOTICE.txt"}
MAX_ARCHIVE = 512 * 1024**2
MAX_UNPACKED = 1024**3
MAX_FILES = 4096
MAX_DESCRIPTOR = 2 * 1024**2
CHUNK = 1024**2
_SHA = re.compile(r"[a-f0-9]{64}\Z")
_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+\Z")
_RESERVED = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$", *("COM"+str(i) for i in range(1,10)), *("LPT"+str(i) for i in range(1,10))}

class ComponentError(RuntimeError):
    pass


def safe_name(name):
    if not isinstance(name, str) or not 1 <= len(name) <= 220 or not name.isascii():
        return False
    p = PurePosixPath(name)
    return (bool(p.parts) and not p.is_absolute() and p.as_posix() == name and all(
        # Printable ASCII Windows names, including eSpeak's legitimate "!v".
        # Exclude reserved Win32 characters, path separators and DOS devices.
        all(32 <= ord(ch) <= 126 and ch not in '<>:"\\|?*' for ch in part)
        and part not in (".", "..") and not part.startswith(" ")
        and not part.endswith((".", " ")) and part.split(".")[0].rstrip(" ").upper() not in _RESERVED
        for part in p.parts))


def archive_name(version):
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise ComponentError("Invalid voice component version")
    return f"ARE-Voice-Ruslan-v{version}-Windows-x64.zip"


def descriptor(value):
    if not isinstance(value, dict) or set(value) != {"schema", "component", "version", "release_tag", "archive_sha256", "archive_size", "files"}:
        raise ComponentError("Invalid voice descriptor")
    if type(value["schema"]) is not int or value["schema"] != 1 or value["component"] != COMPONENT:
        raise ComponentError("Unsupported voice component")
    archive_name(value["version"])
    if not isinstance(value["release_tag"], str) or not re.fullmatch(r"v0\.9\.\d+", value["release_tag"]):
        raise ComponentError("Invalid release tag")
    if not isinstance(value["archive_sha256"], str) or not _SHA.fullmatch(value["archive_sha256"]):
        raise ComponentError("Invalid voice digest")
    if type(value["archive_size"]) is not int or not 0 < value["archive_size"] <= MAX_ARCHIVE:
        raise ComponentError("Invalid voice archive size")
    files = value["files"]
    if not isinstance(files, dict) or not REQUIRED <= set(files) or not 1 <= len(files) <= MAX_FILES:
        raise ComponentError("Missing or excessive voice files")
    seen = set()
    dirs = {}
    total = 0
    for name, info in files.items():
        if not safe_name(name) or name.casefold() in seen or not isinstance(info, dict) or set(info) != {"size", "sha256"}:
            raise ComponentError("Invalid voice member")
        seen.add(name.casefold())
        for parent in PurePosixPath(name).parents:
            if str(parent) == ".":
                continue
            old = dirs.setdefault(str(parent).casefold(), str(parent))
            if old != str(parent):
                raise ComponentError("Case collision in voice directory")
        if type(info["size"]) is not int or not 0 <= info["size"] <= MAX_UNPACKED or not isinstance(info["sha256"], str) or not _SHA.fullmatch(info["sha256"]):
            raise ComponentError("Invalid voice member digest/size")
        total += info["size"]
    if total > MAX_UNPACKED or seen.intersection(dirs):
        raise ComponentError("Invalid voice component size/layout")
    return value


def _cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise ComponentError("Voice installation cancelled")


def _linked(path):
    st = path.lstat()
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def _safe_dir(path):
    # Reject reparse points (including Windows junctions), not merely symlinks.
    for p in (path, *path.parents):
        if p.exists() or p.is_symlink():
            if _linked(p) or not p.is_dir():
                raise ComponentError("Unsafe voice directory")


def _hash(path, cancel=None):
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            _cancel(cancel)
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def verify_tree(pack, spec, cancel=None):
    """Verify every file including DLLs; refuse extra files, links and junctions."""
    pack = Path(pack)
    _safe_dir(pack)
    if not pack.is_dir():
        raise ComponentError("Voice component is not installed")
    files = spec["files"]
    seen = set()
    def walk_error(exc):
        raise ComponentError("Cannot verify voice directory") from exc
    for parent, directories, names in os.walk(pack, followlinks=False, onerror=walk_error):
        _cancel(cancel)
        for name in directories:
            if _linked(Path(parent)/name):
                raise ComponentError("Linked voice directory")
        for name in names:
            path = Path(parent)/name
            rel = path.relative_to(pack).as_posix()
            info = files.get(rel)
            if (info is None or rel in seen or _linked(path) or not path.is_file()
                    or path.stat().st_size != info["size"] or _hash(path, cancel) != info["sha256"]):
                raise ComponentError("Voice component integrity check failed")
            seen.add(rel)
    if seen != set(files):
        raise ComponentError("Incomplete voice component")
    return str(pack/EXE), str(pack/MODEL)


def _url(spec):
    return ("https://github.com/OldDubcev/AI-Race-Engineer/releases/download/"
            + spec["release_tag"] + "/" + archive_name(spec["version"]))


class _HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # GitHub release downloads redirect to their asset CDN. Never follow
        # plaintext, file://, or unrelated destinations.
        from urllib.parse import urlsplit
        p = urlsplit(newurl)
        if p.scheme != "https" or p.hostname not in {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"} or p.username or p.password or p.port not in (None, 443):
            raise ComponentError("Unexpected voice download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _download(spec, dest, cancel, progress):
    req = urllib.request.Request(_url(spec), headers={"User-Agent": "AI-Race-Engineer/voice-component"})
    opener = urllib.request.build_opener(_HTTPSRedirect())
    with opener.open(req, timeout=15) as response, dest.open("xb") as out:
        length = response.headers.get("Content-Length")
        if length is not None and int(length) != spec["archive_size"]:
            raise ComponentError("Voice archive length mismatch")
        done = 0
        deadline = time.monotonic() + 600
        while True:
            _cancel(cancel)
            if time.monotonic() > deadline:
                raise ComponentError("Voice download timed out")
            data = response.read(CHUNK)
            if not data:
                break
            done += len(data)
            if done > spec["archive_size"]:
                raise ComponentError("Voice download exceeds declared size")
            out.write(data)
            progress(done, spec["archive_size"])


def _extract(archive, dest, spec, cancel):
    if archive.stat().st_size != spec["archive_size"] or _hash(archive, cancel) != spec["archive_sha256"]:
        raise ComponentError("Voice archive integrity check failed")
    files = spec["files"]
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        if len(infos) != len(files) or {i.filename for i in infos} != set(files):
            raise ComponentError("Unexpected voice archive members")
        for i in infos:
            _cancel(cancel)
            info = files[i.filename]
            mode = (i.external_attr >> 16) & 0xffff
            if (not safe_name(i.filename) or i.is_dir() or stat.S_IFMT(mode) not in (0, stat.S_IFREG)
                    or i.flag_bits & 1 or i.file_size != info["size"]):
                raise ComponentError("Unsafe voice archive member")
            target = dest.joinpath(*PurePosixPath(i.filename).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            remaining = info["size"]
            h = hashlib.sha256()
            with z.open(i) as src, target.open("xb") as out:
                while True:
                    _cancel(cancel)
                    data = src.read(CHUNK)
                    if not data:
                        break
                    remaining -= len(data)
                    if remaining < 0:
                        raise ComponentError("Voice member exceeds declared size")
                    h.update(data)
                    out.write(data)
            if remaining or h.hexdigest() != info["sha256"]:
                raise ComponentError("Voice member integrity check failed")


def install(spec, cache, *, bundled=None, archive=None, cancel=None, progress=lambda *_: None, fetch=_download):
    """Find verified portable/cache pack, or stage and atomically install it.

    Cache is content-addressed. A damaged installed copy is never executed;
    it is moved aside before repair. Concurrent installers may race only to
    publish the same verified bytes, never execute a partial directory.
    """
    spec = descriptor(spec)
    _cancel(cancel)
    if bundled is not None and Path(bundled).is_dir():
        try:
            return verify_tree(Path(bundled), spec, cancel)
        except (ComponentError, OSError):
            _cancel(cancel)
    cache = Path(cache)
    _safe_dir(cache)
    cache.mkdir(parents=True, exist_ok=True)
    _safe_dir(cache)
    target = cache / (COMPONENT + "-" + spec["version"] + "-" + spec["archive_sha256"])
    try:
        return verify_tree(target, spec, cancel)
    except (ComponentError, OSError):
        _cancel(cancel)
    # A private stage in the same filesystem enables atomic rename.
    with tempfile.TemporaryDirectory(prefix=".voice-stage-", dir=cache, ignore_cleanup_errors=True) as tmp:
        stage = Path(tmp)
        payload = stage / "component.zip"
        if archive is None:
            fetch(spec, payload, cancel, progress)
        else:
            # CI/offline install only; the same pinned bytes are verified.
            payload = Path(archive)
        _cancel(cancel)
        pack = stage / "pack"
        pack.mkdir()
        _extract(payload, pack, spec, cancel)
        verify_tree(pack, spec, cancel)
        _cancel(cancel)
        if target.exists() or target.is_symlink():
            try:
                return verify_tree(target, spec, cancel)
            except (ComponentError, OSError):
                _cancel(cancel)
                if _linked(target) or not target.is_dir():
                    raise ComponentError("Unsafe installed voice component")
                # Move to private temporary directory; never follow links or
                # overwrite a different component version. Cleanup best effort.
                try:
                    target.rename(stage / "damaged")
                except FileNotFoundError:
                    pass
        try:
            pack.rename(target)
        except OSError:
            # Another process may have published the same pack first.
            if not target.is_dir():
                raise
        return verify_tree(target, spec, cancel)


def runtime_locations():
    """Hosted app uses its own version root, not the frozen Launcher EXE."""
    source = Path(__file__).resolve().parent
    hosted = source.parent.name == "versions" and (source/"manifest.json").is_file()
    root = source if hosted else Path(getattr(sys, "_MEIPASS", source))
    portable = None if hosted else (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else source) / "voice" / "ARE-Piper"
    return root, portable


def runtime_descriptor():
    root, bundled = runtime_locations()
    version = root / "version.json"
    if not version.is_file():
        return None, bundled
    if version.stat().st_size > MAX_DESCRIPTOR:
        raise ComponentError("Voice descriptor exceeds size limit")
    metadata = json.loads(version.read_text("utf-8"))
    value = metadata.get("voice_component")
    return (descriptor(value) if value is not None else None), bundled


def default_cache():
    return (_runtime_base or Path(os.environ.get("LOCALAPPDATA", str(Path.home())))) / "AI Race Engineer" / "VoiceEngine" / "components"

# Only the normal production bootstrap enables HTTP provisioning. Probes,
# replay QA, previews and simulated telemetry never initiate a download.
_runtime_enabled = False
_runtime_base = None


def enable_runtime(localappdata):
    global _runtime_enabled, _runtime_base
    _runtime_base = Path(localappdata)
    _runtime_enabled = True


def runtime_enabled():
    return _runtime_enabled


def provision(cancel, progress, *, offline=False):
    spec, bundled = runtime_descriptor()
    if spec is None:
        raise ComponentError("No authenticated voice component descriptor")
    def no_network(*_):
        raise ComponentError("Voice component not available offline")
    return install(spec, default_cache(), bundled=bundled, cancel=cancel,
                   progress=progress, fetch=no_network if offline else _download)

