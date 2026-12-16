"""Integration regressions for host-owned Launcher EXE updates.

Never opens Tk, downloads, runs PowerShell or touches real Desktop/AppData.
"""
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))
import launcher_binary_update as binary
import launcher_host as host


class HostOwnedUpdateTests(unittest.TestCase):
    def test_embedded_identity_gates_helper_to_183_only(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "launcher-183.json"
            f.write_text(json.dumps({
                "schema": "ARE-LAUNCHER-183-v1",
                "launcher_version": "1.8.3",
                "launcher_tag": "launcher-v1.8.3",
            }), encoding="utf-8")
            with mock.patch.object(host.sys, "frozen", True, create=True), \
                 mock.patch.object(host, "packaged_source", return_value=f):
                self.assertEqual(host._launcher_183_identity(), "1.8.3")
                f.write_text('{"launcher_version":"1.8.2"}', encoding="utf-8")
                self.assertIsNone(host._launcher_183_identity())
            with mock.patch.object(host.sys, "frozen", False, create=True), \
                 mock.patch.object(host, "packaged_source") as source:
                self.assertIsNone(host._launcher_183_identity())
                source.assert_not_called()

    def test_host_spawns_windowless_helper_but_never_selfupdates_healthcheck(self):
        with mock.patch.object(host, "_launcher_183_identity", return_value="1.8.3"), \
             mock.patch.object(host.sys, "executable", "AI Race Launcher.exe"), \
             mock.patch.object(host.os, "name", "nt"), \
             mock.patch.object(host.pathlib, "Path", side_effect=lambda x: Path(x)), \
             mock.patch("subprocess.CREATE_NO_WINDOW", 0x08000000, create=True), \
             mock.patch("subprocess.Popen") as run:
            host._spawn_launcher_update_check()
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0],
                         ["AI Race Launcher.exe", "--check-launcher-update"])
        self.assertEqual(run.call_args.kwargs["creationflags"], 0x08000000)
        self.assertTrue(run.call_args.kwargs["close_fds"])
        with mock.patch.object(host, "_launcher_183_identity", return_value=None), \
             mock.patch("subprocess.Popen") as run:
            host._spawn_launcher_update_check()
            run.assert_not_called()

    def test_frozen_host_cli_checker_is_independent_of_manager(self):
        src=(ROOT/"client"/"launcher_host.py").read_text(encoding="utf-8")
        self.assertIn("if args==['--check-launcher-update']:", src)
        self.assertIn("_spawn_launcher_update_check()", src)
        self.assertIn("return _run_manager([])", src)
        self.assertIn("BASE / \"launcher-runtimes\"", src)
        self.assertNotIn("subprocess.Popen(command,shell=True", src)

    def test_no_download_before_consent_and_no_shortcut_before_healthcheck(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        import hashlib
        import io
        import zipfile
        private=Ed25519PrivateKey.generate()
        public=private.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw
        )
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)
            key_file=base/"trusted.json"
            key_file.write_text(json.dumps({"primary":base64.b64encode(public).decode()}))
            output=io.BytesIO()
            with zipfile.ZipFile(output, "w") as z:
                z.writestr("AI Race Launcher/AI Race Launcher.exe", b"fake")
            data=output.getvalue()
            signed={
                "schema":binary.SCHEMA,"product":"AI Race Launcher",
                "tag":"launcher-v1.8.4",
                "filename":binary.archive_name("1.8.4"),
                "sha256":hashlib.sha256(data).hexdigest(),"size":len(data),
                "key_id":"primary","platform":"windows-x64","notes":"safe update"
            }
            envelope=json.dumps({
                "signed":signed,
                "signature":base64.b64encode(private.sign(binary.canonical(signed))).decode()
            }).encode()
            tag=signed["tag"]
            archive_url=f"https://github.com/{binary.REPOSITORY}/releases/download/{tag}/{signed['filename']}"
            manifest_url=f"https://github.com/{binary.REPOSITORY}/releases/download/{tag}/{binary.MANIFEST_NAME}"
            index_url=f"https://api.github.com/repos/{binary.REPOSITORY}/releases?per_page=50"
            releases=[{"tag_name":tag,"draft":False,"prerelease":False,"assets":[
                {"name":binary.MANIFEST_NAME,"browser_download_url":manifest_url},
                {"name":signed["filename"],"browser_download_url":archive_url},
            ]}]
            requests=[]
            def fetch(url, limit):
                requests.append(url)
                return {index_url:json.dumps(releases).encode(),
                        manifest_url:envelope,archive_url:data}[url]
            with mock.patch.object(binary, "download_verified", wraps=binary.download_verified), \
                 mock.patch.object(binary, "stage_runtime", wraps=binary.stage_runtime):
                self.assertEqual(binary.prepare_user_update(
                    "1.8.3",key_file,base/"runtimes",fetcher=fetch,
                    confirm=lambda v,notes:False,
                    shortcut_switch=lambda p: self.fail("Switch without consent")
                ),"declined")
            self.assertEqual(requests,[index_url,manifest_url])
            self.assertFalse((base/"runtimes").exists())
            switched=[]
            checked=[]
            outcome=binary.prepare_user_update(
                "1.8.3",key_file,base/"runtimes",fetcher=fetch,
                confirm=lambda v,notes:True,
                stage_check=lambda path:checked.append(path),
                shortcut_switch=lambda path:switched.append(path),
            )
            self.assertEqual(outcome,"updated")
            self.assertEqual(checked,switched)
            self.assertTrue(switched[0].is_file())
            self.assertFalse((base/"runtimes"/".downloads"/signed["filename"]).exists())

    def test_switch_requires_windows_and_never_changes_user_data(self):
        with tempfile.TemporaryDirectory() as td:
            exe=Path(td)/"AI Race Launcher.exe"
            exe.write_bytes(b"fake binary")
            with mock.patch.object(binary.os,"name","nt"), \
                 mock.patch.object(binary, "Path", side_effect=lambda x: exe), \
                 mock.patch.object(binary.subprocess, "CREATE_NO_WINDOW",0x08000000,create=True), \
                 mock.patch.object(binary.subprocess, "run") as run:
                binary.activate_desktop_shortcut(exe)
                self.assertIn("-WindowStyle",run.call_args.args[0])
                self.assertEqual(run.call_args.kwargs["creationflags"],0x08000000)
                self.assertTrue(run.call_args.kwargs["check"])
                self.assertTrue(run.call_args.kwargs["capture_output"])
                self.assertEqual(run.call_args.kwargs["env"]["ARE_NEW_LAUNCHER_EXE"],str(exe.resolve()))
                self.assertIn("previous-desktop-shortcut.lnk",
                              run.call_args.kwargs["env"]["ARE_LAUNCHER_SHORTCUT_BACKUP"])


if __name__=="__main__":
    unittest.main()
