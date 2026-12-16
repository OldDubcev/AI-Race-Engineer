"""Verify actual production-key-signed candidate on isolated Windows.

Requires files from the protected candidate-signing job, never writes to
user Desktop, installed ARE, profiles, recordings, or any live app version.
"""
import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))
from launcher_binary_update import (
    archive_name, embedded_trust, healthcheck, stage_runtime, verify_manifest,
)


def verify_candidate(archive, manifest, destination, *, check=healthcheck):
    archive = Path(archive)
    manifest = Path(manifest)
    expected = archive_name("1.8.3")
    if archive.name != expected or manifest.name != "launcher-release.json":
        raise RuntimeError("Candidate archive/manifest filenames not canonical")
    trusted = embedded_trust(ROOT / "keys" / "release-public.json")
    signed = verify_manifest(manifest.read_bytes(), trusted, "launcher-v1.8.3")
    if signed["filename"] != expected:
        raise RuntimeError("Signed candidate has wrong archive version")
    sentinel = Path(destination).parent / "synthetic-private-recording.bin"
    sentinel.write_bytes(b"ARE-183-CANDIDATE-USER-DATA-DO-NOT-TOUCH")
    before = hashlib.sha256(sentinel.read_bytes()).hexdigest()
    exe = stage_runtime(signed, archive, destination, check=check)
    after = hashlib.sha256(sentinel.read_bytes()).hexdigest()
    if before != after:
        raise RuntimeError("Candidate verification changed simulated personal data")
    if exe.name != "AI Race Launcher.exe" or not exe.is_file():
        raise RuntimeError("Candidate has no runnable Launcher EXE")
    return exe


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--destination", required=True)
    args = parser.parse_args()
    exe = verify_candidate(args.archive, args.manifest, args.destination)
    print("ARE_183_AUTHENTIC_SIGNED_RUNTIME_HEALTHCHECK_PASS", exe)


if __name__ == "__main__":
    main()
