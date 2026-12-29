# -*- coding: utf-8 -*-
"""يرسم أيقونة البرنامج (assets/icon.ico و icon.png) بلا ملفات خارجية."""
from pathlib import Path

from PIL import Image, ImageDraw

MAROON = (128, 20, 53, 255)
MAROON_DARK = (74, 6, 32, 255)
GOLD = (243, 193, 94, 255)
PAPER = (247, 242, 233, 255)


def build(size=512):
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    radius = int(size * 0.22)
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=MAROON)
    draw.rounded_rectangle([0, int(size * 0.55), size - 1, size - 1], radius=radius,
                           fill=MAROON_DARK)
    # ورقة بيضاء بزاوية مطوية
    left, top, right, bottom = size * 0.28, size * 0.20, size * 0.72, size * 0.80
    fold = size * 0.13
    draw.polygon([(left, top), (right - fold, top), (right, top + fold), (right, bottom),
                  (left, bottom)], fill=PAPER)
    draw.polygon([(right - fold, top), (right - fold, top + fold), (right, top + fold)],
                 fill=(214, 205, 193, 255))
    # سطر ذهبي: دلالة على الكتاب
    for index in range(3):
        y = top + size * 0.30 + index * size * 0.10
        width = size * (0.30 if index < 2 else 0.18)
        draw.rounded_rectangle([left + size * 0.06, y, left + size * 0.06 + width, y + size * 0.035],
                               radius=size * 0.02, fill=(190, 178, 166, 255))
    # شريط ذهبي أسفل الورقة
    draw.rounded_rectangle([left + size * 0.06, bottom - size * 0.10,
                            left + size * 0.20, bottom - size * 0.045],
                           radius=size * 0.015, fill=GOLD)
    return image


def main():
    folder = Path(__file__).resolve().parent.parent / 'assets'
    folder.mkdir(parents=True, exist_ok=True)
    image = build(512)
    image.save(folder / 'icon.png')
    image.save(folder / 'icon.ico', sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                                           (64, 64), (128, 128), (256, 256)])
    print('wrote', folder / 'icon.ico')


if __name__ == '__main__':
    main()
