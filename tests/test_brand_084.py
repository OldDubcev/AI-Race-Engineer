"""Brand assets must be reproducible, licensed-free and Windows-compatible."""
import pathlib
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'ci'))
import generate_brand_assets as brand
from windows_version_info import build_version_file


class BrandingTests(unittest.TestCase):
    def test_icons_include_all_required_windows_sizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = brand.OUT
            brand.OUT = pathlib.Path(tmp)
            try:
                path = brand.build()
                content = path.read_bytes()
                self.assertEqual(struct.unpack_from('<HHH', content, 0),
                                 (0, 1, len(brand.SIZES)))
                for index, expected in enumerate(brand.SIZES):
                    w, h, _, _, planes, bits, length, offset = struct.unpack_from(
                        '<BBBBHHII', content, 6 + index * 16)
                    self.assertEqual(w or 256, expected)
                    self.assertEqual(h or 256, expected)
                    self.assertEqual(planes, 1)
                    self.assertEqual(bits, 32)
                    self.assertEqual(content[offset:offset+8],
                                     bytes.fromhex('89504e470d0a1a0a'))
                    self.assertLess(offset+length, len(content)+1)
                self.assertTrue((path.parent / 'ARE-256.png').is_file())
            finally:
                brand.OUT = original

    def test_windows_version_resources_include_explorer_details(self):
        with tempfile.TemporaryDirectory() as tmp:
            for filename, version in (
                ('AI Race Launcher.exe', '1.8.1'),
                ('AI Race Engineer.exe', '0.8.4'),
            ):
                target = build_version_file(
                    pathlib.Path(tmp), product='AI Race Engineer',
                    description='AI Race Engineer Launcher' if 'Launcher' in filename else 'AI Race Engineer Race Control',
                    original_filename=filename, version=version)
                data = target.read_text(encoding='utf-8')
                self.assertIn('VSVersionInfo(', data)
                self.assertIn("StringStruct('ProductName', 'AI Race Engineer')", data)
                self.assertIn("StringStruct('OriginalFilename', %r)" % filename, data)
                self.assertIn("StringStruct('FileVersion', %r)" % (version + '.0'), data)
                self.assertIn('LegalCopyright', data)
                self.assertIn('Translation', data)

    def test_both_windows_packagers_embed_icon_and_version_file(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        for name in ('ci/build_windows_launcher.py', 'ci/build_windows_exe.py'):
            source = (root / name).read_text(encoding='utf-8')
            self.assertIn("'--icon'", source)
            self.assertIn("'--version-file'", source)
            self.assertIn('build_version_file(', source)

    def test_master_logo_is_original_svg(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        asset = (root / 'brand' / 'are-monogram.svg').read_text(encoding='utf-8')
        self.assertIn('<svg ', asset)
        self.assertIn('ARE', asset)
        self.assertNotIn('http://www.w3.org/1999/xlink', asset)


if __name__ == '__main__':
    unittest.main()
