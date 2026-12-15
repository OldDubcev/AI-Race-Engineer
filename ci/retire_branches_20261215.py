#!/usr/bin/env python3
"""One-shot guarded branch retirement via a single GitHub Actions push to main.

This script is deliberately NON-GENERIC: pins the repository, exact commit SHA
for every retired ref, released archive branch and pre-merge main commit.
It cannot run locally, from a PR, or after unrelated main changes.
No tags, release assets, commits, files or protected refs are modified.
"""
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

REPO = "OldDubcev/AI-Race-Engineer"
MANIFEST = Path(__file__).resolve().parents[1] / "docs" / "maintenance" / "BRANCH_RETIREMENT_2026-12-15.json"
MAINTENANCE_BRANCH = "maintenance/retire-obsolete-branches-v2-20261215"
HEADERS = {
    "Accept": "application/vnd.github+json",
    "Authorization": "Bearer " + os.environ.get("GH_TOKEN", ""),
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "ARE-maintenance-branch-retirement-2026-12-15",
}


def api(path, method="GET"):
    url = "https://api.github.com" + path
    req = Request(url, method=method, headers=HEADERS)
    try:
        with urlopen(req, timeout=30) as res:
            content = res.read()
            return json.loads(content) if content else None
    except HTTPError as exc:
        # Never output authentication headers or token, only status/body.
        msg = exc.read(2000).decode("utf-8", "replace")
        raise RuntimeError(f"GitHub API {method} {path}: HTTP {exc.code} {msg}") from None


def repopath(suffix):
    # GitHub REST repository root must NOT end with a slash: /repos/o/r/
    # is not the same endpoint as /repos/o/r and may return HTTP 404.
    return f"/repos/{REPO}" + ("/" + suffix if suffix else "")


def branch(name):
    return api(repopath("branches/" + quote(name, safe="/")))


def compare_ancestor(base_sha, anchor_sha):
    # Compare immutable commit SHA values: no ambiguous slash-containing
    # branch names or URL encoding; the anchor must CONTAIN this exact tip.
    result = api(repopath(f"compare/{base_sha}...{anchor_sha}"))
    return result.get("behind_by") == 0 and result.get("status") in ("identical", "ahead")


