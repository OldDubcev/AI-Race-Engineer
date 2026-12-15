"""ARE 0.9.1: one LOCALAPPDATA root on clean install, no silent data migration.

All files are disposable test fixtures under TemporaryDirectory: never read a
real user profile, signed release directory, or Windows LOCALAPPDATA.
"""
import hashlib
import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "bootstrap_data_root_regression_091", ROOT / "app" / "production_bootstrap_090.py")
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


class LocalAppDataRoot091Tests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.base = pathlib.Path(self.home.name)
        self.canonical = self.base / "AI Race Engineer" / "Data"
        self.legacy = self.base / "AI Race Engineer 0.9" / "AI Race Engineer" / "Data"

    def test_clean_install_does_not_create_versioned_root(self):
        self.assertEqual(bootstrap.data_directory(self.base), self.canonical)
        self.assertEqual(bootstrap.select_data_directory(self.base), self.canonical)
        self.assertFalse(self.canonical.exists())
        self.assertFalse(self.legacy.parent.parent.exists())
        self.canonical.mkdir(parents=True)
        (self.canonical / "registry.sqlite").write_bytes(b"synthetic-new")
        self.assertEqual(bootstrap.select_data_directory(self.base), self.canonical)
        self.assertFalse(self.legacy.parent.parent.exists())

    def test_populated_090_profile_is_not_relocated_or_overwritten(self):
        self.legacy.mkdir(parents=True)
        profile = self.legacy / "registry.sqlite"
        records = self.legacy / "recordings"
        records.mkdir()
        race = records / "simulated.sqlite"
        profile.write_bytes(b"legacy registry synthetic bytes")
        race.write_bytes(b"legacy replay synthetic bytes")
        original = {p: hashlib.sha256(p.read_bytes()).digest()
                    for p in (profile, race)}
        self.assertEqual(bootstrap.select_data_directory(self.base), self.legacy)
        self.assertFalse(self.canonical.exists())
        self.assertEqual({p: hashlib.sha256(p.read_bytes()).digest()
                          for p in original}, original)

    def test_both_roots_with_data_preserves_legacy_owner_without_merge(self):
        self.canonical.mkdir(parents=True)
        self.legacy.mkdir(parents=True)
        (self.canonical / "registry.sqlite").write_bytes(b"canonical")
        (self.legacy / "registry.sqlite").write_bytes(b"legacy")
        self.assertEqual(bootstrap.select_data_directory(self.base), self.legacy)
        self.assertEqual((self.canonical / "registry.sqlite").read_bytes(),
                         b"canonical")
        self.assertEqual((self.legacy / "registry.sqlite").read_bytes(),
                         b"legacy")

    def test_empty_legacy_scaffolding_does_not_shadow_clean_install(self):
        self.legacy.mkdir(parents=True)
        self.assertEqual(bootstrap.select_data_directory(self.base), self.canonical)
        self.assertFalse(self.canonical.exists())

    def test_recovery_artifact_or_recordings_without_registry_keep_legacy(self):
        self.legacy.mkdir(parents=True)
        (self.legacy / "registry.sqlite-journal").write_bytes(b"pending")
        self.assertEqual(bootstrap.select_data_directory(self.base), self.legacy)

    def test_legacy_symlink_is_rejected_without_data_exposure(self):
        target = self.base / "external"
        target.mkdir()
        try:
            self.legacy.parent.mkdir(parents=True)
            self.legacy.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation unavailable")
        with self.assertRaisesRegex(RuntimeError, "Unsafe legacy"):
            bootstrap.select_data_directory(self.base)
        self.assertFalse(self.canonical.exists())


if __name__ == "__main__":
    unittest.main()
