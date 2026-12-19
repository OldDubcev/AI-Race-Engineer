"""Sign a complete independently built frozen Launcher ZIP for GitHub release.

Domain-separated Ed25519 signature bound to exact version/tag/size/hash,
distinct from signed application update protocol. No private key in files.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))
import launcher_binary_update as updater


def signed_manifest(archive, version, private_bytes, trusted_public, notes):
    archive = Path(archive)
    if archive.name != updater.archive_name(version) or not archive.is_file():
        raise RuntimeError("Incorrect Launcher archive name")
    size = archive.stat().st_size
    if not 1 <= size <= updater.MAX_ARCHIVE:
        raise RuntimeError("Launcher archive size limit")
    key = Ed25519PrivateKey.from_private_bytes(private_bytes)
    actual = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    if actual != trusted_public:
        raise RuntimeError("Release signer does not match packaged Launcher public key")
    with archive.open("rb") as fp:
        digest = hashlib.file_digest(fp, "sha256").hexdigest()
    signed = {
        "schema": updater.SCHEMA, "product": "AI Race Launcher",
        "tag": "launcher-v" + version, "filename": archive.name,
        "sha256": digest, "size": size, "key_id": "primary",
        "platform": "windows-x64", "notes": notes,
    }
    signature = key.sign(updater.canonical(signed))
    payload = json.dumps(
        {"signed": signed, "signature": base64.b64encode(signature).decode("ascii")},
        ensure_ascii=False, sort_keys=True, indent=2,
    ).encode("utf-8")
    updater.verify_manifest(payload, {"primary": actual}, signed["tag"])
    return payload


def main():
    if len(sys.argv) != 4:
        raise SystemExit("usage: sign_launcher_binary.py <zip_path> <version> <notes_file>")
    archive, version, notes_file = sys.argv[1:]
    # Signing is allowed only for explicitly reviewed, immutable versions.
    # Never select a caller-supplied path or silently generate release metadata.
    metadata = {
        "1.8.3": "launcher-183.json",
        "1.8.4": "launcher-184.json",
        "1.8.5": "launcher-185.json",
        "2.0.0": "launcher-200.json",
        "2.0.1": "launcher-201.json",
    }
    if version not in metadata:
        raise RuntimeError("Unreviewed Launcher release version")
    meta = json.loads((ROOT / "release" / metadata[version]).read_text("utf-8"))
    if version != meta["launcher_version"] or meta["launcher_tag"] != "launcher-v" + version:
        raise RuntimeError("Signing does not match approved Launcher release metadata")
    raw = os.environ.get("ARE_RELEASE_SIGNING_KEY_B64")
    if not raw:
        raise RuntimeError("Release signing secret unavailable; do not publish")
    private = base64.b64decode(raw, validate=True)
    if len(private) != 32:
        raise RuntimeError("Invalid signing secret length")
    trusted = updater.embedded_trust(ROOT / "keys" / "release-public.json")["primary"]
    notes = Path(notes_file).read_text(encoding="utf-8")[:3000]
    payload = signed_manifest(archive, version, private, trusted, notes)
    target = Path(archive).with_name(updater.MANIFEST_NAME)
    if target.exists():
        raise RuntimeError("Refusing to overwrite Launcher signed manifest")
    target.write_bytes(payload)
    print("ARE_LAUNCHER_SIGNED_MANIFEST_CREATED", target)


if __name__ == "__main__":
    main()
