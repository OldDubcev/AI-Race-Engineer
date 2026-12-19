"""Launcher EXE self-update: signed, bounded, side-by-side download and staging.

This module deliberately does not install or activate anything on import.
Only a future explicit user-confirmed host action may call stage_runtime().
No existing EXE, signed ARE app bundle, Data or archives are overwritten.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import urllib.request
import zipfile

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

REPOSITORY = "OldDubcev/AI-Race-Engineer"
SCHEMA = "ARE-LAUNCHER-BINARY-v1"
DOMAIN = b"ARE-LAUNCHER-BINARY-v1\x00"
MANIFEST_NAME = "launcher-release.json"
RUNTIME_FOLDER = "AI Race Launcher"
EXECUTABLE = "AI Race Launcher.exe"
MAX_MANIFEST = 8192
MAX_ARCHIVE = 100 * 1024 * 1024
MAX_EXPANDED = 700 * 1024 * 1024
MAX_MEMBERS = 16000
VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)\Z")
HASH = re.compile(r"[0-9a-f]{64}\Z")
EXPECTED_FIELDS = frozenset({
    "schema", "product", "tag", "filename", "sha256", "size",
    "key_id", "platform", "notes",
})


class LauncherUpdateError(Exception):
    """A safe, user-presentable launcher-update validation failure."""


def parse_version(text):
    match = VERSION.fullmatch(text or "")
    if not match:
        raise LauncherUpdateError("Неверный номер версии Launcher")
    return tuple(int(part) for part in match.groups())


def archive_name(version):
    parse_version(version)
    return f"AI-Race-Launcher-v{version}-Windows.zip"


def canonical(signed):
    return DOMAIN + json.dumps(
        signed, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")


def verify_manifest(raw, trusted_keys, expected_tag):
    """Fail closed: an unsigned .sha256 file or GitHub HTTPS alone is not trust."""
    try:
        if not isinstance(raw, bytes) or len(raw) > MAX_MANIFEST:
            raise ValueError("manifest bounds")
        obj = json.loads(raw)
        if not isinstance(obj, dict) or set(obj) != {"signed", "signature"}:
            raise ValueError("envelope")
        signed = obj["signed"]
        if not isinstance(signed, dict) or set(signed) != EXPECTED_FIELDS:
            raise ValueError("schema")
        if signed["schema"] != SCHEMA or signed["product"] != "AI Race Launcher":
            raise ValueError("identity")
        tag = signed["tag"]
        if type(tag) is not str or tag != expected_tag or not tag.startswith("launcher-v"):
            raise ValueError("tag")
        version = tag.removeprefix("launcher-v")
        parse_version(version)
        if signed["filename"] != archive_name(version):
            raise ValueError("archive filename")
        if signed["platform"] != "windows-x64":
            raise ValueError("platform")
        if type(signed["size"]) is not int or not 1 <= signed["size"] <= MAX_ARCHIVE:
            raise ValueError("size")
        if type(signed["sha256"]) is not str or not HASH.fullmatch(signed["sha256"]):
            raise ValueError("hash")
        if type(signed["notes"]) is not str or len(signed["notes"]) > 3000:
            raise ValueError("notes")
        key_id = signed["key_id"]
        if type(key_id) is not str or key_id not in trusted_keys:
            raise ValueError("key")
        key = trusted_keys[key_id]
        if not isinstance(key, bytes) or len(key) != 32:
            raise ValueError("key format")
        signature = base64.b64decode(obj["signature"], validate=True)
        if len(signature) != 64:
            raise ValueError("signature length")
        Ed25519PublicKey.from_public_bytes(key).verify(signature, canonical(signed))
        return signed
    except (ValueError, KeyError, TypeError, UnicodeError, InvalidSignature) as exc:
        raise LauncherUpdateError("Подпись или состав выпуска Launcher не подтверждены") from exc


def embedded_trust(path):
    """Read public trust root embedded in the frozen launcher, not mutable Data."""
    try:
        obj = json.loads(Path(path).read_text(encoding="utf-8"))
        if set(obj) != {"primary"}:
            raise ValueError("root schema")
        key = base64.b64decode(obj["primary"], validate=True)
        if len(key) != 32:
            raise ValueError("key length")
        return {"primary": key}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise LauncherUpdateError("В Launcher отсутствует правильный ключ доверия") from exc


def release_assets(release):
    """Accept only exact official release URLs and expected artifact names."""
    if not isinstance(release, dict):
        raise LauncherUpdateError("Неверные данные выпуска Launcher")
    tag = release.get("tag_name")
    if type(tag) is not str or not tag.startswith("launcher-v"):
        raise LauncherUpdateError("Неверный тег выпуска Launcher")
    version = tag.removeprefix("launcher-v")
    parse_version(version)
    manifest_name = release_manifest_name(tag)
    names = {manifest_name, archive_name(version)}
    assets = release.get("assets")
    if not isinstance(assets, list) or len(assets) > 40:
        raise LauncherUpdateError("Список файлов выпуска недоступен")
    found = {}
    for asset in assets:
        if not isinstance(asset, dict) or asset.get("name") not in names:
            continue
        name = asset["name"]
        expected_url = (
            f"https://github.com/{REPOSITORY}/releases/download/{tag}/{name}"
        )
        if asset.get("browser_download_url") != expected_url or name in found:
            raise LauncherUpdateError("Файлы выпуска Launcher не соответствуют GitHub")
        found[name] = expected_url
    if set(found) != names:
        raise LauncherUpdateError("Подписанный выпуск Launcher неполон")
    return tag, found


def fetch_public_release_index(reader=None):
    """Unprivileged HTTPS fetch of public Github Releases, bounded and offline-safe."""
    url = f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=50"
    raw = (reader or read_limited)(url, 2 * 1024 * 1024)
    try:
        return public_releases(lambda requested: json.loads(raw) if requested == url else None)
    except (ValueError, UnicodeDecodeError, TypeError) as exc:
        raise LauncherUpdateError("Список публичных выпусков Launcher повреждён") from exc


def public_releases(fetch_json):
    """Injected bounded fetcher allows offline verification and unit tests."""
    data = fetch_json(f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=50")
    if not isinstance(data, list) or len(data) > 50:
        raise LauncherUpdateError("Список обновлений Launcher недоступен")
    return data


def pick_newer_release(installed_version, releases):
    installed = parse_version(installed_version)
    choices = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
            continue
        tag = release.get("tag_name")
        if type(tag) is not str or not tag.startswith("launcher-v"):
            continue
        try:
            candidate = parse_version(tag.removeprefix("launcher-v"))
            if candidate <= installed:
                continue
            release_assets(release)
            choices.append((candidate, release))
        except LauncherUpdateError:
            continue
    return max(choices, key=lambda x: x[0])[1] if choices else None


def read_limited(url, maximum, opener=None, timeout=8):
    """Bound even chunked/lying HTTP responses; official URLs only."""
    open_url = opener or urllib.request.urlopen
    try:
        request = urllib.request.Request(
            url, headers={"User-Agent": "AI-Race-Launcher-Update/1"}
        )
        with open_url(request, timeout=timeout) as response:
            from urllib.parse import urlsplit
            original = urlsplit(url)
            resolved = urlsplit(response.geturl())
            if original.scheme != "https" or original.hostname not in ("api.github.com", "github.com"):
                raise LauncherUpdateError("Небезопасный источник загрузки")
            if resolved.scheme != "https" or not resolved.hostname:
                raise LauncherUpdateError("Небезопасный адрес загрузки")
            chunks = []
            size = 0
            while True:
                block = response.read(min(65536, maximum + 1 - size))
                if not block:
                    break
                size += len(block)
                if size > maximum:
                    raise LauncherUpdateError("Превышен размер файла обновления")
                chunks.append(block)
            return b"".join(chunks)
    except (OSError, TimeoutError) as exc:
        raise LauncherUpdateError("Ошибка сети при проверке Launcher") from exc


def verified_candidate(release, trusted_keys, reader=read_limited):
    tag, assets = release_assets(release)
    manifest = reader(assets[release_manifest_name(tag)], MAX_MANIFEST)
    signed = verify_manifest(manifest, trusted_keys, tag)
    if release.get("draft") or release.get("prerelease"):
        raise LauncherUpdateError("Недопустимый канал обновлений Launcher")
    return signed, assets[signed["filename"]]


def release_manifest_name(tag):
    # Published 1.8.4 only recognises the original filename and would fail
    # after staging 2.0. Make this one release discoverable to the fixed updater.
    return "launcher-release-200.json" if tag == "launcher-v2.0.0" else MANIFEST_NAME


def download_verified(signed, url, destination, reader=read_limited):
    """Downloads only after user consent; replaces no installed runtime."""
    dest = Path(destination)
    expected = signed["sha256"]
    if not HASH.fullmatch(expected):
        raise LauncherUpdateError("Хеш обновления неверен")
    # Reader enforces a hard cap; hash verifies the complete signed payload.
    data = reader(url, min(MAX_ARCHIVE, signed["size"]) + 1)
    if len(data) != signed["size"] or hashlib.sha256(data).hexdigest() != expected:
        raise LauncherUpdateError("Загруженный Launcher не соответствует подписи")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=".launcher-download-",
                                     delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    if dest.exists():
        temp.unlink(missing_ok=True)
        raise LauncherUpdateError("Временный файл Launcher уже существует")
    temp.rename(dest)
    return dest


def unpack_verified(signed, archive, destination):
    """Extract only the authenticated complete onedir ZIP into NEW folder.

    Reject traversal, absolute paths, streams, symlinks, duplicates, bombs,
    executable-only ZIPs and installs into an existing directory.
    """
    archive = Path(archive)
    if not archive.is_file() or archive.is_symlink():
        raise LauncherUpdateError("Архив Launcher отсутствует")
    with archive.open("rb") as archive_stream:
        verified_hash = hashlib.file_digest(archive_stream, "sha256").hexdigest()
    if archive.stat().st_size != signed["size"] or verified_hash != signed["sha256"]:
        raise LauncherUpdateError("Архив Launcher повреждён")
    dest = Path(destination)
    if dest.exists() or dest.is_symlink():
        raise LauncherUpdateError("Папка целевой версии Launcher уже существует")
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(dir=dest.parent, prefix=".stage-launcher-"))
    try:
        with zipfile.ZipFile(archive) as source:
            entries = source.infolist()
            if not 1 <= len(entries) <= MAX_MEMBERS:
                raise LauncherUpdateError("Слишком много файлов в Launcher")
            seen = set()
            total = 0
            has_exe = False
            for item in entries:
                name = item.filename
                if ("\\" in name or "\x00" in name or ":" in name or
                    name.startswith("/") or len(name) > 300):
                    raise LauncherUpdateError("Недопустимый путь файла Launcher")
                parts = name.rstrip("/").split("/")
                if (parts[0] != RUNTIME_FOLDER or any(part in ("", ".", "..") for part in parts)):
                    raise LauncherUpdateError("Неправильная структура ZIP Launcher")
                folded = name.rstrip("/").casefold()
                if folded in seen:
                    raise LauncherUpdateError("Повторяющийся файл Launcher")
                seen.add(folded)
                if item.flag_bits & 1 or (item.create_system == 3 and
                        stat.S_ISLNK(item.external_attr >> 16)):
                    raise LauncherUpdateError("Ссылка или защищённый файл в ZIP")
                total += item.file_size
                if item.file_size > MAX_EXPANDED or total > MAX_EXPANDED:
                    raise LauncherUpdateError("Слишком большой распакованный Launcher")
                if name == RUNTIME_FOLDER + "/" + EXECUTABLE:
                    has_exe = True
            if not has_exe:
                raise LauncherUpdateError("В ZIP Launcher отсутствует EXE")
            for item in entries:
                path = temp.joinpath(*item.filename.rstrip("/").split("/"))
                if item.is_dir():
                    path.mkdir(parents=True, exist_ok=True)
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with source.open(item) as source_file, path.open("xb") as target:
                        shutil.copyfileobj(source_file, target, 64 * 1024)
        temp.rename(dest)  # Atomic same-volume staging, NEVER overwrite installed.
        return dest / RUNTIME_FOLDER / EXECUTABLE
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        raise LauncherUpdateError("Не удалось безопасно распаковать Launcher") from exc
    finally:
        if temp.exists():
            shutil.rmtree(temp)


def healthcheck(executable, timeout=45):
    """Verify new *frozen* binary without touching installed application Data."""
    exe = Path(executable)
    if not exe.is_file() or exe.name != EXECUTABLE:
        raise LauncherUpdateError("Неправильный исполняемый файл Launcher")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    try:
        process = subprocess.run(
            [str(exe), "--healthcheck"], cwd=exe.parent, capture_output=True,
            timeout=timeout, creationflags=flags, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LauncherUpdateError("Новая версия Launcher не прошла проверку запуска") from exc
    if process.returncode:
        raise LauncherUpdateError("Новая версия Launcher не прошла проверку запуска")



def activate_desktop_shortcut(executable, *, runner=None):
    """Update the Windows Desktop shortcut after explicit approval ONLY.

    The already healthchecked EXE must be supplied by the caller.
    Keep the prior .lnk as rollback material; never change ARE application
    selection, registry, profile store or installed runtime binaries.
    """
    exe = Path(executable)
    if os.name != "nt" or not exe.is_file() or exe.name != EXECUTABLE:
        raise LauncherUpdateError("Переключение Launcher доступно только на Windows")
    env = os.environ.copy()
    env["ARE_NEW_LAUNCHER_EXE"] = str(exe.resolve())
    env["ARE_LAUNCHER_SHORTCUT_BACKUP"] = str(exe.parent.parent / "previous-desktop-shortcut.lnk")
    # Paths travel only through environment variables, never through
    # shell interpolation of untrusted package names.
    script = r"""
