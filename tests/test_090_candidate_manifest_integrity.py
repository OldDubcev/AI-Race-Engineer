import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))
sys.path.insert(0, str(ROOT / "app"))
from build_windows_candidate_090 import validate_candidate_metadata


class CandidateManifestIntegrityTests(unittest.TestCase):
    def test_missing_and_wrong_hashes_block_build(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            app = root / "app"
            app.mkdir()
            names = ("storage.py", "bug_reports.py", "profiles.py",
                     "production_bootstrap_090.py", "g1_integrated_host_090.py")
            hashes = {}
            for name in names:
                (app / name).write_text(name, encoding="utf-8")
                hashes[name] = hashlib.sha256(name.encode()).hexdigest()
            def write(members):
                (app / "version.json").write_text(json.dumps({
                    "product": "AI Race Engineer", "version": "0.9.0",
                    "sha256": members}), encoding="utf-8")
            write({"storage.py": hashes["storage.py"]})
            with self.assertRaisesRegex(RuntimeError, "missing required modules"):
                validate_candidate_metadata(root)
            write(dict(hashes, **{"storage.py": "0" * 64}))
            with self.assertRaisesRegex(RuntimeError, "hash mismatch"):
                validate_candidate_metadata(root)
            write(hashes)
            self.assertEqual(validate_candidate_metadata(root), "0.9.0")


if __name__ == "__main__":
    unittest.main()
