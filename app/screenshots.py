"""Bounded Windows Snipping Tool clipboard screenshots for private bug reports.

Pillow reads CF_DIB from the Windows clipboard. Always re-encode to strip
source metadata; never auto-capture the screen or upload without consent.
"""
import io

MAX_IMAGE_BYTES = 850 * 1024
MAX_SCREENSHOTS = 3
MAX_DIMENSION = 1600


class ScreenshotError(ValueError):
    pass


def normalize(image):
    """Convert a PIL image to a bounded RGB PNG, without private metadata."""
    from PIL import Image, ImageOps
    if not isinstance(image, Image.Image):
        raise ScreenshotError('В буфере обмена нет изображения')
    # Guard huge inputs before decoding/copying.
    w, h = image.size
    if w < 1 or h < 1 or w * h > 35_000_000:
        raise ScreenshotError('Изображение слишком большое')
    src = ImageOps.exif_transpose(image)
    clean = Image.new('RGB', src.size, (15, 23, 35))
    if src.mode in ('RGBA', 'LA') or 'transparency' in src.info:
        clean.paste(src.convert('RGBA'), mask=src.convert('RGBA').getchannel('A'))
    else:
        clean.paste(src.convert('RGB'))
    clean.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    clean.save(out, 'PNG', optimize=True)
    if out.tell() > MAX_IMAGE_BYTES:
        # JPEG is a better, bounded format for detailed gameplay captures.
        out = io.BytesIO()
        clean.save(out, 'JPEG', quality=78, optimize=True, subsampling=0)
    if out.tell() > MAX_IMAGE_BYTES:
        raise ScreenshotError('Скриншот превышает лимит 850 КиБ')
    return out.getvalue(), 'png' if out.getvalue().startswith(b'\x89PNG') else 'jpg'


def from_clipboard():
    """On Windows return normalized image bytes, never a clipboard filename."""
    from PIL import Image, ImageGrab
    try:
        result = ImageGrab.grabclipboard()
    except (OSError, ValueError, RuntimeError) as exc:
        raise ScreenshotError('Не удалось прочитать изображение из буфера Windows') from exc
    if not isinstance(result, Image.Image):
        raise ScreenshotError('В буфере нет скриншота. Нажмите Win + Shift + S.')
    return normalize(result)