$ErrorActionPreference = 'Stop'
$target = $env:ARE_NEW_LAUNCHER_EXE
if (-not (Test-Path -LiteralPath $target -PathType Leaf)) { throw 'Missing launcher EXE' }
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$shortcut = Join-Path $desktop 'AI Race Engineer.lnk'
$staging = Join-Path $desktop 'AI Race Engineer.new.lnk'
$backup = $env:ARE_LAUNCHER_SHORTCUT_BACKUP
if (Test-Path -LiteralPath $staging) { throw 'Stale pending launcher shortcut' }
if (Test-Path -LiteralPath $backup) { throw 'Launcher version has a pending shortcut backup' }
$w = New-Object -ComObject WScript.Shell
$installed = $false
$backedUp = $false
try {
    $s = $w.CreateShortcut($staging)
    $s.TargetPath = $target
    $s.WorkingDirectory = Split-Path -Parent $target
    $s.IconLocation = "$target,0"
    $s.Save()
    $test = $w.CreateShortcut($staging)
    if ($test.TargetPath -ne $target) { throw 'Shortcut precommit validation failed' }
    if (Test-Path -LiteralPath $shortcut) {
        Move-Item -LiteralPath $shortcut -Destination $backup -ErrorAction Stop
        $backedUp = $true
    }
    Move-Item -LiteralPath $staging -Destination $shortcut -ErrorAction Stop
    $installed = $true
    $check = $w.CreateShortcut($shortcut)
    if ($check.TargetPath -ne $target) { throw 'Shortcut activation verification failed' }
} catch {
    if ($backedUp -and (Test-Path -LiteralPath $backup)) {
        if (Test-Path -LiteralPath $shortcut) { Remove-Item -LiteralPath $shortcut -Force }
        Move-Item -LiteralPath $backup -Destination $shortcut -ErrorAction Stop
    } elseif ($installed -and (Test-Path -LiteralPath $shortcut)) {
        Remove-Item -LiteralPath $shortcut -Force
    }
    throw
} finally {
    if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Force }
}
"""
    subprocess_run = runner or subprocess.run
    try:
        subprocess_run(
            ["powershell.exe", "-NoProfile", "-NonInteractive",
             "-WindowStyle", "Hidden", "-Command", script],
            env=env, check=True, timeout=35,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise LauncherUpdateError(
            "Не удалось безопасно переключить ярлык Launcher; старую версию можно запускать"
        ) from exc


def prepare_user_update(installed_version, trusted_key_file, runtime_base,
                        *, fetcher=None, confirm, reporter=None,
                        stage_check=healthcheck, shortcut_switch=activate_desktop_shortcut):
    """Explicit, synchronous update transaction for host-controlled UI.

    The caller owns Tk: network must run outside Tk's event loop or in a
    separately bounded preflight. No background code may touch Tk widgets.
    """
    def report(message):
        if reporter is not None:
            reporter(message)

    from_key = embedded_trust(trusted_key_file)
    releases = fetch_public_release_index(reader=fetcher)
    next_release = pick_newer_release(installed_version, releases)
    if next_release is None:
        return "up-to-date"
    signed, archive_url = verified_candidate(next_release, from_key,
                                            reader=fetcher or read_limited)
    target_version = signed["tag"].removeprefix("launcher-v")
    if parse_version(target_version) <= parse_version(installed_version):
        return "up-to-date"
    # No download, executable change or side effects before user consent.
    if not confirm(target_version, signed["notes"]):
        return "declined"

    report("Загрузка подписанного Launcher")
    runtime = Path(runtime_base)
    downloads = runtime / ".downloads"
    archive = downloads / signed["filename"]
    archive = download_verified(signed, archive_url, archive,
                                reader=fetcher or read_limited)
    try:
        report("Проверка установленной версии Launcher")
        exe = stage_runtime(signed, archive, runtime, check=stage_check)
        report("Переключение ярлыка Launcher")
        shortcut_switch(exe)
        return "updated"
    finally:
        # Signed immutable binary may remain staged, but never leave
        # untrusted large download files inside the user profile.
        archive.unlink(missing_ok=True)


MANAGED_MARKER = ".are-launcher-managed-v1"


def prune_verified_launcher_history(runtime_base, running_executable, *, max_versions=2):
    """Keep the live managed Launcher and one previous verified runtime.

    Only own staging folders with a marker written AFTER the signed archive
    was verified and its EXE healthchecked. Never remove an external manual
    installation, a running EXE, unmarked or symlinked directories, current
    app versions, or files outside the dedicated launcher-runtimes root.
    A locked Windows DLL simply leaves that old folder for a future retry.
    """
    base = Path(runtime_base)
    if max_versions != 2 or not base.is_dir() or base.is_symlink():
        return []
    root = base.resolve()
    current_exe = Path(running_executable).resolve()
    current_folder = current_exe.parent.parent
    if current_folder.parent != root:
        # The first manually installed 1.8.3 is not ours to delete.
        return []
    if current_exe.name != EXECUTABLE:
        return []
    if current_exe.parent.name != RUNTIME_FOLDER:
        return []
    valid = []
    for folder in base.iterdir():
        if not folder.is_dir() or folder.is_symlink():
            continue
        if not folder.name.startswith("launcher-v"):
            continue
        try:
            version = parse_version(folder.name.removeprefix("launcher-v"))
        except LauncherUpdateError:
            continue
        exe = folder / RUNTIME_FOLDER / EXECUTABLE
        marker = folder / MANAGED_MARKER
        if marker.is_symlink() or exe.is_symlink():
            continue
        if not marker.is_file() or marker.read_text(encoding="ascii") != SCHEMA:
            continue
        if not exe.is_file():
            continue
        if folder.resolve().parent != root:
            continue
        valid.append((version, folder))
    if not any(folder.resolve() == current_folder for _, folder in valid):
        return []
    current_version = next(version for version, folder in valid
                           if folder.resolve() == current_folder)
    previous = sorted(
        ((version, folder) for version, folder in valid
         if version < current_version),
        key=lambda item: item[0], reverse=True,
    )
    keep = {current_folder}
    if previous:
        keep.add(previous[0][1].resolve())
    removed = []
    for version, folder in valid:
        if version > current_version or folder.resolve() in keep:
            continue
        # A newer version could be staged but not yet booted. Preserve it.
        # Old versions are removed only after actual successful startup of
        # the current release (the host calls this after loading the manager).
        try:
            shutil.rmtree(folder)
        except OSError:
            continue
        removed.append(folder)
    return removed


def stage_runtime(signed, verified_archive, runtime_base, check=healthcheck):
    """Prepare a separate version, healthcheck BEFORE any shortcut switch.

    Does not touch desktop/start menu, currently running EXE or active app key.
    Caller must explicitly ask user to switch the launcher after this returns.
    """
    if signed.get("schema") != SCHEMA:
        raise LauncherUpdateError("Неизвестный формат обновления Launcher")
    version = signed["tag"].removeprefix("launcher-v")
    parse_version(version)
    base = Path(runtime_base)
    target = base / ("launcher-v" + version)
    exe = unpack_verified(signed, verified_archive, target)
    try:
        check(exe)
        # Mark ONLY successfully healthchecked signed runtimes as ours.
        (target / MANAGED_MARKER).write_text(SCHEMA, encoding="ascii")
    except BaseException:
        # A failed runtime is not committed; never touch any older version.
        shutil.rmtree(target)
        raise
    return exe
