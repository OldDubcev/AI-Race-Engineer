"""Fail-closed v0.9 production release acceptance gate.

Isolated UDP Preview, UI screenshots, or unit tests cannot authorize a signed
release. This module is invoked from ci/build_release.py before signing.
Until G1-G5 have verified evidence and explicit approval, 0.9.x refuses to
ship. v0.8.x and unrelated versions remain unchanged.
"""
import json
from pathlib import Path
import re

GATES = ("G1_production_host", "G2_live_recording", "G3_replay_strategy",
         "G4_windows_ux", "G5_signed_launcher_update", "P01_P16_parity")


def assert_release_ready(root, meta):
    version = meta.get("version")
    if not isinstance(version, str):
        raise RuntimeError("Missing version metadata")
    if re.fullmatch(r"0\.9\.\d+", version) is None:
        return
    root = Path(root)
    path = root / "docs" / "ARE_090_RELEASE_ACCEPTANCE.json"
    if not path.is_file():
        raise RuntimeError(
            "ARE 0.9 RELEASE BLOCKED: no full production acceptance "
            "manifest (see Issue #82). Windows Preview is NOT production.")
    try:
        acceptance = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: invalid acceptance") from exc
    if acceptance.get("version") != version:
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: version mismatch")
    gates = acceptance.get("gates")
    if not isinstance(gates, dict) or set(gates) != set(GATES):
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: missing parity gates")
    for gate in GATES:
        proof = gates[gate]
        if (not isinstance(proof, dict)
                or proof.get("accepted") is not True
                or not isinstance(proof.get("evidence"), str)
                or len(proof["evidence"].strip()) < 12):
            raise RuntimeError(
                f"ARE 0.9 RELEASE BLOCKED: {gate} lacks verified evidence")
    if (acceptance.get("explicit_user_approval") is not True
            or not isinstance(acceptance.get("approval_reference"), str)
            or len(acceptance["approval_reference"].strip()) < 12):
        raise RuntimeError(
            "ARE 0.9 RELEASE BLOCKED: explicit user acceptance missing")
    # Require the production entrypoint and core v0.8.4 modules to be
    # included in the signed package. Evidence itself still needs human
    # review; this gate is a protective backstop, not automated QA.
    members = meta.get("sha256")
    required = ("race.py", "profiles.py", "replay.py", "strategy.py",
                "bug_reports.py", "ui/bug_report.py",
                "production_context_090.py", "ui/legacy_actions_port_090.py",
                "ui/app_shell_090.py")
    if not isinstance(members, dict) or not set(required) <= set(members):
        raise RuntimeError(
            "ARE 0.9 RELEASE BLOCKED: production modules missing from bundle")


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[1]
    metadata = json.loads((base / "app" / "version.json").read_text(
        encoding="utf-8"))
    assert_release_ready(base, metadata)
    print("Release gate checked for", metadata["version"])
