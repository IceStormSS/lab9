"""Обробка зображень товарів.

Модуль відповідає за безпечну валідацію завантаженого файлу, приведення його
до єдиного формату (JPEG), стиснення та зменшення розмірів. Оригінальні дані
не зберігаються — у базу потрапляє вже оптимізоване зображення.
"""
from io import BytesIO

from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError

# Дозволені формати на вході (перевіряємо реальний вміст, а не MIME клієнта)
ALLOWED_FORMATS = {'JPEG', 'PNG', 'WEBP', 'GIF', 'BMP'}

MAX_UPLOAD_BYTES = 5 * 1024 * 1024      # 5 МБ
MAX_SOURCE_PIXELS = 40_000_000          # захист від decompression bomb
MIN_SIDE = 64                           # мінімальна сторона, px
MAX_SIDE = 1200                         # максимальна сторона після стиснення
OUTPUT_QUALITY = 82

Image.MAX_IMAGE_PIXELS = MAX_SOURCE_PIXELS


class ImageValidationError(ValueError):
    """Помилка валідації завантаженого зображення (показується користувачу)."""


def _flatten_to_rgb(image: Image.Image) -> Image.Image:
    """Прибирає прозорість, замінюючи її білим тлом."""
    if image.mode in ('RGBA', 'LA', 'P'):
        rgba = image.convert('RGBA')
        background = Image.new('RGB', rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.split()[-1])
        return background
    return image.convert('RGB')


def process_product_image(file_storage):
    """Валідовує та стискає завантажене зображення товару.

    Повертає кортеж ``(data, mimetype, width, height)``, де ``data`` — байти
    готового JPEG. У разі будь-якої проблеми піднімає ``ImageValidationError``
    з повідомленням українською, придатним для flash-повідомлення.
    """
    if file_storage is None or not getattr(file_storage, 'filename', ''):
        raise ImageValidationError('Файл зображення не вибрано.')

    raw = file_storage.read(MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise ImageValidationError('Завантажений файл порожній.')
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ImageValidationError(
            f'Зображення завелике: максимум {MAX_UPLOAD_BYTES // (1024 * 1024)} МБ.'
        )

    # Перший прохід — verify(), щоб відсіяти пошкоджені/несправжні файли
    try:
        with Image.open(BytesIO(raw)) as probe:
            probe.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise ImageValidationError(
            'Файл не є коректним зображенням. Підтримуються JPEG, PNG, WebP, GIF.'
        ) from None

    # Другий прохід — реальна обробка (після verify() файл треба відкрити знову)
    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format not in ALLOWED_FORMATS:
                raise ImageValidationError(
                    'Непідтримуваний формат. Оберіть JPEG, PNG, WebP або GIF.'
                )

            if getattr(image, 'is_animated', False):
                image.seek(0)

            image = ImageOps.exif_transpose(image)
            width, height = image.size
            if width < MIN_SIDE or height < MIN_SIDE:
                raise ImageValidationError(
                    f'Зображення замале: мінімум {MIN_SIDE}×{MIN_SIDE} px.'
                )

            image = _flatten_to_rgb(image)
            image.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)

            output = BytesIO()
            image.save(
                output,
                format='JPEG',
                quality=OUTPUT_QUALITY,
                optimize=True,
                progressive=True,
            )
            return output.getvalue(), 'image/jpeg', image.width, image.height
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ImageValidationError('Не вдалося обробити зображення.') from None


# Палітри для демонстраційних зображень (початок і кінець градієнта).
_CATEGORY_PALETTES = {
    'Куртки': ((30, 64, 175), (14, 165, 233)),
    'Пальта': ((146, 64, 14), (245, 158, 11)),
    'Легкий верхній одяг': ((13, 148, 136), (45, 212, 191)),
    'Жилети': ((91, 33, 182), (167, 139, 250)),
    'Парки': ((22, 101, 52), (74, 222, 128)),
    'Зимовий одяг': ((49, 46, 129), (129, 140, 248)),
    'Спортивний одяг': ((153, 27, 27), (251, 146, 60)),
}
_DEFAULT_PALETTE = ((51, 65, 85), (148, 163, 184))

DEMO_IMAGE_SIZE = (640, 480)


def _vertical_gradient(size, start_rgb, end_rgb):
    """Швидкий вертикальний градієнт: 1×N пікселів, потім масштабування."""
    width, height = size
    strip = Image.new('RGB', (1, height))
    for y in range(height):
        ratio = y / max(1, height - 1)
        color = tuple(
            round(start_rgb[i] + (end_rgb[i] - start_rgb[i]) * ratio)
            for i in range(3)
        )
        strip.putpixel((0, y), color)
    return strip.resize((width, height), Image.BILINEAR)


def generate_demo_image(product_id, category):
    """Генерує абстрактний градієнтний постер із силуетом вішалки.

    Використовується як тимчасове зображення для товарів без фото, щоб
    каталог виглядав наповненим одразу після першого запуску. Повертає
    кортеж ``(jpeg_bytes, width, height)``.
    """
    width, height = DEMO_IMAGE_SIZE
    start, end = _CATEGORY_PALETTES.get(category, _DEFAULT_PALETTE)
    image = _vertical_gradient((width, height), start, end)

    # Напівпрозорі кола, положення яких залежить від ID товару.
    overlay = Image.new('RGBA', (width, height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(overlay)
    seed = int(product_id)
    circles = [
        (seed * 37 % width, seed * 53 % height, 210),
        (seed * 71 % width, seed * 29 % height, 150),
        (seed * 19 % width, seed * 83 % height, 120),
    ]
    for cx, cy, radius in circles:
        draw.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            fill=(255, 255, 255, 34),
        )
    image = Image.alpha_composite(image.convert('RGBA'), overlay).convert('RGB')

    # Силует вішалки — впізнаваний символ верхнього одягу.
    draw = ImageDraw.Draw(image)
    cx, top = width // 2, 150
    line_color = (255, 255, 255)
    draw.ellipse((cx - 20, top - 34, cx + 20, top + 6), outline=line_color, width=9)
    draw.line((cx, top + 6, cx, top + 26), fill=line_color, width=10)
    draw.line((cx, top + 26, cx - 120, top + 150), fill=line_color, width=12)
    draw.line((cx, top + 26, cx + 120, top + 150), fill=line_color, width=12)
    draw.line((cx - 120, top + 150, cx + 120, top + 150), fill=line_color, width=12)
    draw.line((cx - 120, top + 150, cx - 120, top + 168), fill=line_color, width=12)
    draw.line((cx + 120, top + 150, cx + 120, top + 168), fill=line_color, width=12)

    output = BytesIO()
    image.save(output, format='JPEG', quality=85, optimize=True)
    return output.getvalue(), width, height

