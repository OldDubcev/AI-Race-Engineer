"""Contract tests for the future CI path router; no GitHub runners needed."""
import subprocess
import unittest
from unittest.mock import patch

from ci.ci_change_scope import classify_paths, changed_paths, main


class ChangeScopeTests(unittest.TestCase):
    def test_markdown_only(self):
        result = classify_paths(["README.md", "docs/guide.mdx"])
        self.assertFalse(result.frozen_needed)
        self.assertEqual("markdown-only", result.classification)

    def test_docs_release_json_must_build(self):
        self.assertTrue(classify_paths(["docs/ARE_090_RELEASE_ACCEPTANCE.json"]).frozen_needed)

    def test_workflow_and_source_must_build(self):
        for path in (".github/workflows/tests.yml", "app/race.py",
                     "assets/car-top.png", "client/launcher_host.py"):
            with self.subTest(path=path):
                self.assertTrue(classify_paths(["README.md", path]).frozen_needed)

    def test_empty_changes_fail_closed(self):
        self.assertTrue(classify_paths([]).frozen_needed)

    def test_suspicious_paths_fail_closed(self):
        for path in ("../README.md", "/tmp/README.md", "foo\\bar.md",
                     "oops\nREADME.md", "", "README.md\x00bad"):
            with self.subTest(path=repr(path)):
                self.assertTrue(classify_paths([path]).frozen_needed)

    def test_non_string_fails_closed(self):
        self.assertTrue(classify_paths([None]).frozen_needed)

    def test_git_refs_are_fixed_shas(self):
        with self.assertRaises(ValueError):
            changed_paths("main", "HEAD")

    @patch("ci.ci_change_scope.subprocess.run")
    def test_name_only_nul_is_stable(self, run):
        run.return_value.stdout = b"README.md\0docs/a.md\0"
        base, head = "a" * 40, "b" * 40
        self.assertEqual(["README.md", "docs/a.md"], changed_paths(base, head))
        args = run.call_args.args[0]
        self.assertEqual(["git", "diff", "--name-only", "-z", base, head, "--"], args)
        self.assertTrue(run.call_args.kwargs["check"])

    @patch("ci.ci_change_scope.subprocess.run")
    def test_git_error_propagates_to_fail_closed_handler(self, run):
        run.side_effect = subprocess.CalledProcessError(1, "git")
        with self.assertRaises(subprocess.CalledProcessError):
            changed_paths("a" * 40, "b" * 40)


if __name__ == "__main__":
    unittest.main()
