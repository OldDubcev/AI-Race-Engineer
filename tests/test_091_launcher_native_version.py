"""BUGARE-0125: launcher caption uses running EXE's native VERSIONINFO.

All Win32 file-version queries are mocked; no EXE, desktop shortcut,
user profile, recording or release artifact is modified.
"""
import ctypes
from pathlib import Path
import struct
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'client'))
import manager


class CallableApi:
    def __init__(self, func):
        self.func = func

    def __call__(self, *args):
        return self.func(*args)


def fake_version_api(version, *, valid_signature=True, missing_resource=False):
    """Emulate the Win32 version DLL with the actual fixed-info byte layout."""
    ms = version[0] << 16 | version[1]
    ls = version[2] << 16 | version[3]
    fields = [0xFEEF04BD if valid_signature else 0, 0, ms, ls] + [0] * 9
    info = ctypes.create_string_buffer(struct.pack('<13I', *fields))

    def get_size(path, handle):
        return 0 if missing_resource else 128

    def read(path, handle, size, destination):
        return 1

    def query(blob, name, out_ptr, out_len):
        if name != '\\':
            return 0
        ctypes.cast(out_ptr, ctypes.POINTER(ctypes.c_void_p))[0] = ctypes.addressof(info)
        ctypes.cast(out_len, ctypes.POINTER(ctypes.c_uint32))[0] = len(info) - 1
        return 1

    class Api:
        GetFileVersionInfoSizeW = CallableApi(get_size)
        GetFileVersionInfoW = CallableApi(read)
        VerQueryValueW = CallableApi(query)

    return Api()


class LauncherVersionLabel091Tests(unittest.TestCase):
    def test_reads_version_from_running_182_binary_not_manager_constant(self):
        with mock.patch.object(manager.os, 'name', 'nt'), \
             mock.patch.object(manager.sys, 'frozen', True, create=True), \
             mock.patch.object(manager.sys, 'executable', r'C:\Portable\AI Race Launcher.exe'):
            self.assertEqual(manager.frozen_launcher_version(fake_version_api((1, 8, 2, 0))), '1.8.2')
            self.assertEqual(manager.frozen_launcher_version(fake_version_api((1, 9, 0, 4))), '1.9.0.4')
        self.assertEqual(manager.LAUNCHER_VERSION, '1.8.0')  # required signed-source compatibility

    def test_missing_or_untrusted_resource_fails_without_fabricated_version(self):
        with mock.patch.object(manager.os, 'name', 'nt'), \
             mock.patch.object(manager.sys, 'frozen', True, create=True):
            self.assertIsNone(manager.frozen_launcher_version(fake_version_api((1, 8, 2, 0), missing_resource=True)))
            self.assertIsNone(manager.frozen_launcher_version(fake_version_api((1, 8, 2, 0), valid_signature=False)))

    def test_development_python_and_missing_exe_are_labeled_explicitly(self):
        with mock.patch.object(manager.sys, 'frozen', False, create=True):
            self.assertEqual(manager.launcher_version_label(), 'Launcher (разработка)')
        with mock.patch.object(manager.sys, 'frozen', True, create=True), \
             mock.patch.object(manager, 'frozen_launcher_version', return_value='1.8.2'):
            self.assertEqual(manager.launcher_version_label(), 'Launcher v1.8.2')
        with mock.patch.object(manager.sys, 'frozen', True, create=True), \
             mock.patch.object(manager, 'frozen_launcher_version', return_value=None):
            self.assertEqual(manager.launcher_version_label(), 'Launcher (версия EXE недоступна)')

    def test_non_windows_never_reads_binary_or_mislabels_python_interpreter(self):
        with mock.patch.object(manager.os, 'name', 'posix'), \
             mock.patch.object(manager.sys, 'frozen', True, create=True):
            self.assertIsNone(manager.frozen_launcher_version())

    def test_gui_title_has_no_version_and_subtitle_uses_native_exe(self):
        source = (ROOT / 'client' / 'manager.py').read_text(encoding='utf-8')
        self.assertIn("root.title('AI Race Engineer — Launcher')", source)
        self.assertIn("label(launcher_version_label()+'   •   Основная версия приложения — общее хранилище').pack()", source)
        self.assertNotIn("root.title(f'AI Race Engineer — Launcher v", source)
        self.assertNotIn("'Launcher v'+LAUNCHER_VERSION", source)
        # Main app version remains resolved via active installation, not frozen EXE.
        self.assertIn("title.config(text=display(verify(LIB/active())['version']))", source)


if __name__ == '__main__':
    unittest.main()
