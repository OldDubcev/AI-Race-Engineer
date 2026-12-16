"""Launcher 1.8.3 signed binary update protocol — no network or user Data."""
import base64
import hashlib
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))
import launcher_binary_update as updater


class LauncherBinary183Tests(unittest.TestCase):
    def setUp(self):
        self.private = Ed25519PrivateKey.generate()
        self.trust = {
            "primary": self.private.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw
            )
        }
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def archive_bytes(self, files=None):
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
            for name, value in (files or {
                "AI Race Launcher/AI Race Launcher.exe": b"SYNTHETIC EXE",
                "AI Race Launcher/_internal/qt.dll": b"synthetic DLL",
            }).items():
                z.writestr(name, value)
        return output.getvalue()

    def signed(self, data=None, version="1.8.3", **updates):
        payload = data if data is not None else self.archive_bytes()
        manifest = {
            "schema": updater.SCHEMA,
            "product": "AI Race Launcher",
            "tag": "launcher-v" + version,
            "filename": updater.archive_name(version),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "size": len(payload),
            "key_id": "primary",
            "platform": "windows-x64",
            "notes": "Synthetic launcher release for sandbox regression tests",
        }
        manifest.update(updates)
        envelope = {
            "signed": manifest,
            "signature": base64.b64encode(
                self.private.sign(updater.canonical(manifest))
            ).decode("ascii"),
        }
        return payload, json.dumps(envelope).encode(), manifest

    def test_signed_manifest_valid_and_tampering_rejected(self):
        payload, raw, signed = self.signed()
        self.assertEqual(
            updater.verify_manifest(raw, self.trust, "launcher-v1.8.3"), signed
        )
        self.assertEqual(updater.parse_version("1.8.3"), (1, 8, 3))
        self.assertEqual(updater.archive_name("2.0.0"), "AI-Race-Launcher-v2.0.0-Windows.zip")
        self.assertRaises(updater.LauncherUpdateError, updater.parse_version, "01.8.3")
        self.assertRaises(
            updater.LauncherUpdateError,
            updater.verify_manifest, raw, self.trust, "launcher-v1.8.4"
        )
        altered = json.loads(raw)
        altered["signed"]["notes"] = "attacker controls release notes"
        with self.assertRaises(updater.LauncherUpdateError):
            updater.verify_manifest(json.dumps(altered).encode(), self.trust, "launcher-v1.8.3")
        with self.assertRaises(updater.LauncherUpdateError):
            updater.verify_manifest(raw, {"primary": b"\x00" * 32}, "launcher-v1.8.3")

    def test_unsigned_sha256_cannot_authenticate_launcher(self):
        payload, raw, _ = self.signed()
        manifest = json.loads(raw)
        manifest["signature"] = base64.b64encode(b"\x00" * 64).decode()
        with self.assertRaises(updater.LauncherUpdateError):
            updater.verify_manifest(json.dumps(manifest).encode(), self.trust, "launcher-v1.8.3")
        with self.assertRaises(updater.LauncherUpdateError):
            updater.verify_manifest(b'{"sha256":"abc"}', self.trust, "launcher-v1.8.3")

    def test_select_latest_valid_launcher_release_without_app_releases(self):
        def release(v, draft=False, prerelease=False):
            tag = "launcher-v" + v
            return {
                "tag_name": tag, "draft": draft, "prerelease": prerelease,
                "assets": [{
                    "name": n,
                    "browser_download_url": (
                        f"https://github.com/{updater.REPOSITORY}/releases/download/{tag}/{n}"
                    ),
                } for n in (updater.MANIFEST_NAME, updater.archive_name(v))],
            }
        records = [
            {"tag_name": "v0.9.0", "assets": []},
            release("1.8.3"), release("1.8.4", prerelease=True),
            release("2.0.0", draft=True),
            release("1.8.2"),
        ]
        self.assertEqual(
            updater.pick_newer_release("1.8.2", records)["tag_name"],
            "launcher-v1.8.3",
        )
        self.assertIsNone(updater.pick_newer_release("1.8.3", records))
        modified = release("1.8.3")
        modified["assets"][0]["browser_download_url"] = "https://evil.example/manifest"
        with self.assertRaises(updater.LauncherUpdateError):
            updater.release_assets(modified)

    def test_download_and_stage_verifies_bytes_before_any_changes(self):
        package, raw, signed = self.signed()
        signed = updater.verify_manifest(raw, self.trust, "launcher-v1.8.3")
        downloaded = updater.download_verified(
            signed, "unused-url", self.root / "incoming.zip",
            reader=lambda url, max_bytes: package,
        )
        self.assertEqual(downloaded.read_bytes(), package)
        checked = []
        exe = updater.stage_runtime(
            signed, downloaded, self.root / "launcher-runtimes",
            check=lambda path: checked.append(path),
        )
        self.assertEqual(checked, [exe])
        self.assertTrue(exe.is_file())
        self.assertEqual(exe.name, "AI Race Launcher.exe")
        self.assertEqual(exe.read_bytes(), b"SYNTHETIC EXE")
        (self.root / "Data" / "recordings").mkdir(parents=True)
        (self.root / "Data" / "recordings" / "private.sqlite").write_bytes(b"untouched")
        with self.assertRaises(updater.LauncherUpdateError):
            updater.stage_runtime(signed, downloaded, self.root / "launcher-runtimes", check=lambda p: None)
        self.assertEqual(
            (self.root / "Data" / "recordings" / "private.sqlite").read_bytes(),
            b"untouched",
        )

    def test_broken_healthcheck_rolls_back_only_new_staging(self):
        package, raw, signed = self.signed()
        archive = self.root / "signed.zip"
        archive.write_bytes(package)
        with self.assertRaisesRegex(RuntimeError, "test failure"):
            updater.stage_runtime(
                signed, archive, self.root / "runtimes",
                check=lambda exe: (_ for _ in ()).throw(RuntimeError("test failure")),
            )
        self.assertFalse((self.root / "runtimes" / "launcher-v1.8.3").exists())

    def test_zip_traversal_and_duplicate_case_and_symlink_rejected(self):
        unsafe = [
            {"AI Race Launcher/AI Race Launcher.exe": b"ok",
             "AI Race Launcher/../Data/registry.sqlite": b"private"},
            {"AI Race Launcher/AI Race Launcher.exe": b"ok",
             "AI Race Launcher/ai race launcher.exe": b"duplicate"},
            {"AI Race Launcher/AI Race Launcher.exe": b"ok",
             "Other/App.exe": b"unknown root"},
        ]
        for i, files in enumerate(unsafe):
            package, raw, signed = self.signed(self.archive_bytes(files))
            archive = self.root / f"bad{i}.zip"
            archive.write_bytes(package)
            with self.subTest(case=i), self.assertRaises(updater.LauncherUpdateError):
                updater.unpack_verified(signed, archive, self.root / f"unpacked{i}")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("AI Race Launcher/AI Race Launcher.exe", b"ok")
            info = zipfile.ZipInfo("AI Race Launcher/sneaky.dll")
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, "not-a-real-dll")
        package, raw, signed = self.signed(buf.getvalue())
        archive = self.root / "symlink.zip"
        archive.write_bytes(package)
        with self.assertRaises(updater.LauncherUpdateError):
            updater.unpack_verified(signed, archive, self.root / "bad-link")

    def test_hash_mismatch_never_extracts_and_does_not_destroy_old_version(self):
        package, raw, signed = self.signed()
        saved = self.root / "incoming.zip"
        saved.write_bytes(package + b"attacker")
        previous = self.root / "runtime" / "launcher-v1.8.2"
        previous.mkdir(parents=True)
        old_file = previous / "AI Race Launcher.exe"
        old_file.write_bytes(b"working previous version")
        with self.assertRaises(updater.LauncherUpdateError):
            updater.stage_runtime(signed, saved, self.root / "runtime", check=lambda p: None)
        self.assertEqual(old_file.read_bytes(), b"working previous version")


if __name__ == "__main__":
    unittest.main()
