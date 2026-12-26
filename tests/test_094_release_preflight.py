"""Release owner acceptance must match immutable candidate source trees."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ci"))
from preflight_release_094 import assert_acceptance, PINNED_DIRS


class Release094PreflightTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.gate=json.loads((ROOT/"docs/ARE_094_RELEASE_ACCEPTANCE.json").read_text("utf-8"))
        self.path=self.root/"docs/ARE_094_RELEASE_ACCEPTANCE.json"
        self.path.parent.mkdir()
        (self.path.parent/"release-notes").mkdir()
        (self.path.parent/"release-notes/v0.9.4.md").write_text("Review notes. "*50,encoding="utf-8")

    def check(self, altered=None, untracked=""):
        self.path.write_text(json.dumps(self.gate),encoding="utf-8")
        def command(args,**kwargs):
            if args[1]=="rev-parse":
                name=args[-1].split(":")[1]
                return ("0"*40 if name==altered else self.gate["reviewed_source_trees"][name])+"\n"
            return untracked
        with patch("preflight_release_094.subprocess.check_output",side_effect=command), patch("preflight_release_094.subprocess.run"):
            return assert_acceptance(self.root)

    def test_owner_accepted_and_all_trees_match(self):
        self.assertEqual(set(self.gate["reviewed_source_trees"]),PINNED_DIRS)
        self.assertEqual(self.check(),self.gate)

    def test_missing_approval_and_failed_qa_block(self):
        self.gate["owner_release_approved"]=False
        with self.assertRaisesRegex(RuntimeError,"owner acceptance"):
            self.check()
        self.gate["owner_release_approved"]=True
        self.gate["qa"]["QA-10"]="FAIL"
        with self.assertRaisesRegex(RuntimeError,"owner acceptance"):
            self.check()

    def test_source_change_and_untracked_files_block(self):
        with self.assertRaisesRegex(RuntimeError,"Owner-reviewed source changed"):
            self.check(altered="app")
        with self.assertRaisesRegex(RuntimeError,"Unexpected untracked"):
            self.check(untracked="app/extra.py")
