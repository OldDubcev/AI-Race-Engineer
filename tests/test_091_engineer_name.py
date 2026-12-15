"""BUGARE-0068: a new pilot must explicitly name their own engineer.

Uses only a disposable temporary ProfileStore; no real user Data is read.
"""
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import hashlib
import json
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from profiles import ProfileError, ProfileStore
from ui.onboarding_091 import initial_engineer_name


class EngineerNameDefault091Tests(unittest.TestCase):
    def test_first_and_subsequent_profile_start_without_forced_name(self):
        self.assertEqual(initial_engineer_name(None), "")
        with tempfile.TemporaryDirectory() as root:
            store = ProfileStore(Path(root) / "Data")
            with self.assertRaises(ProfileError):
                store.create("Первый пилот", initial_engineer_name(None))
            self.assertEqual(store.list_profiles(), [])
            first = store.create("Первый пилот", "Алекс")
            self.assertEqual(first.engineer_name, "Алекс")
            self.assertEqual(initial_engineer_name(None), "")
            second = store.create("Второй пилот", "Льюис")
            self.assertEqual(second.engineer_name, "Льюис")
            self.assertEqual(store.get(first.profile_id).engineer_name, "Алекс")

    def test_edit_preserves_existing_name_but_does_not_inherit_from_other_pilots(self):
        existing = SimpleNamespace(engineer_name="Владимир")
        self.assertEqual(initial_engineer_name(existing), "Владимир")
        self.assertEqual(initial_engineer_name(None), "")
        another = SimpleNamespace(engineer_name="Александр")
        self.assertEqual(initial_engineer_name(another), "Александр")
        self.assertEqual(initial_engineer_name(existing), "Владимир")

    def test_immutable_084_baseline_is_unchanged(self):
        app = Path(__file__).resolve().parents[1] / 'app'
        signed = json.loads((app / 'version.json').read_text('utf-8'))
        old = (app / 'ui' / 'onboarding.py').read_bytes()
        self.assertEqual(hashlib.sha256(old).hexdigest(),
                         signed['sha256']['ui/onboarding.py'])

    def test_gui_entry_uses_pure_default_policy(self):
        src = (Path(__file__).resolve().parents[1] /
               "app" / "ui" / "onboarding_091.py").read_text("utf-8")
        self.assertIn("eng.insert(0, initial_engineer_name(existing))", src)
        self.assertNotIn("'Владимир' if not profiles", src)


if __name__ == "__main__":
    unittest.main()
