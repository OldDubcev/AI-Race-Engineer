"""Generate an unsigned, reviewable 0.9 candidate manifest without editing 0.8.4.

Output is NOT a release manifest and is never installed or signed.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
OUTPUT = ROOT / "out" / "windows-090-candidate" / "candidate-version.json"
REQUIRED = ("production_bootstrap_090.py", "g1_integrated_host_090.py",
            "production_context_090.py", "production_live_090.py",
            "recording_sink_090.py")


def build_manifest(app=APP, *, version="0.9.0"):
    if version not in ("0.9.0", "0.9.1"):
        raise ValueError("Unsupported Windows candidate version")
    app = Path(app)
    original = json.loads((app / "version.json").read_text(encoding="utf-8"))
    if original.get("version") != "0.8.4":
        raise RuntimeError("Expected untouched 0.8.4 baseline metadata")
    if original.get("product") != "AI Race Engineer":
        raise RuntimeError("Unexpected baseline product")
    hashes = dict(original["sha256"])
    for name, digest in hashes.items():
        file = app / name
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Signed 0.8.4 baseline modified: " + name)
    for name in REQUIRED:
        file = app / name
        if not file.is_file():
            raise RuntimeError("Missing 0.9 candidate module: " + name)
        hashes[name] = hashlib.sha256(file.read_bytes()).hexdigest()
    return {
        "product": "AI Race Engineer",
        "version": version,
        "candidate_only": True,
        "signed": False,
        "sha256": dict(sorted(hashes.items())),
        "data_schema": original.get("data_schema", 1),
        "bundle_protocol": original.get("bundle_protocol", 2),
    }


def main():
    metadata = build_manifest()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print("UNSIGNED_090_CANDIDATE_MANIFEST:", OUTPUT)


if __name__ == "__main__":
    main()
