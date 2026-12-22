"""One-shot repository-owned, exact-SHA branch retirement.
Only executes from the authorized main push and never touches tags, releases,
assets, protected refs, open PR branches, or feedback attachments.
"""
import json
import os
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

REPO = "OldDubcev/AI-Race-Engineer"
MANIFEST = Path(__file__).resolve().parents[1] / "docs/maintenance/BRANCH_RETIREMENT_2026-12-22.json"
PREFIX = "/repos/" + REPO


def api(path, method="GET"):
    req = Request("https://api.github.com" + PREFIX + path, method=method,
                  headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                           "Accept": "application/vnd.github+json",
                           "X-GitHub-Api-Version": "2022-11-28",
                           "User-Agent": "ARE-post-093-branch-audit"})
    with urlopen(req, timeout=30) as resp:
        body = resp.read()
        return json.loads(body) if body else None


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def branch(name):
    return api("/branches/" + quote(name, safe="/"))


def ancestor(base, head):
    r = api("/compare/" + base + "..." + head + "?per_page=1")
    return r.get("behind_by") == 0 and r.get("status") in ("identical", "ahead")


def list_branches():
    rows = api("/branches?per_page=100")
    require(len(rows) < 100, "Unexpected pagination")
    return {x["name"]: x for x in rows}


def open_heads():
    rows = api("/pulls?state=open&per_page=100")
    require(len(rows) < 100, "Unexpected PR pagination")
    return {p[k]["ref"] for p in rows for k in ("head", "base")}


def main():
    require(os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("GITHUB_REPOSITORY") == REPO
            and os.environ.get("GITHUB_EVENT_NAME") == "push"
            and os.environ.get("GITHUB_REF") == "refs/heads/main", "Wrong event/repository")
    d = json.loads(MANIFEST.read_text("utf-8"))
    ev = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8"))
    require(d.get("schema") == "ARE-branch-retirement-2026-12-22-v1"
            and d.get("repo") == REPO
            and d["expected_previous_main_sha"] == "1522235b507da39407058645ec8b9a43fd8a6450"
            and ev["before"] == d["expected_previous_main_sha"]
            and ev["after"] == os.environ["GITHUB_SHA"], "Not the authorized one-shot push")
    require(api("").get("default_branch") == "main", "Default branch changed")
    current = list_branches()
    anchor = d["archive_anchor"]
    entries = d["retire"]
    keep = {x["name"]: x for x in d["keep"]}
    names = {x["name"] for x in entries}
    maint = d["maintenance_branch"]
    require(len(entries) == len(names) == 48 and len(keep) == 16
            and not names.intersection(keep) and maint not in names
            and {"main", "feedback-attachments", anchor["name"]}.issubset(keep), "Invalid manifest")
    require(set(current) == names.union(keep, {maint}) or set(current) == names.union(keep),
            "Branch set changed; review again")
    require(current["main"].get("protected") and current["main"]["commit"]["sha"] == ev["after"],
            "main moved/unprotected")
    for n, x in keep.items():
        if n != "main":
            require(current[n]["commit"]["sha"] == x["sha"], "Preserved ref moved: " + n)
    require(not names.intersection(open_heads()), "Candidate used by open PR")
    require(current[anchor["name"]]["commit"]["sha"] == anchor["sha"], "Archive moved")
    closed = api("/pulls?state=closed&per_page=100")
    audit = [p for p in closed if p["head"]["ref"] == maint and p.get("merged_at")
             and p.get("merge_commit_sha") == ev["after"] and p["base"]["ref"] == "main"]
    require(len(audit) == 1, "Review merge not proven")
    for x in entries:
        n = x["name"]
        b = current[n]
        require(not b.get("protected") and b["commit"]["sha"] == x["sha"], "Changed/protected: " + n)
        if x["proof"] == "merged_pr":
            p = api("/pulls/" + str(x["pr"]))
            require(p.get("merged") and p["base"]["ref"] == "main" and p["head"]["ref"] == n
                    and p["head"]["sha"] == x["sha"] and p["merge_commit_sha"] == x["merged_sha"]
                    and ancestor(x["merged_sha"], ev["after"]), "Merge proof failed: " + n)
        else:
            require(x["proof"] == "archive_ancestor" and x["archive_sha"] == anchor["sha"]
                    and ancestor(x["sha"], anchor["sha"]), "Archive proof failed: " + n)
    # All checks above precede the first DELETE. Re-check each live ref and open PR
    # list just before deletion; stop on drift rather than deleting anything else.
    if maint in current:
        require(not current[maint].get("protected")
                and current[maint]["commit"]["sha"] == audit[0]["head"]["sha"]
                and maint not in open_heads(), "Maintenance ref changed")
        entries = entries + [{"name": maint, "sha": audit[0]["head"]["sha"]}]
    for x in entries:
        n = x["name"]
        b = branch(n)
        require(not b.get("protected") and b["commit"]["sha"] == x["sha"]
                and n not in open_heads(), "Ref or PR drift: " + n)
        require(branch("main")["commit"]["sha"] == ev["after"], "main advanced")
        api("/git/refs/heads/" + quote(n, safe="/"), method="DELETE")
        print("Retired", n, x["sha"], flush=True)
    require(set(list_branches()) == set(keep), "Final ref list mismatch")
    print("ARE_POST_093_RETIREMENT_COMPLETE deleted=%d preserved=%d" % (len(entries), len(keep)))


if __name__ == "__main__":
    main()