def main():
    if not os.environ.get("GH_TOKEN"):
        raise RuntimeError("Missing ephemeral GitHub Actions token")
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Refusing to delete branches outside GitHub Actions")
    if (os.environ.get("GITHUB_REPOSITORY") != REPO or
        os.environ.get("GITHUB_REF") != "refs/heads/main" or
        os.environ.get("GITHUB_EVENT_NAME") != "push"):
        raise RuntimeError("Guard: one-shot push to repository main required")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8"))
    data = json.loads(MANIFEST.read_text("utf-8"))
    if (data.get("schema") != "ARE-branch-retirement-2026-12-15-v1" or
        data.get("repo") != REPO or
        event.get("before") != data.get("expected_previous_main_sha")):
        raise RuntimeError("Manifest schema, repository, or pre-main SHA changed")
    if os.environ.get("GITHUB_SHA") != event.get("after"):
        raise RuntimeError("Push SHA does not match the authorized cleanup push")
    repo_info = api(repopath(""))
    if repo_info.get("default_branch") != "main":
        raise RuntimeError("Default branch was changed")
    main_branch = branch("main")
    if not main_branch.get("protected") or main_branch["commit"]["sha"] != event["after"]:
        raise RuntimeError("main is unprotected or advanced during cleanup")

    entries = data.get("retire", [])
    keep = set(data.get("preserve", []))
    if (len(entries) != 39 or data.get("expected_deletions") != 39 or
        len(keep) != 18 or "main" not in keep or
        "feedback-attachments" not in keep or
        "ci/limit-wasteful-windows-pr-builds" not in keep or
        data.get("archive_branch") not in keep):
        raise RuntimeError("Unexpected one-shot allowlist or preservation contract")
    names = [e.get("name") for e in entries]
    if (len(set(names)) != len(names) or
        set(names) & keep or
        MAINTENANCE_BRANCH in names):
        raise RuntimeError("Duplicate or protected-by-policy retirement request")
    anchor = branch(data["archive_branch"])
    if anchor["commit"]["sha"] != data["archive_sha"]:
        raise RuntimeError("Historical 0.9 source archive moved")

    # Open PR HEADS and BASES are untouchable, even if an old audit missed one.
    prs_open = api(repopath("pulls?state=open&per_page=100"))
    if len(prs_open) == 100:
        raise RuntimeError("Pagination of open PRs not audited")
    active = {r for p in prs_open for r in (p["base"]["ref"], p["head"]["ref"])}
    if set(names) & active or not active.issubset(keep):
        raise RuntimeError("Branch is still an open PR head/base, or PR changed")

    # Ensure only the expected 39 candidates, 18 preservation refs, and this
    # temporary maintenance PR branch exist. Unexpected branches fail closed.
    existing = api(repopath("branches?per_page=100"))
    if len(existing) == 100:
        raise RuntimeError("Branch list requires pagination")
    known = set(names) | keep | {MAINTENANCE_BRANCH}
    current = {b["name"] for b in existing}
    if not set(names).issubset(current) or not keep.issubset(current):
        raise RuntimeError("Expected historical branch disappeared before cleanup")
    if current - known:
        raise RuntimeError("Unreviewed new branches appeared: " + repr(sorted(current-known)))

    # Verify cleanup PR itself was MERGED into main before deleting its branch.
    recent_prs = api(repopath("pulls?state=closed&per_page=100"))
    maint_prs = [p for p in recent_prs if p["head"]["ref"] == MAINTENANCE_BRANCH
                 and p.get("merged_at") and p.get("merge_commit_sha") == event["after"]]
    if len(maint_prs) != 1:
        raise RuntimeError("Cleanup PR merge not proven at this exact main SHA")
    maint_pr = maint_prs[0]
    if MAINTENANCE_BRANCH in current:
        maintenance_ref = branch(MAINTENANCE_BRANCH)
        if maintenance_ref["commit"]["sha"] != maint_pr["head"]["sha"]:
            raise RuntimeError("Cleanup PR head moved after merge")

    # Strictly validate EACH candidate before the FIRST destructive call.
    validated = []
    for entry in entries:
        name, sha, proof = entry["name"], entry["sha"], entry["proof"]
        if not isinstance(sha, str) or len(sha) != 40:
            raise RuntimeError("Missing full SHA: " + name)
        snap = branch(name)
        if snap.get("protected") or snap["commit"]["sha"] != sha:
            raise RuntimeError("Protected/moved branch: " + name)
        if proof == "ancestor":
            if entry.get("archive_branch") != data["archive_branch"] or not compare_ancestor(sha, data["archive_sha"]):
                raise RuntimeError("Unarchived unique commits: " + name)
        elif proof in ("merged_pr", "superseded_pr", "superseded_maintenance"):
            pr = api(repopath(f"pulls/{entry['pr']}"))
            if (pr["head"]["ref"] != name or pr["head"]["sha"] != sha or
                pr.get("state") != "closed"):
                raise RuntimeError("Changed PR evidence: " + name)
            if proof == "merged_pr":
                if not pr.get("merged_at"):
                    raise RuntimeError("PR was never merged: " + name)
            elif proof == "superseded_pr":
                if pr.get("merged_at") or entry.get("pr") != 103 or entry.get("issue") != 104:
                    raise RuntimeError("Superseded PR evidence changed: " + name)
                issue = api(repopath("issues/104"))
                release = api(repopath("releases/tags/launcher-v1.8.2"))
                if issue.get("state") != "closed" or release.get("draft") or release.get("tag_name") != entry.get("release"):
                    raise RuntimeError("Replacement Launcher release not confirmed")
            else:
                # The first cleanup attempt was merged but its job failed
                # BEFORE any DELETE. Its conflicting follow-up PR #107
                # was CLOSED without merge; exact source patch now lands
                # through this new, clean, reviewed PR from current main.
                if (entry.get("pr") != 107 or name !=
                        "maintenance/retire-obsolete-branches-20261215" or
                        pr.get("merged_at")):
                    raise RuntimeError("Superseded cleanup branch changed")
        else:
            raise RuntimeError("Unrecognized retirement proof type: " + proof)
        validated.append((name, sha))

    print(f"ARE_BRANCH_RETIREMENT_PREFLIGHT_PASS count={len(validated)}")
    sys.stdout.flush()
    deleted = []
    for name, sha in validated:
        # Check again immediately before DELETE; never touch a moved ref.
        snap = branch(name)
        if snap.get("protected") or snap["commit"]["sha"] != sha:
            raise RuntimeError("Ref changed after preflight; halted after: " + repr(deleted))
        api(repopath("git/refs/heads/" + quote(name, safe="/")), method="DELETE")
        deleted.append(name)
        print("DELETED_BRANCH " + name)
        sys.stdout.flush()
    if MAINTENANCE_BRANCH in current:
        snap = branch(MAINTENANCE_BRANCH)
        if snap["commit"]["sha"] != maint_pr["head"]["sha"] or snap.get("protected"):
            raise RuntimeError("Cleanup branch changed; keeping it")
        api(repopath("git/refs/heads/" + quote(MAINTENANCE_BRANCH, safe="/")), method="DELETE")
        print("DELETED_BRANCH " + MAINTENANCE_BRANCH)
    remaining = api(repopath("branches?per_page=100"))
    remaining_names = {b["name"] for b in remaining}
    if remaining_names != keep:
        raise RuntimeError("Post-delete branch set mismatch: " + repr(sorted(remaining_names)))
    print("ARE_BRANCH_RETIREMENT_COMPLETE deleted=39 preserved=18 main_untouched=true")


if __name__ == "__main__":
    main()
