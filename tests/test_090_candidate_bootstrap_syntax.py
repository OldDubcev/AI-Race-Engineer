"""Catch literal newline escape regressions in the candidate bootstrap."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CandidateBootstrapSyntaxTests(unittest.TestCase):
    def test_bootstrap_parses_and_contains_import_probe(self):
        source = (ROOT / "app" / "production_bootstrap_090.py").read_text("utf-8")
        tree = ast.parse(source)
        self.assertIn("--probe-imports", source)
        self.assertIn("ARE_090_FROZEN_IMPORTS_OK", source)
        self.assertTrue(any(isinstance(n, ast.FunctionDef) and n.name == "main"
                            for n in tree.body))


if __name__ == "__main__":
    unittest.main()
