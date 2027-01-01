# -*- coding: utf-8 -*-
"""يصنع أيقونة ملف PDF (assets/pdf-file.ico) من صورة حمزة نفسها.

المصدر: /downloads/IMG_9346 (مستندان عنابيان بزاوية ذهبية وشارة PDF). نقصّ
الخلفية الفاتحة لتصير شفافة، ونوسّط الرسم بمربّع، ونصدّر كل مقاسات ويندوز.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SOURCE = Path('/downloads/IMG_9346-44d7c781-998ecced.jpg')
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
MARGIN = 0.02          # هامش حول الرسم داخل المربّع


def cut_background(image):
    """يقصّ الرسم عن الخلفية والظل: شكل المستند بس، بلا هالة ولا ظلّ.

    ١) نحدّد «جسم» المستند: عنابي/ذهبي (غامق أو مشبع).
    ٢) نعبّي الفراغات المحصورة (أسطر النص الفاتحة) لأنها داخل الشكل.
    ٣) ننعّم الحواف ونفكّ لون الحافة عن الخلفية الفاتحة.
    """
    rgb = image.convert('RGB')
    width, height = rgb.size
    src = rgb.load()

    body = Image.new('L', (width, height), 0)
    mark = body.load()
    for y in range(height):
        for x in range(width):
            r, g, b = src[x, y]
            spread = max(r, g, b) - min(r, g, b)
            light = max(r, g, b)
            if light < 178 or spread > 30:
                mark[x, y] = 255

    # الفراغات المحصورة داخل المستند (أسطر النص الفاتحة) تصير جزء منه:
    # نعبّي الخلفية المتصلة بالحدود على صورة ثنائية، والباقي محصور.
    binary = Image.fromarray(np.where(np.asarray(body) > 0, 0, 255).astype(np.uint8), 'L').copy()
    for corner in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        ImageDraw.floodfill(binary, corner, 128, thresh=0)
    binary_data = np.asarray(binary)
    solid = np.where((np.asarray(body) > 0) | (binary_data == 255), 255, 0).astype(np.uint8)
    filled = Image.fromarray(solid, 'L')

    # نقصّ حافة بكسل واحد حتى يختفي شريط الصورة المخلوط بالخلفية
    alpha = filled.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.7))
    a = alpha.load()

    bg = (240, 240, 242)
    out = Image.new('RGBA', (width, height))
    dst = out.load()
    for y in range(height):
        for x in range(width):
            cover = a[x, y] / 255.0
            r, g, b = src[x, y]
            if cover <= 0.02:
                dst[x, y] = (r, g, b, 0)
                continue
            if cover < 0.98:
                r = int(min(255, max(0, (r - bg[0] * (1 - cover)) / cover)))
                g = int(min(255, max(0, (g - bg[1] * (1 - cover)) / cover)))
                b = int(min(255, max(0, (b - bg[2] * (1 - cover)) / cover)))
            dst[x, y] = (r, g, b, int(cover * 255))
    return out


def _resize_rgba(image, size):
    """تصغير بلا هالة: نضرب اللون بالشفافية أول، نصغّر، وبعدين نفكّ الضرب."""
    data = np.asarray(image.convert('RGBA'), dtype=np.float32)
    alpha = data[:, :, 3:4] / 255.0
    premultiplied = np.concatenate([data[:, :, :3] * alpha, data[:, :, 3:4]], axis=2)
    small = np.asarray(Image.fromarray(premultiplied.round().clip(0, 255).astype(np.uint8),
                                      'RGBA').resize(size, Image.LANCZOS), dtype=np.float32)
    cover = small[:, :, 3:4] / 255.0
    colour = np.where(cover > 0.004, small[:, :, :3] / np.maximum(cover, 0.004), 0)
    out = np.concatenate([colour.clip(0, 255), small[:, :, 3:4]], axis=2)
    return Image.fromarray(out.round().astype(np.uint8), 'RGBA')


def square(image, size):
    """يوسّط الرسم بمربّع شفاف، ويقصّ الفراغات الزايدة."""
    bbox = image.split()[-1].getbbox()
    if bbox:
        image = image.crop(bbox)
    inner = int(size * (1 - MARGIN * 2))
    ratio = min(inner / image.width, inner / image.height)
    target = (max(1, int(image.width * ratio)), max(1, int(image.height * ratio)))
    resized = _resize_rgba(image, target)
    canvas = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    canvas.paste(resized, ((size - resized.width) // 2, (size - resized.height) // 2), resized)
    return canvas


BODY = (126, 34, 52, 255)
BODY_DARK = (92, 22, 38, 255)
GOLD = (227, 178, 92, 255)
CREAM = (245, 232, 214, 255)


def simple_small(size):
    """نسخة مبسّطة لمقاس ١٦ بكسل: التفاصيل تذوب، فنرسم ورقة واحدة واضحة."""
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    left, right = size * 0.10, size * 0.90
    top, bottom = size * 0.06, size * 0.94
    fold = size * 0.30
    shape = [(left, top), (right - fold, top), (right, top + fold), (right, bottom), (left, bottom)]
    draw.polygon(shape, fill=BODY)
    draw.polygon([(right - fold, top), (right, top + fold), (right - fold, top + fold)], fill=GOLD)
    line_h = max(1, int(size * 0.11))
    draw.rectangle([left + size * 0.14, top + size * 0.30,
                    right - size * 0.22, top + size * 0.30 + line_h], fill=CREAM)
    draw.rectangle([left + size * 0.14, top + size * 0.52,
                    right - size * 0.32, top + size * 0.52 + line_h], fill=CREAM)
    draw.rounded_rectangle([left + size * 0.16, bottom - size * 0.24,
                            right - size * 0.16, bottom - size * 0.06],
                           radius=size * 0.05, fill=GOLD)
    return image


def build(size, master=None):
    if master is None:
        master = cut_background(Image.open(SOURCE))
    if size <= 24:
        return simple_small(size)
    small = square(master, size)
    if size <= 48:
        small = small.filter(ImageFilter.UnsharpMask(radius=0.8, percent=90, threshold=1))
    if size <= 24:
        # المقاسات الصغيرة: نرفع التباين شوي حتى يبقى الشكل مقروء
        small = Image.fromarray(
            np.clip((np.asarray(small, dtype=np.float32) - 128) * 1.14 + 128, 0, 255)
            .astype(np.uint8), 'RGBA')
    return small


def main():
    folder = Path(__file__).resolve().parent.parent / 'assets'
    folder.mkdir(parents=True, exist_ok=True)
    master = cut_background(Image.open(SOURCE))
    bbox = master.split()[-1].getbbox()
    if bbox:
        master = master.crop(bbox)
    master.resize((256, 256), Image.LANCZOS).save(folder / 'pdf-file.png')
    frames = [build(width, master) for width, _ in SIZES]
    frames[-1].save(folder / 'pdf-file.ico', sizes=SIZES,
                    append_images=frames[:-1])
    print('wrote', folder / 'pdf-file.ico')


if __name__ == '__main__':
    main()
