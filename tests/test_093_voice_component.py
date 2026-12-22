"""Versioned voice installer: offline fixtures, no network/real audio."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import voice_component as voice
from engineer_voice import LocalRadioVoice
from engineer_conversation import RadioEntry


def digest(b):
    return hashlib.sha256(b).hexdigest()


class ComponentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cache = self.root / "cache"
        self.data = {name: ("test:" + name).encode() for name in voice.REQUIRED}
        self.data["_internal/onnxruntime/core.dll"] = b"runtime"
        self.archive = self.root / "voice.zip"
        self.spec = self.make_archive()
        self.fetches = 0

    def make_archive(self, *, extra=None, symlink=None):
        with zipfile.ZipFile(self.archive, "w") as z:
            for name, data in self.data.items():
                if name == symlink:
                    info = zipfile.ZipInfo(name)
                    info.create_system = 3
                    info.external_attr = (stat.S_IFLNK | 0o777) << 16
                    z.writestr(info, data)
                else:
                    z.writestr(name, data)
            if extra:
                z.writestr(*extra)
        return {"schema": 1, "component": "ruslan", "version": "1.0.0",
                "release_tag": "v0.9.3", "archive_size": self.archive.stat().st_size,
                "archive_sha256": digest(self.archive.read_bytes()),
                "files": {k: {"size": len(v), "sha256": digest(v)} for k,v in self.data.items()}}

    def fetch(self, spec, dest, cancel, progress):
        self.fetches += 1
        shutil.copyfile(self.archive, dest)
        progress(dest.stat().st_size, spec["archive_size"])

    def install(self, spec=None, **kw):
        return voice.install(spec or self.spec, self.cache, fetch=self.fetch, **kw)

    def test_once_then_offline_and_same_version_across_app_release(self):
        first = self.install()
        self.assertEqual(self.fetches, 1)
        self.assertEqual(Path(first[0]).read_bytes(), self.data[voice.EXE])
        other = dict(self.spec, release_tag="v0.9.4")
        self.assertEqual(self.install(other), first)
        self.assertEqual(self.fetches, 1)
        self.assertEqual(len(list(self.cache.iterdir())), 1)

    def test_portable_validated_and_no_cache_needed(self):
        command = self.install(archive=self.archive)
        installed = Path(command[0]).parent
        shutil.copytree(installed, self.root / "portable")
        self.assertEqual(Path(self.install(bundled=self.root/"portable")[0]).parent, self.root/"portable")
        self.assertEqual(self.fetches, 0)
        (self.root/"portable"/voice.EXE).write_bytes(b"invalid")
        self.assertEqual(self.install(bundled=self.root/"portable"), command)
        self.assertEqual(self.fetches, 0)

    def test_corrupt_or_unexpected_dll_never_reused_and_is_repaired(self):
        first = self.install()
        pack = Path(first[0]).parent
        (pack/"_internal/onnxruntime/core.dll").write_bytes(b"tamper!")
        self.assertEqual(self.install(), first)
        self.assertEqual(self.fetches, 2)
        (pack/"_internal"/"malicious.dll").write_bytes(b"unexpected")
        self.assertEqual(self.install(), first)
        self.assertFalse((pack/"_internal"/"malicious.dll").exists())
        self.assertEqual(self.fetches, 3)

    def test_bad_archive_digest_leaves_no_executable(self):
        wrong = dict(self.spec, archive_sha256="0"*64)
        with self.assertRaises(voice.ComponentError):
            self.install(wrong)
        self.assertFalse(list(self.cache.iterdir()))

    def test_zip_extra_traversal_and_symlink_are_rejected(self):
        for extra, link in ((("../outside.exe", b"bad"), None), (None, voice.EXE)):
            with self.subTest(extra=extra, link=link):
                new = self.make_archive(extra=extra, symlink=link)
                with self.assertRaises(voice.ComponentError):
                    self.install(new)
                self.assertFalse(list(self.cache.iterdir()))
                self.assertFalse((self.root/"outside.exe").exists())

    def test_descriptor_path_size_case_collision_rejection(self):
        for name in ("../a.dll", "c:/test.dll", "AUX.txt", ".", "x\\y.dll", "x. /file.dll", "_INTERNAL/onnxruntime/core.dll"):
            with self.subTest(name=name):
                wrong = copy.deepcopy(self.spec)
                wrong["files"][name] = {"size": 1, "sha256": "0"*64}
                with self.assertRaises(voice.ComponentError):
                    voice.descriptor(wrong)
        with self.assertRaises(voice.ComponentError):
            voice.descriptor(dict(self.spec, archive_size=voice.MAX_ARCHIVE+1))

    def test_cancel_or_failed_fetch_leaves_no_partial_install(self):
        cancel = threading.Event()
        def aborted(spec, dest, event, progress):
            dest.write_bytes(b"partial")
            event.set()
        with self.assertRaises(voice.ComponentError):
            voice.install(self.spec, self.cache, cancel=cancel, fetch=aborted)
        self.assertFalse(list(self.cache.iterdir()))
        def failed(*args):
            raise OSError("offline")
        with self.assertRaises(OSError):
            voice.install(self.spec, self.cache, fetch=failed)
        self.assertFalse(list(self.cache.iterdir()))
        self.assertEqual(self.install()[0].endswith(voice.EXE), True)

    def test_component_versions_are_independent_for_rollback(self):
        first = self.install()
        next_spec = dict(self.spec, version="1.1.0", release_tag="v0.9.4")
        second = self.install(next_spec)
        self.assertNotEqual(first, second)
        self.assertEqual(self.install(), first)
        self.assertEqual(self.fetches, 2)

    def test_hosted_frozen_launcher_resolves_own_signed_version(self):
        root = self.root/"versions"/"0.9.3"
        root.mkdir(parents=True)
        (root/"manifest.json").write_text("{}")
        (root/"version.json").write_text(json.dumps({"voice_component": self.spec}))
        with patch.object(voice, "__file__", str(root/"voice_component.py")), patch.object(sys, "frozen", True, create=True), patch.object(sys, "_MEIPASS", str(self.root/"launcher"), create=True):
            spec, bundle = voice.runtime_descriptor()
            self.assertEqual(spec, self.spec)
            self.assertIsNone(bundle)


class VoiceLifecycleTests(unittest.TestCase):
    def test_install_is_background_retry_and_close_cancels(self):
        started = threading.Event()
        release = threading.Event()
        count = []
        calls = []
        def install(cancel, progress):
            count.append(1)
            progress(1, 2)
            started.set()
            if len(count) == 1:
                release.wait(2)
                raise OSError("offline")
            cancel.wait(2)
            raise voice.ComponentError("cancelled")
        local = LocalRadioVoice(runner=calls.append, component_installer=install)
        self.addCleanup(local.close)
        local.warmup()
        self.assertTrue(started.wait(1))
        self.assertIn("50%", local.component_status)
        entry = RadioEntry(1, time.monotonic(), 1, "s", "p", "ATTACK", "Атака", (), 2, False)
        self.assertTrue(local.submit(entry))
        deadline = time.monotonic() + 1
        while not calls and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertEqual(calls, ["Атака"])
        release.set()
        local._component_thread.join(2)
        self.assertIn("резерв", local.backend)
        self.assertTrue(local.retry_component())
        local.close()
        local._component_thread.join(2)
        self.assertEqual(len(count), 2)
        self.assertTrue(local._component_cancel.is_set())


if __name__ == "__main__":
    unittest.main()
