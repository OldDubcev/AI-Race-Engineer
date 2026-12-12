"""Generate original multi-resolution Windows ARE icons with Python stdlib only.

No external fonts, paid assets or runtime downloads. The conceptual master
for this mark is brand/are-monogram.svg. Every ICO frame is an RGBA PNG.
"""
import math
import pathlib
import struct
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / 'out' / 'brand'
SIZES = (16, 24, 32, 48, 64, 128, 256)
DARK = (11, 18, 32, 255)
SILVER = (231, 243, 255, 255)
BLUE = (77, 200, 255, 255)


def polygon(x, y, vertices):
    inside = False
    px, py = vertices[-1]
    for qx, qy in vertices:
        if (qy > y) != (py > y):
            cross = qx + (px - qx) * (y - qy) / (py - qy)
            if x < cross:
                inside = not inside
        px, py = qx, qy
    return inside


def color_at(px, py):
    x = (px + 0.5) * 512 / SIZE
    y = (py + 0.5) * 512 / SIZE
    radius = 85
    if ((x < radius and y < radius and (x-radius)**2 + (y-radius)**2 > radius**2)
        or (x > 512-radius and y < radius and
            (x-(512-radius))**2 + (y-radius)**2 > radius**2)
        or (x < radius and y > 512-radius and
            (x-radius)**2 + (y-(512-radius))**2 > radius**2)
        or (x > 512-radius and y > 512-radius and
            (x-(512-radius))**2 + (y-(512-radius))**2 > radius**2)):
        return (0, 0, 0, 0)
    # Glyphs deliberately fill more of the tile at very small sizes.
    a = [(35, 362), (123, 149), (164, 149), (246, 362), (195, 362),
         (143, 219), (83, 362)]
    a_bar = [(96, 306), (186, 306), (169, 268), (112, 268)]
    r_stem = [(238, 149), (284, 149), (284, 362), (238, 362)]
    r_bowl = [(257, 149), (329, 149), (373, 163), (391, 204),
              (389, 240), (353, 268), (319, 277), (281, 274), (281, 230),
              (327, 230), (342, 213), (328, 192), (257, 192)]
    r_leg = [(309, 264), (358, 260), (412, 362), (361, 362)]
    e_stem = [(403, 149), (445, 149), (445, 362), (403, 362)]
    e_top = [(403, 149), (490, 149), (490, 190), (403, 190)]
    e_mid = [(403, 232), (474, 232), (474, 274), (403, 274)]
    e_bottom = [(403, 321), (490, 321), (490, 362), (403, 362)]
    if polygon(x, y, e_top):
        return BLUE
    if any(polygon(x, y, p) for p in
           (a, a_bar, r_stem, r_bowl, r_leg, e_stem, e_mid, e_bottom)):
        return SILVER
    return DARK


def chunk(tag, data):
    return (struct.pack('>I', len(data)) + tag + data +
            struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))


def rgba_png(size):
    global SIZE
    SIZE = size
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            rows.extend(color_at(x, y))
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes(rows), level=9))
            + chunk(b'IEND', b''))


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    frames = [(size, rgba_png(size)) for size in SIZES]
    index = bytearray(struct.pack('<HHH', 0, 1, len(frames)))
    offset = 6 + 16 * len(frames)
    for size, png in frames:
        index.extend(struct.pack('<BBBBHHII',
                                 size if size < 256 else 0,
                                 size if size < 256 else 0, 0, 0, 1, 32,
                                 len(png), offset))
        offset += len(png)
    path = OUT / 'ARE.ico'
    path.write_bytes(bytes(index) + b''.join(blob for _, blob in frames))
    (OUT / 'ARE-256.png').write_bytes(frames[-1][1])
    return path


if __name__ == '__main__':
    print(build())
