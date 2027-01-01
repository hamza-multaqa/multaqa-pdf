# -*- coding: utf-8 -*-
"""يصنع أيقونة ملف PDF (assets/pdf-file.ico) من متجه حمزة.

المصدر: assets/pdf-file-source.svg — تصميم حمزة (viewBox 800×800).

القاعدة: كل مقاس يُرسم لنفسه، ما نكبّر صورة صغيرة ولا نصغّر كبيرة وخلاص:
- ٤٨ وما فوق: المتجه نفسه يُرسم بمقاس ×4–×8 ثم يُصغّر بـLANCZOS بلا هالة
  (نضرب اللون بالشفافية قبل التصغير، وبعدين نفكّ الضرب) — فالحدود تطلع حادة.
- ٣٢ و٢٤ و١٦: نفس الشكل ونفس ألوان المتجه، بس مرسومة بكسل بكسل. المتجه
  بتفاصيله وظلاله يذوب بهالمقاسات، فنشيل الأسطر الرفيعة والظلال، ونكتب PDF
  بخط بكسل (٣×٥ للمقاسين ١٦ و٢٤، و٥×٧ للـ٣٢) حتى تبقى الشارة واضحة.
"""
import io
import re
from pathlib import Path

import cairosvg
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
SOURCE = HERE / 'assets' / 'pdf-file-source.svg'
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]

BAR = re.compile(r'<rect x="242" y="(\d+)" width="\d+" height="12" rx="6" fill="url\(#barGrad\)"\s*/>')
SPECK_A = re.compile(r'<circle cx="276" cy="571" r="4\.5"[^>]*/>')
SPECK_B = re.compile(r'<circle cx="215" cy="400" r="3"[^>]*/>')
TEXT_GROUP = '<g fill="url(#pdfTextGrad)">'

# ألوان الهوية مأخوذة من المتجه نفسه
BODY = (142, 18, 54, 255)        # #8E1236
BODY_DARK = (110, 12, 41, 255)   # #6E0C29
BADGE = (88, 10, 32, 255)
GOLD = (233, 185, 73, 255)       # #E9B949
GOLD_LIGHT = (246, 220, 168, 255)
LINE = (238, 205, 200, 255)
WHITE = (255, 255, 255, 255)

FONT_SMALL = {   # ٣×٥
    'P': ('111', '101', '111', '100', '100'),
    'D': ('110', '101', '101', '101', '110'),
    'F': ('111', '100', '110', '100', '100'),
}
FONT_MEDIUM = {  # ٥×٧
    'P': ('11110', '10001', '10001', '11110', '10000', '10000', '10000'),
    'D': ('11110', '10001', '10001', '10001', '10001', '10001', '11110'),
    'F': ('11111', '10000', '10000', '11110', '10000', '10000', '10000'),
}


# ------------------------------------------------------------------ المتجه
def _variant(level):
    """نسخة من المتجه مناسبة للمقاس: full / medium."""
    svg = SOURCE.read_text(encoding='utf-8')
    if level == 'full':
        return svg
    svg = SPECK_A.sub('', svg)
    svg = SPECK_B.sub('', svg)
    keep = {'246', '334', '422', '510'}          # أربعة أسطر بدل تسعة
    svg = BAR.sub(lambda m: (f'<rect x="242" y="{int(m.group(1)) - 3}" width="286" '
                             f'height="18" rx="9" fill="url(#barGrad)"/>')
                  if m.group(1) in keep else '', svg)
    return svg


def _resize_rgba(image, size):
    """تصغير بلا هالة: نضرب اللون بالشفافية، نصغّر، وبعدين نفكّ الضرب."""
    data = np.asarray(image.convert('RGBA'), dtype=np.float32)
    alpha = data[:, :, 3:4] / 255.0
    premultiplied = np.concatenate([data[:, :, :3] * alpha, data[:, :, 3:4]], axis=2)
    small = np.asarray(Image.fromarray(premultiplied.round().clip(0, 255).astype(np.uint8),
                                       'RGBA').resize(size, Image.LANCZOS), dtype=np.float32)
    cover = small[:, :, 3:4] / 255.0
    colour = np.where(cover > 0.004, small[:, :, :3] / np.maximum(cover, 0.004), 0)
    out = np.concatenate([colour.clip(0, 255), small[:, :, 3:4]], axis=2)
    return Image.fromarray(out.round().astype(np.uint8), 'RGBA')


def render_vector(size):
    """يرسم المتجه بمقاس أكبر (×4–×8) ويرجّع صورة RGBA بالمقاس المطلوب."""
    scale = 8 if size <= 64 else 4
    png = cairosvg.svg2png(bytestring=_variant('full' if size >= 128 else 'medium').encode('utf-8'),
                           output_width=size * scale, output_height=size * scale)
    return _resize_rgba(Image.open(io.BytesIO(png)).convert('RGBA'), (size, size))


