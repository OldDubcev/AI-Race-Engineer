"""Build the versioned immutable voice asset from the exact qualified sidecar."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))
import voice_component as voice


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def package(pack, out, *, version=voice.COMPONENT_VERSION, release_tag="v0.9.3"):
    pack, out = Path(pack), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    file_map = {}
    files = []
    for path in sorted(pack.rglob("*")):
        if voice._linked(path):
            raise RuntimeError("Link in frozen voice bundle")
        if not path.is_file():
            continue
        name = path.relative_to(pack).as_posix()
        if not voice.safe_name(name):
            raise RuntimeError("Unsafe pack member: " + name)
        file_map[name] = {"size": path.stat().st_size, "sha256": digest(path)}
        files.append((path, name))
    archive = out / voice.archive_name(version)
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path, name in files:
            z.write(path, name)
    spec = voice.descriptor({"schema": 1, "component": voice.COMPONENT,
        "version": version, "release_tag": release_tag,
        "archive_size": archive.stat().st_size, "archive_sha256": digest(archive),
        "files": file_map})
    manifest = out / "voice-component.json"
    manifest.write_text(json.dumps(spec, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print("ARE_VOICE_COMPONENT_PACKAGED", spec["version"], spec["archive_size"], spec["archive_sha256"])
    return archive, manifest, spec
