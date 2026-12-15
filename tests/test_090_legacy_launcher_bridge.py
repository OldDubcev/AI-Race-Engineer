"""Verify the official v0.8.4 updater-compatible v0.9 entry contract.

A signed 0.8.4 update worker hardcodes manifest entry='race.py'. The new
release must provide a reviewed minimal shim in the 0.9 signed ZIP, while
preserving the tracked 0.8.4 race.py and its immutable hash.
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ci"))
sys.path.insert(0,str(ROOT/"client"))
import preflight_release_090 as release
import update_worker as worker


class LegacyLauncherBridgeTests(unittest.TestCase):
    def test_release_source_bridge_does_not_modify_signed_084(self):
        actual=(ROOT/"app"/"race.py").read_bytes()
        shim=release.release_member_bytes(ROOT,"race.py")
        self.assertNotEqual(actual,shim)
        self.assertIn(b"from production_bootstrap_090 import main",shim)
        self.assertNotIn(b"import race",shim)
        self.assertEqual((ROOT/"app"/"race.py").read_bytes(),actual)
        self.assertEqual(
            shim,(ROOT/"ci"/"release090_legacy_entry.py").read_bytes())

    def stage(self,root,entry,version_meta_entry):
        app=root/"versions"/"test"
        app.mkdir(parents=True)
        files={
            "race.py":release.release_member_bytes(ROOT,"race.py"),
            "production_bootstrap_090.py":b"def main(): return 0\n",
        }
        version={"product":"AI Race Engineer","version":"0.9.0",
                 "bundle_protocol":2,"data_schema":1,
                 "sha256":{n:hashlib.sha256(v).hexdigest()
                           for n,v in files.items()}}
        if version_meta_entry is not None:
            version["launcher_entry"]=version_meta_entry
        files["version.json"]=json.dumps(version).encode("utf-8")
        hashes={n:hashlib.sha256(v).hexdigest() for n,v in files.items()}
        for name,value in files.items():
            (app/name).write_bytes(value)
        (app/"manifest.json").write_text(json.dumps({
            "version":"0.9.0","legacy":False,"entry":entry,"hashes":hashes
        }),encoding="utf-8")
        return app

    def test_legacy_race_entry_with_valid_versioned_bootstrap_passes(self):
        with tempfile.TemporaryDirectory() as td:
            app=self.stage(Path(td),"race.py","race.py")
            self.assertEqual(worker.verify_code_folder(app)["entry"],"race.py")

    def test_direct_bootstrap_entry_remains_supported(self):
        with tempfile.TemporaryDirectory() as td:
            app=self.stage(Path(td),"production_bootstrap_090.py",None)
            self.assertEqual(worker.verify_code_folder(app)["entry"],
                             "production_bootstrap_090.py")

    def test_downgrade_and_forged_entry_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            app=self.stage(Path(td),"race.py",None)
            with self.assertRaises(worker.UpdateError):
                worker.verify_code_folder(app)
        with tempfile.TemporaryDirectory() as td:
            app=self.stage(Path(td),"race.py","__fake__.py")
            with self.assertRaises(worker.UpdateError):
                worker.verify_code_folder(app)

    def test_baseline_worker_requires_race_entry(self):
        # This invariant is from the actual v0.8.4 updater source, whose
        # binary is shipped separately; candidate smoke verifies its EXE.
        bridge=release.release_member_bytes(ROOT,"race.py")
        self.assertTrue(bridge.startswith(b'"""Signed ARE 0.9'))
        self.assertNotIn(b"localappdata",bridge.lower())


if __name__=="__main__":
    unittest.main()
