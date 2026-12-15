"""Static safety gates for the ONE-TIME main-branch cleanup manifest.

This test cannot delete anything and never calls GitHub. All destructive
operations are gated again in a GitHub Actions runner after a reviewed merge.
"""
import ast
import json
from pathlib import Path
import re
import unittest

ROOT=Path(__file__).resolve().parents[1]


class OneTimeBranchRetirementTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/"docs"/"maintenance"/"BRANCH_RETIREMENT_2026-12-15.json").read_text("utf-8"))

    def test_exact_pinned_scope_and_no_active_branches(self):
        d=self.data
        self.assertEqual(d["schema"],"ARE-branch-retirement-2026-12-15-v1")
        self.assertEqual(d["repo"],"OldDubcev/AI-Race-Engineer")
        self.assertEqual(d["expected_deletions"],38)
        self.assertEqual(len(d["retire"]),38)
        self.assertEqual(len(d["preserve"]),18)
        self.assertEqual(len({x["name"] for x in d["retire"]}),38)
        self.assertEqual(len(set(d["preserve"])),18)
        self.assertEqual({x["proof"] for x in d["retire"]},
                         {"ancestor","merged_pr","superseded_pr"})
        critical={
            "main","ci/limit-wasteful-windows-pr-builds",
            "feedback-attachments",
            "feature/are-090-candidate-manifest-20261215",
            "feature/are-090-race-control-peloton-fidelity",
            "feature/are-090-image-assets",
        }
        self.assertTrue(critical.issubset(set(d["preserve"])))
        self.assertFalse(critical & {x["name"] for x in d["retire"]})
        for entry in d["retire"]:
            self.assertRegex(entry["sha"],r"^[a-f0-9]{40}$")
            self.assertNotEqual(entry["name"],"main")
            self.assertNotEqual(entry["name"],"feedback-attachments")
        self.assertRegex(d["archive_sha"],r"^[a-f0-9]{40}$")
        self.assertRegex(d["expected_previous_main_sha"],r"^[a-f0-9]{40}$")

    def test_all_destructive_actions_have_live_git_ref_preflight(self):
        script=(ROOT/"ci"/"retire_branches_20261215.py").read_text("utf-8")
        ast.parse(script)
        self.assertIn('if not main_branch.get("protected")',script)
        self.assertIn('if set(names) & active or not active.issubset(keep):',script)
        self.assertIn('if snap.get("protected") or snap["commit"]["sha"] != sha:',script)
        self.assertIn('if proof == "ancestor":',script)
        self.assertIn('if not pr.get("merged_at"):',script)
        self.assertIn('event.get("before") != data.get("expected_previous_main_sha")',script)
        self.assertIn('MAINTENANCE_BRANCH',script)
        self.assertIn('method="DELETE"',script)
        self.assertIn('compare_ancestor(sha, data["archive_sha"])',script)
        self.assertIn("GH_TOKEN",script)
        self.assertIn('return f"/repos/{REPO}" + ("/" + suffix if suffix else "")',script)

    def test_deletion_only_after_authorized_reviewed_main_push(self):
        workflow=(ROOT/".github"/"workflows"/"branch-retirement-once-20261215.yml").read_text("utf-8")
        self.assertIn("branches: [main]",workflow)
        self.assertIn("'docs/maintenance/BRANCH_RETIREMENT_2026-12-15.json'",workflow)
        self.assertIn("contents: write",workflow)
        self.assertIn("python ci/retire_branches_20261215.py",workflow)
        self.assertNotIn("pull_request:",workflow)
        self.assertNotIn("workflow_dispatch:",workflow)


if __name__=="__main__":
    unittest.main()
