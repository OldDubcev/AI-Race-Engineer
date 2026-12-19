"""Regression tests for actual 1.8.3 packaged-identity/UI failure.

Use fake Tk controls in unit tests, plus *real frozen EXE* Tk/identity probes
in the 1.8.4 Windows candidate release gate. Never inspect user Data.
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))
import launcher_host as host


class FakeLabel:
    def __init__(self, root, text):
        self.root = root
        self.text = text
    def cget(self, key):
        if key != "text":
            raise KeyError(key)
        return self.text
    def configure(self, **kwargs):
        self.text = kwargs["text"]


class FakeButton:
    def __init__(self, root, **kwargs):
        self.root = root
        self.text = kwargs["text"]
        self.command = kwargs["command"]
        root.children.append(self)
    def cget(self, name):
        return self.text if name == "text" else None
    def pack(self, **kwargs):
        self.packed = kwargs


class FakeRoot:
    def __init__(self):
        self.children = [FakeLabel(self, "Launcher v1.8.0   •   Основная версия приложения — общее хранилище")]
        self.window_title = "AI Race Engineer — Launcher v1.8.0"
        self.callbacks = []
    def winfo_exists(self):
        return True
    def title(self, next_value=None):
        if next_value is not None:
            self.window_title = next_value
        return self.window_title
    def winfo_children(self):
        return list(self.children)
    def after(self, ms, callback):
        self.callbacks.append((ms, callback))


class FrozenIdentity184Tests(unittest.TestCase):
    def test_exact_identity_and_previous_release_bug_detected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            expected = root / "bootstrap" / "launcher-184.json"
            expected.parent.mkdir()
            payload = (ROOT / "release" / "launcher-184.json").read_text(encoding="utf-8")
            expected.write_text(payload, encoding="utf-8")
            with mock.patch.object(host.sys, "frozen", True, create=True), \
                 mock.patch.object(host, "packaged_source",
                                   side_effect=lambda name: root / "bootstrap" / name):
                self.assertEqual(host._launcher_183_identity(), "1.8.4")
                expected.unlink()
                nested = expected / "launcher-184.json"
                nested.parent.mkdir()
                nested.write_text(payload, encoding="utf-8")
                # Reproduce the wrongly specified DEST directory in 1.8.3.
                self.assertIsNone(host._launcher_183_identity())
                self.assertFalse(expected.is_file())
            with mock.patch.object(host.sys, "frozen", False, create=True), \
                 mock.patch.object(host, "packaged_source") as pack:
                self.assertIsNone(host._launcher_183_identity())
                pack.assert_not_called()

    def test_real_ui_decorator_behavior_not_just_source_strings(self):
        fake = FakeRoot()
        with mock.patch.object(host, "_launcher_183_identity", return_value="1.8.4"), \
             mock.patch.object(host.tk, "Label", FakeLabel), \
             mock.patch.object(host.tk, "Button", FakeButton):
            host._enhance_signed_manager_ui(fake)
            self.assertEqual(fake.title(), "AI Race Engineer — Launcher")
            self.assertEqual(fake.children[0].cget("text"),
                "Launcher v1.8.4   •   Основная версия приложения — общее хранилище")
            buttons = [widget for widget in fake.children if isinstance(widget, FakeButton)]
            self.assertEqual(len(buttons), 1)
            self.assertEqual(buttons[0].cget("text"), "Проверить обновления Launcher")
            with mock.patch.object(host, "_spawn_launcher_update_check") as spawn:
                buttons[0].command()
                spawn.assert_called_once_with(manual=True)

    def test_build_has_exact_pyinstaller_data_directory_and_version(self):
        source = (ROOT / "ci" / "build_windows_launcher_184.py").read_text(encoding="utf-8")
        self.assertIn('VERSION = "1.8.4"', source)
        self.assertIn('META = ROOT / "release" / "launcher-184.json"', source)
        self.assertIn('str(meta_path) + os.pathsep + "bootstrap"', source)
        self.assertNotIn('"bootstrap/launcher-184.json"', source)
        self.assertIn('launcher_binary_update', source)
        metadata = json.loads((ROOT / "release" / "launcher-184.json").read_text("utf-8"))
        self.assertEqual(metadata["launcher_tag"], "launcher-v1.8.4")
        self.assertEqual(metadata["schema"], "ARE-LAUNCHER-184-v1")
        self.assertTrue(metadata["signed_app_assets_unchanged"])

    def test_frozen_ci_must_execute_gui_and_identity_not_recursive_find(self):
        workflow = (ROOT / ".github/workflows/launcher-184-signed-candidate.yml").read_text("utf-8")
        self.assertIn("bootstrap/launcher-184.json", workflow)
        self.assertIn("Test-Path -LiteralPath $exact -PathType Leaf", workflow)
        self.assertIn("--probe-frozen-launcher-identity", workflow)
        self.assertIn("--probe-frozen-launcher-ui", workflow)
        self.assertIn("python ci/build_windows_launcher_184.py", workflow)
        self.assertIn("python ci/verify_launcher_184_signed_candidate.py", workflow)
        self.assertIn("docs/release-notes/launcher-v1.8.4.md", workflow)
        self.assertIn("Prove actual 0.9.0 signed app boots", workflow)
        self.assertIn("Sign exact ZIP bytes with protected production Ed25519 key", workflow)
        self.assertNotIn("gh release create", workflow)

    def test_hotfix_publisher_is_bounded_and_immutable(self):
        workflow = (ROOT / ".github/workflows/publish-launcher-184.yml").read_text("utf-8")
        self.assertIn("Launcher 1.8.4 — signed Windows candidate (NO release)", workflow)
        self.assertIn("workflow_run.conclusion == 'success'", workflow)
        self.assertIn("workflow_run.head_branch == 'main'", workflow)
        self.assertIn("gh release view launcher-v1.8.4", workflow)
        self.assertIn("gh release create launcher-v1.8.4", workflow)
        self.assertNotIn("gh release delete", workflow)
        self.assertNotIn("--clobber", workflow)
        self.assertNotIn(chr(92) + "$" + "{{", workflow)
        self.assertIn("launcher-184-authentic-signed-candidate", workflow)
        self.assertIn("verify_manifest", workflow)
        self.assertIn("latest", workflow)
        self.assertIn("docs/release-notes/launcher-v1.8.4-published.md", workflow)

    def test_host_command_surface_has_noninteractive_probe(self):
        source = (ROOT / "client" / "launcher_host.py").read_text(encoding="utf-8")
        self.assertIn("def _probe_frozen_launcher_ui()", source)
        self.assertIn("LAUNCHER_184_FROZEN_UI_PASS", source)
        self.assertIn("LAUNCHER_184_FROZEN_IDENTITY_PASS", source)
        self.assertIn("if args==['--probe-frozen-launcher-ui']", source)
        self.assertIn("if args==['--probe-frozen-launcher-identity']", source)
        self.assertIn('("1.8.4", "ARE-LAUNCHER-184-v1", "launcher-184.json")', source)


if __name__ == "__main__":
    unittest.main()
