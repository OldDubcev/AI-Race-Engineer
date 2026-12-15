"""Fail-closed acceptance gate for the *integrated* ARE 0.9.x release.

A technical preview or QA executable is never production evidence.
See docs/ARE_090_MINIMUM_RELEASE_SCOPE.md. This gate deliberately requires
explicit owner approval and real test evidence; it does not create them.
"""
import json
from pathlib import Path
import re

GATES = (
    "production_launcher",
    "profiles",
    "feedback_privacy",
    "production_shell",
    "live_ps5",
    "completed_recording",
    "replay_minimum",
    "windows_linux_ci",
    "windows_frozen_smoke",
    "owner_windows_ps5_qa",
)

# Check only modules belonging to the approved minimum; packaging is separately
# verified by the bundle hash and signature checks in build_release.py.
REQUIRED_MEMBERS = (
    "profiles.py",
    "ui/onboarding.py",
    "bug_reports.py",
    "ui/bug_report.py",
    "entrypoint_090.py",
    "g1_integrated_host_090.py",
    "production_live_090.py",
    "recording_sink_090.py",
    "ui/app_shell_090.py",
    "ui/owned_replay_host_090.py",
)


def assert_release_ready(root, meta):
    version = meta.get("version")
    if not isinstance(version, str):
        raise RuntimeError("Missing version metadata")
    if re.fullmatch(r"0\.9\.\d+", version) is None:
        return
    path = Path(root) / "docs" / "ARE_090_RELEASE_ACCEPTANCE.json"
    if not path.is_file():
        raise RuntimeError(
            "ARE 0.9 RELEASE BLOCKED: missing production acceptance manifest; "
            "QA Preview is NOT production")
    try:
        acceptance = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: invalid acceptance") from exc
    if not isinstance(acceptance, dict) or acceptance.get("version") != version:
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: version mismatch")
    gates = acceptance.get("gates")
    if not isinstance(gates, dict) or set(gates) != set(GATES):
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: incomplete release gates")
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
    members = meta.get("sha256")
    if not isinstance(members, dict) or not set(REQUIRED_MEMBERS) <= set(members):
        raise RuntimeError(
            "ARE 0.9 RELEASE BLOCKED: minimum production modules missing")


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[1]
    metadata = json.loads((base / "app" / "version.json").read_text(
        encoding="utf-8"))
    assert_release_ready(base, metadata)
    print("Release gate checked for", metadata["version"])
