# -*- coding: utf-8 -*-
"""يدوّر حواف الأيقونة الرسمية إلى شكل squircle ويجعل الخارج شفافاً.

الرسم داخل الأيقونة يبقى كما هو تماماً؛ التغيير على الشكل الخارجي فقط:
الخلفية البيضاء تصير بحواف مدوّرة مثل أيقونة تطبيق المكتبة، وما برّاها شفاف.
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / 'assets'
SOURCE = ASSETS / 'icon-flat.png'      # الشعار الرسمي بحوافه الأصلية
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def squircle_mask(size, radius_ratio=0.225, supersample=4):
    """قناع squircle: مستطيل بحواف مدوّرة ناعمة، بحواف مصقولة."""
    big = size * supersample
    mask = Image.new('L', (big, big), 0)
    draw = ImageDraw.Draw(mask)
    inset = int(big * 0.0)
    radius = int(big * radius_ratio)
    draw.rounded_rectangle([inset, inset, big - 1 - inset, big - 1 - inset],
                           radius=radius, fill=255)
    return mask.resize((size, size), Image.LANCZOS)


def main():
    art = Image.open(SOURCE).convert('RGB')
    size = art.width
    rounded = art.convert('RGBA')
    rounded.putalpha(squircle_mask(size))
    rounded.save(ASSETS / 'icon-1024.png')
    rounded.resize((512, 512), Image.LANCZOS).save(ASSETS / 'icon.png')
    rounded.save(ASSETS / 'icon.ico', sizes=SIZES)
    print('wrote', ASSETS / 'icon.ico')


if __name__ == '__main__':
    main()
