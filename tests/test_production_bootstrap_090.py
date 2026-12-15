"""Offline checks for the 0.9 candidate bootstrap; never start Tk or UDP."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

PATH = Path(__file__).resolve().parents[1] / "app" / "production_bootstrap_090.py"
spec = importlib.util.spec_from_file_location("production_bootstrap_090", PATH)
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


class Bootstrap090Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write(self, version, product="AI Race Engineer"):
        (self.root / "version.json").write_text(
            json.dumps({"version": version, "product": product}), encoding="utf-8")

    def test_current_084_metadata_blocks_before_start(self):
        self.write("0.8.4")
        with self.assertRaisesRegex(RuntimeError, "requires 0.9.x"):
            bootstrap.validate_version(self.root)

    def test_090_metadata_allows_candidate(self):
        self.write("0.9.0")
        self.assertEqual(bootstrap.validate_version(self.root), "0.9.0")

    def test_unexpected_product_blocks(self):
        self.write("0.9.0", "Other")
        with self.assertRaisesRegex(RuntimeError, "Unexpected application"):
            bootstrap.validate_version(self.root)

    def test_single_canonical_root_for_new_install(self):
        root = bootstrap.data_directory(self.root)
        self.assertEqual(root, self.root / "AI Race Engineer" / "Data")
        self.assertEqual(bootstrap.select_data_directory(self.root), root)
        self.assertFalse(root.exists())
        self.assertFalse(bootstrap.legacy_data_directory(self.root).exists())


if __name__ == "__main__":
    unittest.main()
