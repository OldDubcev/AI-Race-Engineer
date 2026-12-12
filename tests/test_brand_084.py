"""Brand assets must be reproducible, licensed-free and Windows-compatible."""
import pathlib
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'ci'))
import generate_brand_assets as brand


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

    def test_master_logo_is_original_svg(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        asset = (root / 'brand' / 'are-monogram.svg').read_text(encoding='utf-8')
        self.assertIn('<svg ', asset)
        self.assertIn('ARE', asset)
        self.assertNotIn('http://www.w3.org/1999/xlink', asset)


if __name__ == '__main__':
    unittest.main()
