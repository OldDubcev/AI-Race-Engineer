"""1.8.3 packaging/signature contract regressions with synthetic local keys."""
import base64
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))
sys.path.insert(0, str(ROOT / "ci"))
import launcher_binary_update as updater
from sign_launcher_binary import signed_manifest


class Launcher183SignerTests(unittest.TestCase):
    def test_ephemeral_signer_matches_frozen_public_trust_protocol(self):
        private = Ed25519PrivateKey.generate()
        bytes_private = private.private_bytes(
            serialization.Encoding.Raw,
            serialization.PrivateFormat.Raw,
            serialization.NoEncryption(),
        )
        public = private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw,
        )
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / updater.archive_name("1.8.3")
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("AI Race Launcher/AI Race Launcher.exe", b"test exe")
            manifest = signed_manifest(archive, "1.8.3", bytes_private, public, "test signed release")
            self.assertEqual(
                updater.verify_manifest(manifest, {"primary": public}, "launcher-v1.8.3")["filename"],
                archive.name,
            )
            with self.assertRaises(RuntimeError):
                signed_manifest(archive, "1.8.3", bytes_private, b"\x00" * 32, "bad key")
            with self.assertRaises(RuntimeError):
                signed_manifest(archive, "1.8.4", bytes_private, public, "wrong filename")

    def test_builder_never_regresses_to_182_resource(self):
        source = (ROOT / "ci" / "build_windows_launcher_183.py").read_text(encoding="utf-8")
        self.assertIn('VERSION = "1.8.3"', source)
        self.assertIn('launcher_binary_update', source)
        self.assertIn("launcher_182_command()", source)
        self.assertIn("verify_assets(ROOT)", source)
        self.assertIn("verify_race_visuals(ROOT)", source)
        manifest = json.loads((ROOT / "release" / "launcher-183.json").read_text("utf-8"))
        self.assertEqual(manifest["launcher_version"], "1.8.3")
        self.assertEqual(manifest["launcher_tag"], "launcher-v1.8.3")
        self.assertTrue(manifest["signed_app_assets_unchanged"])
        self.assertEqual(manifest["self_update_manifest"], "launcher-release.json")
        self.assertEqual(manifest["requires_manual_first_upgrade_from"], "launcher-v1.8.2")


if __name__ == "__main__":
    unittest.main()
