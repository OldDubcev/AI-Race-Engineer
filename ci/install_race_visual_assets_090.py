"""Install approved ARE 0.9 visual resources from their verified ZIP.

Use a local, explicitly supplied archive (never download at build time).
Fail closed on unexpected files, sizes, invalid RGBA or changed hashes.
Production ARE 0.8.x and user Data/ are never touched.
"""
import argparse
import hashlib
from io import BytesIO
from pathlib import Path
import shutil
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "assets/race_control/car-top.png": (
        "04cefedeef3781acebf963d65e0c74f032b47ac20fd7ad3661b12d61dc8c7d2a",
        (800, 1200)),
    "assets/race_control/hud-radar.png": (
        "812ba92bbeadf3e7968cc3da2298d81d75d25c60eb8fefc1a39072441c0e4469",
        (1024, 1024)),
}
MAX_ARCHIVE_SIZE = 8 * 1024 * 1024
MAX_IMAGE_BYTES = 4 * 1024 * 1024


def inspect_archive(archive):
    """Verify both image bytes before making any filesystem changes."""
    from PIL import Image
    path = Path(archive)
    if not path.is_file() or path.stat().st_size > MAX_ARCHIVE_SIZE:
        raise ValueError("Missing or oversized ARE visual archive")
    validated = {}
    with zipfile.ZipFile(path) as zipped:
        for name, (checksum, size) in FILES.items():
            info = zipped.getinfo(name)
            if info.file_size > MAX_IMAGE_BYTES or info.is_dir():
                raise ValueError("Invalid image size in archive: " + name)
            data = zipped.read(info)
            if hashlib.sha256(data).hexdigest() != checksum:
                raise ValueError("Asset SHA-256 mismatch: " + name)
            with Image.open(BytesIO(data)) as image:
                image.load()
                if image.format != "PNG" or image.mode != "RGBA" or image.size != size:
                    raise ValueError("Unexpected PNG dimensions/alpha: " + name)
                extrema = image.getchannel("A").getextrema()
                if extrema[0] != 0 or extrema[1] == 0:
                    raise ValueError("Invalid PNG transparency: " + name)
            validated[name] = data
    return validated


def install(archive, root=ROOT):
    """Validated atomic file replacements; refuses changed existing assets."""
    validated = inspect_archive(archive)
    root = Path(root).resolve()
    for name, data in validated.items():
        target = root / name
        if target.exists() and target.read_bytes() != data:
            raise FileExistsError("Refusing to replace existing asset: " + name)
    for name, data in validated.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            continue
        # A temp file in the target directory ensures same-filesystem rename.
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
            temporary = Path(tmp.name)
            try:
                tmp.write(data)
                tmp.flush()
            except BaseException:
                temporary.unlink(missing_ok=True)
                raise
        try:
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    return tuple(validated)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify and stage ARE 0.9 car/HUD PNGs")
    parser.add_argument("archive", type=Path, help="Local ARE_090_visual_assets.zip")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    for name in install(args.archive, args.root):
        print("ARE_VISUAL_ASSET_OK:", name)


if __name__ == "__main__":
    main()
