"""Fail-closed AV delivery gate for CI; never executes, modifies or uploads payloads.

Windows uses the existing Microsoft Defender engine; Linux uses distro ClamAV.
Scan exact file bytes plus explicitly expanded ZIP/ARE update contents in an
isolated temporary directory. Recheck source names and hashes afterwards.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from pathlib import Path, PurePosixPath
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

MAX_FILE = 512 * 1024**2
MAX_BYTES = 2 * 1024**3
MAX_FILES = 20_000
MAX_DEPTH = 4


class GateError(RuntimeError):
    pass


def fingerprint(path: Path):
    with path.open("rb") as file:
        return (path.stat().st_size, hashlib.file_digest(file, "sha256").hexdigest())


def regular(path: Path):
    info = path.lstat()
    if path.is_symlink() or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
        raise GateError(f"Symlink or reparse point in delivery: {path}")
    if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
        raise GateError(f"Unsupported delivery entry: {path}")
    return info


def source_files(roots):
    result = {}
    for root in roots:
        root = Path(root)
        regular(root)
        count = 0
        if root.is_dir():
            for folder, dirs, files in os.walk(root, followlinks=False):
                folder = Path(folder)
                for name in sorted(dirs):
                    regular(folder / name)
                for name in sorted(files):
                    p = folder / name
                    regular(p)
                    result[p.absolute()] = fingerprint(p)
                    count += 1
                    if len(result) > MAX_FILES:
                        raise GateError("Delivery file limit exceeded")
        else:
            result[root.absolute()] = fingerprint(root)
            count = 1
        if not count:
            raise GateError(f"Empty delivery path: {root}")
    if not result:
        raise GateError("No delivery files")
    if any(not 0 <= size <= MAX_FILE for size, _ in result.values()):
        raise GateError("Delivery file size limit exceeded")
    if sum(size for size, _ in result.values()) > MAX_BYTES:
        raise GateError("Delivery size limit exceeded")
    return result


class Stage:
    def __init__(self, root):
        self.root = Path(root)
        self.files = 0
        self.bytes = 0

    def reserve(self, size):
        if not 0 <= size <= MAX_FILE:
            raise GateError("Archive member size limit exceeded")
        self.files += 1
        self.bytes += size
        if self.files > MAX_FILES or self.bytes > MAX_BYTES:
            raise GateError("Expanded delivery limit exceeded")

    def destination(self, name):
        # Discard archive paths, preserve safe basename + extension. Numbered
        # files avoid collisions, traversal, Windows devices and ADS names.
        basename = PurePosixPath(name).name
        basename = re.sub(r"[^A-Za-z0-9._ -]", "_", basename)[-160:].rstrip(" .")
        return self.root / f"{self.files:06d}-{basename or 'file'}"

    def copy(self, source, expected):
        self.reserve(expected[0])
        dest = self.destination(source.name)
        shutil.copyfile(source, dest)
        if fingerprint(dest) != expected:
            raise GateError(f"Source changed while staging: {source}")
        self.expand(dest, depth=0)

    def expand(self, file, depth):
        is_zip = zipfile.is_zipfile(file)
        if not is_zip:
            if file.suffix.lower() in (".zip", ".areupdate"):
                raise GateError(f"Invalid expected ZIP container: {file.name}")
            return
        if depth >= MAX_DEPTH:
            raise GateError("Nested ZIP depth exceeded")
        with zipfile.ZipFile(file) as archive:
            seen = set()
            for item in archive.infolist():
                name = item.filename
                posix = PurePosixPath(name)
                mode = item.external_attr >> 16
                key = name.rstrip("/").casefold()
                if (not key or key in seen or posix.is_absolute() or ".." in posix.parts
                        or "\\" in name or ":" in name or stat.S_ISLNK(mode)
                        or item.flag_bits & 1):
                    raise GateError(f"Invalid ZIP entry: {name!r}")
                seen.add(key)
                if item.is_dir():
                    continue
                self.reserve(item.file_size)
                dest = self.destination(name)
                # zipfile validates CRC on a full read; enforce byte count.
                with archive.open(item) as src, dest.open("xb") as out:
                    count = 0
                    while data := src.read(1024 * 1024):
                        count += len(data)
                        if count > item.file_size:
                            raise GateError("ZIP member exceeds declared size")
                        out.write(data)
                    if count != item.file_size:
                        raise GateError("Truncated ZIP member")
                self.expand(dest, depth + 1)


def run(args, *, capture=False):
    result = subprocess.run(args, check=False, text=True, errors="replace",
                            stdout=subprocess.PIPE if capture else None,
                            stderr=subprocess.STDOUT if capture else None)
    if capture:
        print(result.stdout or "", end="", flush=True)
    if result.returncode != 0:
        raise GateError(f"Security command failed ({result.returncode}): {args[0]}")
    return result.stdout or ""


def defender(staging):
    script = Path(__file__).resolve().with_name("scan_defender.ps1")
    run(["pwsh", "-NoProfile", "-NonInteractive", "-File", str(script),
         "-ScanPath", str(staging)])


def clamav(staging):
    os.environ["LC_ALL"] = "C"
    run(["sudo", "apt-get", "update", "-qq"])
    run(["sudo", "apt-get", "install", "-y", "--no-install-recommends",
         "clamav", "clamav-freshclam"])
    # Stop the database updater only while performing its manual update
    # to avoid a lock; do not disable scanning or change protections.
    if subprocess.run(["systemctl", "is-active", "--quiet", "clamav-freshclam"],
                      check=False).returncode == 0:
        run(["sudo", "systemctl", "stop", "clamav-freshclam"])
    run(["sudo", "freshclam", "--stdout"])
    version = run(["clamscan", "--version"], capture=True).strip()
    try:
        updated = datetime.strptime(version.rsplit("/", 1)[1], "%a %b %d %H:%M:%S %Y").replace(tzinfo=timezone.utc)
    except (IndexError, ValueError) as exc:
        raise GateError("Cannot verify ClamAV signature timestamp") from exc
    age = (datetime.now(timezone.utc) - updated).total_seconds()
    if not -3600 <= age <= 48 * 3600:
        raise GateError("ClamAV signatures stale or invalid")
    output = run(["clamscan", "--recursive", "--infected", "--max-filesize=512M",
                  "--max-scansize=2048M", "--max-recursion=30", "--max-files=50000",
                  "--alert-exceeds-max=yes", str(staging)], capture=True)
    if not (re.search(r"^Infected files:\s*0\s*$", output, re.M)
            and re.search(r"^Scanned files:\s*[1-9][0-9]*\s*$", output, re.M)):
        raise GateError("ClamAV did not provide a clean nonempty scan summary")
    errors = re.search(r"^Total errors:\s*([0-9]+)", output, re.M)
    if errors and int(errors.group(1)):
        raise GateError("ClamAV reported scan errors")


def scan(roots, scanner):
    original = source_files(roots)
    with tempfile.TemporaryDirectory(prefix="are-delivery-audit-", dir=os.environ.get("RUNNER_TEMP")) as directory:
        stage = Stage(directory)
        for path, expected in sorted(original.items(), key=lambda item: str(item[0])):
            stage.copy(path, expected)
        print(f"Scanning {stage.files} staged original/expanded files, {stage.bytes} bytes", flush=True)
        scanner(stage.root)
        if source_files(roots) != original:
            raise GateError("Delivery contents changed during scan")
    for path, (_, digest) in sorted(original.items(), key=lambda item: str(item[0])):
        if path.suffix.lower() in (".zip", ".areupdate", ".exe"):
            print(f"DELIVERY SHA256 {digest} {path.name}")
    print("ARE_DELIVERY_SECURITY_PASS", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, help="Exact files or directories that will be delivered")
    args = parser.parse_args()
    if sys.platform == "win32":
        scanner = defender
    elif sys.platform.startswith("linux"):
        scanner = clamav
    else:
        parser.error("Unsupported scanning platform: no clean verdict")
    try:
        scan(args.paths, scanner)
    except (GateError, OSError, ValueError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"ARE_DELIVERY_SECURITY_BLOCKED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
