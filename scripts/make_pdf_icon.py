# -*- coding: utf-8 -*-
"""يصنع أيقونة ملف PDF (assets/pdf-file.ico).

القاعدة: كل مقاس مرسوم لنفسه، مو تصغير لصورة كبيرة:
- ١٦/٢٤/٣٢: شكل مبسّط جداً — مستند بحدود واضحة وشارة PDF مقروءة، بلا أسطر رفيعة.
- ٤٨/٦٤: تفاصيل وسط — زاوية مطوية وسطرين خفيفين وشارة PDF.
- ١٢٨/٢٥٦: صورة حمزة الأصلية (IMG_9346) بتفاصيلها.

الرسم المتجهي يُرسم بمقاس أكبر ثم يُصغّر (LANCZOS) حتى تطلع الحدود حادة بكل حجم.
ألوان الهوية من app/theme.py: العنابي والذهبي، وحروف PDF أبيض #FFFFFF.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SOURCE = Path('/downloads/IMG_9346-44d7c781-998ecced.jpg')
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
MARGIN = 0.02          # هامش حول الرسم داخل المربّع

# ألوان الهوية (نفس app/theme.py)
ACCENT = (142, 18, 54, 255)        # #8E1236
ACCENT_HOT = (166, 22, 66, 255)    # #A61642
ACCENT_DEEP = (110, 12, 41, 255)   # #6E0C29
GOLD = (233, 185, 73, 255)         # #E9B949
WHITE = (255, 255, 255, 255)       # حروف PDF
FOLD = (246, 220, 168, 255)        # الزاوية المطوية (ذهبي فاتح)

FONT_CANDIDATES = [
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/truetype/crosextra/Carlito-Bold.ttf',
]


def _font(size):
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


# --------------------------------------------------------------- الصورة الأصلية
def cut_background(image):
    """يقصّ الرسم عن الخلفية والظل: شكل المستند بس، بلا هالة ولا ظلّ."""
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

    binary = Image.fromarray(np.where(np.asarray(body) > 0, 0, 255).astype(np.uint8), 'L').copy()
    for corner in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        ImageDraw.floodfill(binary, corner, 128, thresh=0)
    binary_data = np.asarray(binary)
    solid = np.where((np.asarray(body) > 0) | (binary_data == 255), 255, 0).astype(np.uint8)
    filled = Image.fromarray(solid, 'L')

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


# ------------------------------------------------------------- الرسم المتجهي
def _document(draw, size, medium):
    """جسم المستند: عنابي بحدود ذهبية وزاوية مطوية بأعلى اليمين."""
    left, right = size * 0.09, size * 0.91
    top, bottom = size * 0.05, size * 0.95
    fold = size * (0.24 if medium else 0.22)
    radius = size * (0.06 if medium else 0.0)

    shape = [(left, top), (right - fold, top), (right, top + fold), (right, bottom), (left, bottom)]
    if radius and medium:
        draw.rounded_rectangle([left, top, right, bottom], radius=radius, fill=ACCENT_DEEP)
        # نطمس الزاوية العليا اليمين حتى تبقى المطوية مستقيمة
        draw.rectangle([right - fold, top, right, top + fold], fill=ACCENT_DEEP)
        draw.polygon(shape, fill=ACCENT_DEEP)
    else:
        draw.polygon(shape, fill=ACCENT_DEEP)

    # نصف علوي أفتح شوي (تدرّج بسيط بلا تدرّج فعلي: شريط أفتح)
    band = Image.new('RGBA', (int(size), int(size)), (0, 0, 0, 0))
    band_draw = ImageDraw.Draw(band)
    band_draw.polygon(shape, fill=ACCENT_HOT)
    band = band.crop((0, 0, int(size), int(top + (bottom - top) * 0.42)))
    return band


def _badge(draw, size, medium, plain=False):
    """شارة PDF: مستطيل عنابي غامق بحدود ذهبية وحروف بيضاء كبيرة.

    plain=True (مقاس ١٦/٢٤): بلا إطار ذهبي — الإطار ياكل البكسلات ويخلّي
    الحروف غير مقروءة، فنكتب «PDF» أبيض مباشرة على جسم المستند.
    """
    width = size * (0.72 if plain else (0.74 if not medium else 0.70))
    height = size * (0.40 if plain else (0.36 if not medium else 0.30))
    left = (size - width) / 2
    top = size * (0.55 if plain else (0.57 if not medium else 0.59))
    right, bottom = left + width, top + height
    radius = max(1.0, size * 0.07)
    border = max(1.0, size * 0.018)
    if plain:
        # ١٦/٢٤: حروف بيضاء مباشرة على جسم المستند — أكبر تباين وأكبر حجم حروف
        pass
    else:
        draw.rounded_rectangle([left, top, right, bottom], radius=radius,
                               fill=ACCENT_DEEP, outline=GOLD, width=int(round(border)))

    # الحروف: نكبّر الخط لأكبر حجم يدخل داخل الشارة (حروف كبيرة وواضحة)
    text = 'PDF'
    target_w = (right - left) * (0.96 if plain else 0.90)
    target_h = (bottom - top) * (0.90 if plain else 0.80)
    font_size = max(6, int(height * 0.90))
    font = _font(font_size)
    for _ in range(40):
        box = draw.textbbox((0, 0), text, font=font)
        text_w, text_h = box[2] - box[0], box[3] - box[1]
        if text_w <= target_w and text_h <= target_h:
            break
        font_size -= 1
        font = _font(font_size)
        if font_size <= 6:
            break
    box = draw.textbbox((0, 0), text, font=font)
    text_w, text_h = box[2] - box[0], box[3] - box[1]
    draw.text((left + (width - text_w) / 2 - box[0], top + (height - text_h) / 2 - box[1]),
              text, font=font, fill=WHITE)


def _lines(draw, size):
    """سطرين خفيفين فوق الشارة (للمقاسات الوسطى فقط)."""
    left, right = size * 0.24, size * 0.70
    height = max(1.0, size * 0.055)
    for y in (size * 0.30, size * 0.44):
        draw.rounded_rectangle([left, y, right, y + height], radius=height / 2,
                               fill=(233, 185, 73, 150))


def _fold(draw, size, medium):
    fold = size * (0.24 if medium else 0.22)
    right, top = size * 0.91, size * 0.05
    draw.polygon([(right - fold, top), (right, top + fold), (right - fold, top + fold)],
                 fill=FOLD)
    draw.line([(right - fold, top), (right, top + fold)], fill=GOLD, width=1)


# حروف بكسلية لمقاس ١٦: مرسومة بكسل بكسل فتبان حادة بدل ما تذوب بالتصغير
PIXEL_FONT = {
    'P': ['111', '101', '111', '100', '100'],
    'D': ['110', '101', '101', '101', '110'],
    'F': ['111', '100', '111', '100', '100'],
}


def draw_icon_16():
    """مقاس ١٦ بالبكسل مباشرة (بلا تصغير): مستند بحدود ذهبية و«PDF» أبيض واضح."""
    image = Image.new('RGBA', (16, 16), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    left, top, right, bottom, fold = 1, 1, 14, 14, 4
    draw.polygon([(left, top), (right - fold, top), (right, top + fold),
                  (right, bottom), (left, bottom)], fill=ACCENT_DEEP)
    draw.polygon([(right - fold, top), (right, top + fold), (right - fold, top + fold)],
                 fill=FOLD)
    gold = GOLD
    draw.line([(left, top), (right - fold, top)], fill=gold)
    draw.line([(right - fold, top), (right, top + fold)], fill=gold)
    draw.line([(right, top + fold), (right, bottom)], fill=gold)
    draw.line([(left, bottom), (right, bottom)], fill=gold)
    draw.line([(left, top), (left, bottom)], fill=gold)
    # الحروف: ٣×٥ بكسل للحرف، بفراغ بكسل بينها
    letters = 'PDF'
    width = len(letters) * 3 + (len(letters) - 1)
    x = (16 - width) // 2
    y = 8
    for char in letters:
        rows = PIXEL_FONT[char]
        for row, line in enumerate(rows):
            for col, bit in enumerate(line):
                if bit == '1':
                    image.putpixel((x + col, y + row), WHITE)
        x += 4
    return image


def draw_icon(size):
    """أيقونة متجهية لمقاس معيّن، مرسومة بمقاس ٨× ثم مصغّرة (حدود حادة)."""
    if size == 16:
        return draw_icon_16()
    medium = size >= 48
    scale = 8 if size <= 32 else 4
    canvas = Image.new('RGBA', (size * scale, size * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    big = size * scale

    body = Image.new('RGBA', (big, big), (0, 0, 0, 0))
    body_draw = ImageDraw.Draw(body)
    if medium:
        # ورقة ثانية ورا المستند — تلميح بسيط لشكل الصورة الأصلية (اللي فيها مستندان)
        back = big * 0.055
        body_draw.rounded_rectangle(
            [big * 0.09 + back, big * 0.05 + back, big * 0.91 + back * 0.4, big * 0.95],
            radius=big * 0.06, fill=(96, 10, 36, 255))
    _document(body_draw, big, medium)
    canvas.alpha_composite(body)

    if medium:
        _lines(draw, big)
    _fold(draw, big, medium)
    _badge(draw, big, medium, plain=size <= 24)

    # حدود ذهبية حول جسم المستند
    left, right = big * 0.09, big * 0.91
    top, bottom = big * 0.05, big * 0.95
    fold = big * (0.24 if medium else 0.22)
    outline = [(left, top), (right - fold, top), (right, top + fold), (right, bottom), (left, bottom)]
    draw.line(outline + [outline[0]], fill=GOLD, width=max(1, int(round(big * 0.025))),
              joint='curve')

    return canvas.resize((size, size), Image.LANCZOS)


def build(size, master=None):
    if size >= 128:
        if master is None:
            master = cut_background(Image.open(SOURCE))
        image = square(master, size)
        if size <= 64:
            image = image.filter(ImageFilter.UnsharpMask(radius=0.8, percent=90, threshold=1))
        return image
    return draw_icon(size)


def main():
    folder = Path(__file__).resolve().parent.parent / 'assets'
    folder.mkdir(parents=True, exist_ok=True)
    master = cut_background(Image.open(SOURCE))
    bbox = master.split()[-1].getbbox()
    if bbox:
        master = master.crop(bbox)
    square(master, 256).save(folder / 'pdf-file.png')
    frames = [build(width, master) for width, _ in SIZES]
    frames[-1].save(folder / 'pdf-file.ico', sizes=SIZES, append_images=frames[:-1])
    print('wrote', folder / 'pdf-file.ico')


if __name__ == '__main__':
    main()
