# -*- coding: utf-8 -*-
"""فتح ملف PDF وقراءته: عدد الصفحات، المقاسات، الرسم، النص، والبحث.

المحرك PDFium (pypdfium2) — رخصة BSD، تصلح لبرنامج مغلق المصدر.
هذي الوحدة ما تعرف شي عن Qt غير تحويل الصفحة المرسومة إلى QImage.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QRectF, Qt

import pypdfium2 as pdfium
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QTransform

ARABIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')
DIACRITICS = re.compile('[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]')
LETTER_FOLD = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ئ': 'ي',
                             'ؤ': 'و', 'ة': 'ه', 'ک': 'ك', 'ی': 'ي'})


class PdfError(Exception):
    """رسالة عربية تصلح تتنعرض للمستخدم."""


def normalize(text):
    """نص مقارن: بلا تشكيل، وبلا فروق الألف والهمزة، وأرقام عربية تصير إنجليزية."""
    text = DIACRITICS.sub('', text).replace('\u0640', '')
    text = text.translate(ARABIC_DIGITS).translate(LETTER_FOLD)
    return re.sub(r'\s+', ' ', text).lower()


def normalize_mapped(text):
    """مثل normalize لكن مع خريطة ترجع كل حرف إلى موضعه بالنص الأصلي.

    الخريطة ضرورية حتى نعرف أي حرف بالنص الأصلي يطابق البحث، فنرسم المربع
    على مكانه الصح بالصفحة.
    """
    out = []
    mapping = []
    previous_space = False
    for index, char in enumerate(text):
        if char in '\r\n\t':
            char = ' '
        if DIACRITICS.match(char) or char == '\u0640':
            continue
        folded = char.translate(ARABIC_DIGITS).translate(LETTER_FOLD).lower()
        for piece in folded:
            if piece == ' ':
                if previous_space:
                    continue
                previous_space = True
            else:
                previous_space = False
            out.append(piece)
            mapping.append(index)
    return ''.join(out), mapping


@dataclass
class PageSpec:
    """صفحة في خطة العرض: مصدرها (None = صفحة فارغة)، دورانها، وتعديلات نصها."""
    source: int | None
    rotation: int = 0
    blank: tuple = (595.0, 842.0)
    edits: list = field(default_factory=list)

    def copy(self):
        return PageSpec(self.source, self.rotation, self.blank,
                        [dict(edit) for edit in self.edits])


@dataclass
class PagePlan:
    """ترتيب الصفحات المعروض. كل عملية تحفظ نسخة للرجوع عنها (Undo)."""
    specs: list = field(default_factory=list)
    history: list = field(default_factory=list)
    label: str = ''

    @classmethod
    def straight(cls, count):
        return cls(specs=[PageSpec(i) for i in range(count)])

    def __len__(self):
        return len(self.specs)

    # ------------------------------------------------------------- history
    def snapshot(self, label=''):
        self.history.append(([spec.copy() for spec in self.specs], self.label))
        self.history = self.history[-40:]
        self.label = label

    def can_undo(self):
        return bool(self.history)

    def undo(self):
        if not self.history:
            return False
        specs, label = self.history.pop()
        self.specs = specs
        self.label = label
        return True

    def changed(self):
        return bool(self.history) or any(
            spec.source != index or spec.rotation or spec.edits
            for index, spec in enumerate(self.specs))


class PdfDocument:
    """ملف PDF مفتوح: يرسم الصفحات ويعطي نصها، ويحترم خطة الصفحات."""

    def __init__(self, path):
        self.path = str(path)
        self.origin_path = str(path)
        self._title = ''
        self._inplace_history = []
        try:
            self.doc = pdfium.PdfDocument(self.path)
        except Exception as error:  # pdfium يرمي أنواع مختلفة على ملف خرب
            raise PdfError(f'ما قدرنا نفتح الملف: {Path(path).name}') from error
        self.count = len(self.doc)
        if self.count == 0:
            raise PdfError('الملف بلا صفحات.')
        self.plan = PagePlan.straight(self.count)
        self._textpages = {}

    # ------------------------------------------------------------- basics
    def close(self):
        for page, textpage in self._textpages.values():
            try:
                textpage.close()
            except Exception:
                pass
            try:
                page.close()
            except Exception:
                pass
        self._textpages.clear()
        try:
            self.doc.close()
        except Exception:
            pass

    def title(self):
        if self._title:
            return self._title
        try:
            meta = self.doc.get_metadata_dict() or {}
        except Exception:
            meta = {}
        name = (meta.get('Title') or '').strip()
        return name or Path(self.origin_path).stem

    def folder(self):
        """مجلد الملف الأصلي (لا المجلد المؤقت للتعديلات)."""
        return Path(self.origin_path).parent

    # --------------------------------------------------- التعديل المباشر
    def has_text(self, index):
        return bool((self.text(index) or '').strip())

    def inplace_edit(self, index, box, text, fit=False):
        """تعديل مباشر: نعيد كتابة محتوى الصفحة ونفتح النسخة الجديدة فوراً."""
        import tempfile

        from . import inplace

        spec = self.plan.specs[index]
        source = index if spec.source is None else spec.source
        folder = Path(tempfile.mkdtemp(prefix='multaqa-inplace-'))
        target = folder / 'edited.pdf'
        info = inplace.replace(self.path, source, box, text, target, fit=fit)
        self._swap_document(target)
        return info

    def _swap_document(self, target):
        for page, textpage in self._textpages.values():
            try:
                textpage.close()
            except Exception:
                pass
            try:
                page.close()
            except Exception:
                pass
        self._textpages.clear()
        self._inplace_history.append(self.path)
        try:
            self.doc.close()
        except Exception:
            pass
        self.path = str(target)
        self.doc = pdfium.PdfDocument(self.path)

    def can_undo_inplace(self):
        return bool(self._inplace_history)

    def undo_inplace(self):
        if not self._inplace_history:
            return False
        previous = self._inplace_history.pop()
        for page, textpage in self._textpages.values():
            try:
                textpage.close()
            except Exception:
                pass
            try:
                page.close()
            except Exception:
                pass
        self._textpages.clear()
        try:
            self.doc.close()
        except Exception:
            pass
        self.path = previous
        self.doc = pdfium.PdfDocument(self.path)
        return True

    def page_count(self):
        return len(self.plan)

    def _raw_size(self, source):
        try:
            width, height = self.doc.get_page_size(source)
        except Exception:
            return 595.0, 842.0
        return float(width), float(height)

    def size(self, index):
        """مقاس الصفحة بالنقاط بعد الدوران (w, h)."""
        spec = self.plan.specs[index]
        if spec.source is None:
            width, height = spec.blank
        else:
            width, height = self._raw_size(spec.source)
        if spec.rotation % 180:
            return height, width
        return width, height

    # ------------------------------------------------------------ drawing
    def render(self, index, scale=1.0):
        """يرسم صفحة ويرجعها QImage بصيغة BGRA. scale=1 يعني 72 نقطة/إنش."""
        spec = self.plan.specs[index]
        width, height = self.size(index)
        pixel_w = max(1, int(round(width * scale)))
        pixel_h = max(1, int(round(height * scale)))
        if spec.source is None:
            image = QImage(pixel_w, pixel_h, QImage.Format.Format_ARGB32)
            image.fill(0xFFFFFFFF)
            return image
        page = self.doc.get_page(spec.source)
        try:
            bitmap = page.render(scale=scale, rotation=spec.rotation)
            buffer = bitmap.buffer
            image = QImage(bytes(buffer), bitmap.width, bitmap.height,
                           bitmap.stride, QImage.Format.Format_BGR888)
            # نسخة مستقلة: مخزن pdfium يتحرر بعد إغلاق الصفحة
            image = image.copy()
            if spec.edits:
                _paint_edits(image, spec.edits, scale)
            return image
        finally:
            page.close()

    # --------------------------------------------------------------- text
    def _textpage(self, source):
        """صفحة النص محفوظة مع صفحتها: إغلاق الصفحة يبطل نصها في pdfium."""
        cached = self._textpages.get(source)
        if cached is not None:
            return cached[1]
        page = self.doc.get_page(source)
        textpage = page.get_textpage()
        self._textpages[source] = (page, textpage)
        return textpage

    def text(self, index):
        spec = self.plan.specs[index]
        if spec.source is None:
            return ''
        try:
            return self._textpage(spec.source).get_text_range() or ''
        except Exception:
            return ''

    def run_at(self, index, x, y):
        """السطر الواقع تحت نقطة (نقاط بإحداثيات الصفحة، أصلها أسفل يسار)."""
        from . import inplace

        spec = self.plan.specs[index]
        if spec.source is None:
            return None
        try:
            return inplace.run_at(self._textpage(spec.source), x, y)
        except Exception:
            return None

    def search(self, index, needle):
        """مواضع كلمة بالصفحة، كمستطيلات بالنقاط (إحداثيات الصفحة الأصلية).

        يرجع قائمة، كل عنصر قائمة مستطيلات (x0, y0, x1, y1) لسطر واحد من الكلمة.
        """
        spec = self.plan.specs[index]
        if spec.source is None or not needle.strip():
            return []
        text = self.text(index)
        if not text:
            return []
        folded_text, mapping = normalize_mapped(text)
        folded_needle = normalize(needle).strip()
        if not folded_needle:
            return []
        textpage = self._textpage(spec.source)
        hits = []
        start = folded_text.find(folded_needle)
        while start != -1:
            first = mapping[start]
            last = mapping[min(start + len(folded_needle) - 1, len(mapping) - 1)]
            boxes = []
            for char_index in range(first, last + 1):
                try:
                    left, bottom, right, top = textpage.get_charbox(char_index)
                except Exception:
                    continue
                if right <= left or top <= bottom:
                    continue
                boxes.append((left, top, right, bottom))
            hits.append(_group_lines(boxes))
            start = folded_text.find(folded_needle, start + len(folded_needle))
            if len(hits) > 200:
                break
        return [hit for hit in hits if hit]

    def lines(self, index, tolerance=4.0):
        """سطور النص بمواضعها على الصفحة المعروضة (نقاط، من فوق لليسار)."""
        spec = self.plan.specs[index]
        if spec.source is None:
            return []
        text = self.text(index)
        if not text:
            return []
        textpage = self._textpage(spec.source)
        rows = {}
        for position, char in enumerate(text):
            if char in '\r\n':
                continue
            try:
                left, bottom, right, top = textpage.get_charbox(position)
            except Exception:
                continue
            if right <= left or top <= bottom:
                continue
            key = round((top + bottom) / 2 / tolerance)
            rows.setdefault(key, []).append((position, left, bottom, right, top, char))
        out = []
        for key in sorted(rows, reverse=True):
            chars = rows[key]
            # النص بترتيبه المنطقي (زي ما انكتب)، والمربع من صناديق الحروف
            line = ''.join(char for _, *_, char in sorted(chars, key=lambda item: item[0])).strip()
            if not line:
                continue
            left = min(item[1] for item in chars)
            right = max(item[3] for item in chars)
            bottom = min(item[2] for item in chars)
            top = max(item[4] for item in chars)
            box = self.display_box(index, (left, bottom, right, top))
            if box is None:
                continue
            out.append({'text': line,
                        'x': box.x(), 'y': box.y(), 'w': box.width(), 'h': box.height(),
                        'size': max(5.0, (top - bottom) * 0.92)})
        return out

    def display_box(self, index, box):
        """مستطيل من pdfium (يسار، تحت، يمين، فوق) إلى مستطيل الشاشة (فوق-يسار)."""
        left, bottom, right, top = box
        spec = self.plan.specs[index]
        if spec.source is None:
            return None
        width, height = self._raw_size(spec.source)
        rect = QRectF(left, height - top, max(1.0, right - left), max(1.0, top - bottom))
        transform = display_transform(spec.rotation, width, height)
        return transform.mapRect(rect)

    def search_all(self, needle, progress=None, cancelled=None):
        """كل الصفحات: [(رقم الصفحة, مستطيلات), ...]."""
        results = []
        for index in range(len(self.plan)):
            if cancelled is not None and cancelled():
                break
            found = self.search(index, needle)
            if found:
                results.append((index, found))
            if progress is not None:
                progress(index + 1, len(self.plan))
        return results


def _paint_edits(image, edits, scale=1.0):
    """يرسم تعديلات النص فوق صورة الصفحة (إحداثيات العرض، نقاط)."""
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        for edit in edits:
            rect = QRectF(edit['x'] * scale, edit['y'] * scale,
                          edit['w'] * scale, edit['h'] * scale)
            painter.fillRect(rect, QColor(edit.get('background') or '#FFFFFF'))
            font = QFont(edit.get('family') or 'Tajawal')
            font.setPixelSize(max(1, int(round(edit['size'] * scale))))
            painter.setFont(font)
            painter.setPen(QColor(edit.get('colour') or '#000000'))
            painter.drawText(rect, Qt.AlignRight | Qt.AlignVCenter | Qt.TextDontClip,
                             edit.get('text', ''))
    finally:
        painter.end()


def display_transform(rotation, width, height):
    """تحويل من إحداثيات الصفحة (من تحت لليسار) إلى إحداثيات العرض بعد الدوران."""
    transform = QTransform()
    if rotation % 360 == 90:
        transform.translate(height, 0)
        transform.rotate(90)
    elif rotation % 360 == 180:
        transform.translate(width, height)
        transform.rotate(180)
    elif rotation % 360 == 270:
        transform.translate(0, width)
        transform.rotate(270)
    return transform


def _group_lines(boxes, tolerance=4.0):
    """يجمع مستطيلات الحروف بسطر واحد، فينرسم مستطيل واحد لكل سطر."""
    if not boxes:
        return []
    boxes = sorted(boxes, key=lambda box: (round(box[1] / tolerance), box[0]))
    lines = []
    current = [boxes[0]]
    for box in boxes[1:]:
        if abs(box[1] - current[-1][1]) <= tolerance:
            current.append(box)
        else:
            lines.append(current)
            current = [box]
    lines.append(current)
    out = []
    for line in lines:
        left = min(box[0] for box in line)
        right = max(box[2] for box in line)
        bottom = max(box[3] for box in line)
        height = max(1.0, bottom - min(box[1] for box in line))
        # صندوق الحرف في pdfium ضيق (حدود الحرف نفسه)، فنوسعه لسطر كامل حتى
        # يبان التظليل شريطا على الكلمة، مو خطا تحت الحرف.
        out.append((left, bottom - height * 1.85, right, bottom + height * 0.30))
    return out