# --------------------------------------------------------- المقاسات الصغيرة
def _painter(size):
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    pixels = image.load()

    def box(x0, y0, x1, y1, colour):
        for y in range(max(0, y0), min(size, y1 + 1)):
            for x in range(max(0, x0), min(size, x1 + 1)):
                pixels[x, y] = colour
    return image, box


def _letters(box, font, x0, y0, colour=WHITE):
    x = x0
    for letter in 'PDF':
        for row, bits in enumerate(font[letter]):
            for col, bit in enumerate(bits):
                if bit == '1':
                    box(x + col, y0 + row, x + col, y0 + row, colour)
        x += len(font[letter][0]) + 1


def icon16():
    """١٦×١٦: ورقة بزاوية ذهبية وشارة PDF بحدود ذهبية."""
    image, box = _painter(16)
    box(3, 0, 13, 0, BODY_DARK)          # الورقة الخلفية تطلّ من فوق
    box(13, 0, 13, 11, BODY_DARK)        # ومن اليمين
    box(1, 1, 12, 13, BODY)              # الورقة الأمامية
    box(9, 1, 12, 1, GOLD)               # الزاوية المطوية
    box(12, 2, 12, 3, GOLD)
    box(10, 1, 11, 2, GOLD_LIGHT)
    box(11, 3, 12, 3, GOLD)
    box(3, 4, 9, 4, LINE)
    box(3, 6, 9, 6, LINE)
    box(0, 8, 12, 14, BADGE)             # الشارة
    box(0, 8, 12, 8, GOLD_LIGHT)
    box(0, 14, 12, 14, GOLD)
    box(0, 8, 0, 14, GOLD)
    box(12, 8, 12, 14, GOLD)
    _letters(box, FONT_SMALL, 1, 9)
    return image


def icon24():
    """٢٤×٢٤: نفس التصميم بمساحة أوسع للشارة والحروف."""
    image, box = _painter(24)
    box(4, 0, 18, 1, BODY_DARK)
    box(18, 1, 18, 16, BODY_DARK)
    box(1, 2, 17, 19, BODY)
    box(2, 1, 16, 1, BODY)
    box(2, 2, 2, 19, BODY)
    box(13, 1, 17, 2, GOLD)
    box(16, 2, 17, 4, GOLD)
    box(14, 1, 15, 2, GOLD_LIGHT)
    box(15, 3, 17, 4, GOLD)
    box(4, 6, 13, 7, LINE)
    box(4, 9, 13, 10, LINE)
    box(0, 12, 17, 21, BADGE)
    box(0, 12, 17, 12, GOLD_LIGHT)
    box(0, 21, 17, 21, GOLD)
    box(0, 12, 0, 21, GOLD)
    box(17, 12, 17, 21, GOLD)
    _letters(box, FONT_SMALL, 3, 14)
    return image


def icon32():
    """٣٢×٣٢: تفاصيل أكثر — زاوية مطوية بشكل مثلث وسطرين أعرض وحروف ٥×٧."""
    image, box = _painter(32)
    box(6, 0, 28, 1, BODY_DARK)          # الورقة الخلفية
    box(26, 2, 27, 19, BODY_DARK)
    box(2, 2, 25, 29, BODY)              # الورقة الأمامية
    box(3, 1, 24, 1, BODY)
    for corner in ((2, 2), (2, 29), (25, 29), (1, 3), (1, 2)):
        image.putpixel(corner, (0, 0, 0, 0))
    box(19, 2, 25, 2, GOLD)              # الزاوية المطوية
    box(23, 3, 25, 3, GOLD)
    box(24, 4, 25, 4, GOLD)
    box(25, 5, 25, 6, GOLD)
    box(20, 2, 22, 2, GOLD_LIGHT)
    box(23, 3, 24, 3, GOLD_LIGHT)
    box(24, 4, 24, 4, GOLD_LIGHT)
    box(6, 8, 18, 9, LINE)
    box(6, 13, 18, 14, LINE)
    box(0, 20, 24, 31, BADGE)            # الشارة
    box(0, 20, 24, 20, GOLD_LIGHT)
    box(0, 31, 24, 31, GOLD)
    box(0, 20, 0, 31, GOLD)
    box(24, 20, 24, 31, GOLD)
    _letters(box, FONT_MEDIUM, 4, 22)
    return image


PIXEL = {16: icon16, 24: icon24, 32: icon32}


def build(folder=None):
    folder = Path(folder or (HERE / 'assets'))
    folder.mkdir(parents=True, exist_ok=True)
    frames = [PIXEL[size]() if size in PIXEL else render_vector(size)
              for size, _ in SIZES]
    frames[-1].save(folder / 'pdf-file.png')
    frames[-1].save(folder / 'pdf-file.ico', sizes=SIZES, append_images=frames[:-1])
    print('wrote', folder / 'pdf-file.ico')
    return frames


if __name__ == '__main__':
    build()
