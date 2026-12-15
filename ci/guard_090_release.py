"""Fail-closed signed-release gate for owner-approved compact ARE 0.9.x scope.

Green Preview, QA build, synthetic UDP or unsigned candidate never authorizes
publishing. Full 0.8.4 parity is not required for the approved compact scope.
"""
import json
from pathlib import Path
import re

CONTRACT = "ARE-0.9.0-compact-v2-feedback-deferred"
# Only confirmed core release functions block 0.9.0. Private feedback
# delivery is deferred to GitHub issue #102 by the product owner.
# Retain the local-only UI / no-public-upload safety fix and tests.
GATES = (
    "production_exe_launcher",
    "profiles",
    "live_race_udp_ps5",
    "completed_race_recording",
    "replay_studio",
    "data_truth_and_isolation",
    "signed_update_rollback",
    "windows_ps5_acceptance",
    "ci_docs_release_notes",
)
REQUIRED_MODULES = (
    "production_bootstrap_090.py",
    "g1_integrated_host_090.py",
    "production_context_090.py",
    "production_live_090.py",
    "live_protocol_090.py",
    "live_service_090.py",
    "recording_sink_090.py",
    "profiles.py",
    "bug_reports.py",
    "ui/bug_report.py",
    "ui/legacy_actions_port_090.py",
    "ui/app_shell_090.py",
    "ui/owned_replay_host_090.py",
)


def assert_release_ready(root, meta):
    version = meta.get("version")
    if not isinstance(version, str):
        raise RuntimeError("Missing version metadata")
    if re.fullmatch(r"0\.9\.\d+", version) is None:
        return
    if meta.get("product") != "AI Race Engineer":
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: unexpected product")
    if meta.get("bundle_protocol") != 2 or meta.get("data_schema") != 1:
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: incompatible updater metadata")
    if "candidate_only" in meta or meta.get("signed") is False:
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: unsigned candidate metadata is not releasable")
    path = Path(root) / "docs" / "ARE_090_RELEASE_ACCEPTANCE.json"
    if not path.is_file():
        raise RuntimeError(
            "ARE 0.9 RELEASE BLOCKED: missing compact production acceptance. "
            "Preview, G3 QA and unsigned EXE are not a signed release.")
    try:
        acceptance = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: invalid acceptance") from exc
    if not isinstance(acceptance, dict) or acceptance.get("version") != version:
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: version mismatch")
    if acceptance.get("scope_contract") != CONTRACT:
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: obsolete or incorrect release scope")
    gates = acceptance.get("gates")
    if not isinstance(gates, dict) or set(gates) != set(GATES):
        raise RuntimeError("ARE 0.9 RELEASE BLOCKED: missing compact-scope gates")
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
    if not isinstance(members, dict) or not set(REQUIRED_MODULES) <= set(members):
        raise RuntimeError(
            "ARE 0.9 RELEASE BLOCKED: compact production modules missing from bundle")
    # ci/build_release.py independently checks every source digest and signs
    # with the production key. This gate is not proof of Windows acceptance.


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[1]
    metadata = json.loads((base / "app" / "version.json").read_text(
        encoding="utf-8"))
    assert_release_ready(base, metadata)
    print("Release gate checked for", metadata["version"])
