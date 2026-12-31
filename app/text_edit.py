# -*- coding: utf-8 -*-
"""تعديل النص: نغطّي الجزء المختار بلون الصفحة ونكتب النص الجديد فوقه.

الطريقة مقصودة: صندوق يرسمه المستخدم فوق النص القديم، مو استخراج النص الأصلي.
كثير من ملفات المطابع نصها مستخرج مشوّش (خطوط مدمجة، تشكيل، حروف عربية)،
والكتب الممسوحة ما فيها نص أصلاً — فالصندوق يشتغل على الكل.

التعديل يُرسم مباشرة فوق صورة الصفحة للعرض والطباعة، ويُدمج بالملف المحفوظ
كصفحة شفافة فوق الأصل (pypdf)، فيبقى النص الأصلي تحته بلا تغيير.
"""
from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter

ALIGNMENTS = [('right', 'يمين'), ('center', 'وسط'), ('left', 'يسار')]
DEFAULT_COLOUR = '#000000'
DEFAULT_BACKGROUND = '#FFFFFF'


class TextEditError(Exception):
    """رسالة عربية للمستخدم."""


def make_edit(x, y, w, h, text, size=None, colour=DEFAULT_COLOUR,
              background=DEFAULT_BACKGROUND, align='right', family='Tajawal'):
    """تعديل واحد: مستطيل بالنقاط (من فوق لليسار) والنص اللي ينكتب فوقه."""
    height = max(6.0, float(h))
    return {
        'x': float(x), 'y': float(y), 'w': max(4.0, float(w)), 'h': height,
        'text': str(text), 'size': float(size or max(6.0, height * 0.62)),
        'colour': colour or DEFAULT_COLOUR,
        'background': background or DEFAULT_BACKGROUND,
        'align': align if align in ('right', 'center', 'left') else 'right',
        'family': family or 'Tajawal',
    }


def build_overlay(width_pt, height_pt, edits, target):
    """صفحة PDF شفافة بمقاس الصفحة الأصلية، فيها التعديلات فقط."""
    if not edits:
        raise TextEditError('ما فيه تعديل ينكتب.')
    writer = QPdfWriter(str(target))
    writer.setPageSize(QPageSize(QSizeF(float(width_pt), float(height_pt)), QPageSize.Unit.Point))
    writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
    writer.setResolution(300)
    painter = QPainter(writer)
    if not painter.isActive():
        raise TextEditError('ما قدرنا نجهّز صفحة التعديل.')
    try:
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        scale = writer.resolution() / 72.0
        for edit in edits:
            rect = QRectF(edit['x'] * scale, edit['y'] * scale,
                          edit['w'] * scale, edit['h'] * scale)
            painter.fillRect(rect, QColor(edit.get('background') or DEFAULT_BACKGROUND))
            font = QFont(edit.get('family') or 'Tajawal')
            font.setPixelSize(max(1, int(round(edit['size'] * scale))))
            painter.setFont(font)
            painter.setPen(QColor(edit.get('colour') or DEFAULT_COLOUR))
            align = {'right': Qt.AlignRight, 'center': Qt.AlignHCenter}.get(
                edit.get('align'), Qt.AlignLeft)
            painter.drawText(rect, align | Qt.AlignVCenter | Qt.TextDontClip,
                             edit.get('text', ''))
    finally:
        painter.end()
    return Path(target)


def merge_overlays(source, target, overlays, temporary_dir):
    """يكتب الملف مع التعديلات: كل صفحة فيها تعديل يُدمج فوقها غلافها.

    overlays: {رقم الصفحة في الملف الأصلي: [(عرض، ارتفاع، تعديلات), ...]}
    """
    import pypdf

    reader = pypdf.PdfReader(str(source))
    writer = pypdf.PdfWriter()
    temporary_dir = Path(temporary_dir)
    for index, page in enumerate(reader.pages):
        writer.add_page(page)
        edits = overlays.get(index)
        if not edits:
            continue
        box = page.mediabox
        width = float(box.width)
        height = float(box.height)
        overlay_path = temporary_dir / f'overlay-{index}.pdf'
        build_overlay(width, height, edits, overlay_path)
        overlay_page = pypdf.PdfReader(str(overlay_path)).pages[0]
        writer.pages[-1].merge_page(overlay_page)
    with open(target, 'wb') as handle:
        writer.write(handle)
    return Path(target)
