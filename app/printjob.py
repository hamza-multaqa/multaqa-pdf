# -*- coding: utf-8 -*-
"""الطباعة: نطاق الصفحات، ترتيب الأوراق (2 بالورقة وكتيّب)، التسعير، والتنفيذ.

التسعير نفس حساب تطبيق المكتبة: الورقة = وجه مطبوع، والصفحتين على وجه واحد،
فالسعر = عدد الأوراق × سعر الورقة. القلب (duplex) يوفّر ورقاً وما يغيّر السعر.
"""
import math
from dataclasses import dataclass, field

from PySide6.QtCore import QMarginsF, QRectF, QSizeF, QThread, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPageLayout, QPageSize, QPdfWriter, QTransform
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

from .doc import ARABIC_DIGITS

PAPER_CHOICES = ['A4', 'A5', 'A3', 'Letter', 'Legal', 'B5', 'A6']

SIDES_LABELS = {
    'single': 'وجه واحد',
    'duplex_long': 'وجهين — قلب طويل',
    'duplex_short': 'وجهين — قلب قصير',
    'manual': 'وجهين — قلب يدوي',
}


class RangeError(ValueError):
    """رسالة عربية عن نطاق صفحات غير مفهوم."""


# ------------------------------------------------------------------ النطاق
def parse_pages(text, total):
    """'1-5, 8, 11-' تعني [0,1,2,3,4,7,10,11,...] (ترقيم من صفر).

    يقبل الأرقام العربية، والمدى المفتوح من الطرفين، ويتجاهل الفراغات.
    """
    picked = []
    seen = set()
    if total <= 0:
        return picked
    cleaned = (text or '').translate(ARABIC_DIGITS).replace('،', ',').replace('–', '-')
    for piece in cleaned.replace(' ', '').split(','):
        if not piece:
            continue
        if '-' in piece:
            start_text, _, end_text = piece.partition('-')
            start = int(start_text) if start_text.strip() else 1
            end = int(end_text) if end_text.strip() else total
            if start > end:
                start, end = end, start
            span = range(max(1, start), min(total, end) + 1)
        else:
            try:
                number = int(piece)
            except ValueError as error:
                raise RangeError(f'ما فهمنا «{piece}» — اكتب مثلاً 1-5, 8') from error
            span = [number] if 1 <= number <= total else []
        for number in span:
            index = number - 1
            if 0 <= index < total and index not in seen:
                seen.add(index)
                picked.append(index)
    if not picked:
        raise RangeError('النطاق فاضي — تأكد من أرقام الصفحات.')
    return picked


def select_pages(total, mode='all', range_text='', parity='all', reverse=False, current=0):
    """يختار صفحات الطباعة: الكل، أو الحالية، أو نطاق مكتوب، مع فردي/زوجي وترتيب معكوس."""
    if mode == 'current':
        picked = [max(0, min(total - 1, current))]
    elif mode == 'range':
        picked = parse_pages(range_text, total)
    else:
        picked = list(range(total))
    if parity == 'odd':
        picked = [index for index in picked if index % 2 == 0]
    elif parity == 'even':
        picked = [index for index in picked if index % 2 == 1]
    if reverse:
        picked = list(reversed(picked))
    return picked


# --------------------------------------------------------------- ترتيب الأوراق
def build_sides(pages, pages_per_sheet=2, booklet=False):
    """يرتب الصفحات على أوجه الأوراق.

    عادي: كل وجه يحمل pages_per_sheet صفحات بالترتيب، والناقص يتكمّل بفراغ.
    كتيّب: ترتيب الخياطة الوسطية (saddle stitch)، والعدد يتكمّل لأقرب مضاعف 4.
    """
    if not pages:
        return []
    if booklet:
        return _booklet_sides(pages)
    per = max(1, int(pages_per_sheet))
    sides = []
    for start in range(0, len(pages), per):
        side = list(pages[start:start + per])
        while len(side) < per:
            side.append(None)
        sides.append(side)
    return sides


def _booklet_sides(pages):
    """ترتيب الكتيّب: الوجه الأمامي (آخر صفحة، أول صفحة)، والخلفي (ثاني، قبل الأخير)."""
    ordered = list(pages)
    while len(ordered) % 4:
        ordered.append(None)
    total = len(ordered)
    sides = []
    for sheet in range(total // 4):
        sides.append([ordered[total - 1 - 2 * sheet], ordered[2 * sheet]])
        sides.append([ordered[2 * sheet + 1], ordered[total - 2 - 2 * sheet]])
    return sides


def sheet_count(pages, pages_per_sheet=2, booklet=False):
    """عدد الأوجه المسعّرة. تقبل قائمة صفحات أو عددها."""
    count = pages if isinstance(pages, int) else len(pages)
    if count <= 0:
        return 0
    if booklet:
        padded = count + (-count % 4)
        return padded // 2
    per = max(1, int(pages_per_sheet))
    return math.ceil(count / per)


# ------------------------------------------------------------------- التسعير
@dataclass
class Cost:
    pages: int
    sides: int            # الأوراق المسعّرة (كل وجه)
    paper_sheets: int     # ورق فعلي بعد القلب
    copies: int
    rate: int
    total: int
    duplex: bool

    def explain(self):
        parts = [f'{self.pages} صفحة']
        if self.duplex:
            parts.append(f'{self.paper_sheets} ورقة ورق')
        return ' · '.join(parts)


def estimate(pages, pages_per_sheet=2, copies=1, rate=40, duplex=True, booklet=False):
    """يحسب الأوراق والسعر بنفس حساب تطبيق المكتبة.

    sides = عدد الأوجه المسعّرة = ceil(الصفحات / صفحات بالوجه). القلب ما يغيّرها.
    """
    pages = max(0, int(pages))
    copies = max(1, int(copies))
    rate = max(0, int(rate))
    sides = sheet_count(pages, pages_per_sheet, booklet) if pages else 0
    paper_sheets = math.ceil(sides / 2) if duplex else sides
    return Cost(pages=pages, sides=sides, paper_sheets=paper_sheets, copies=copies,
                rate=rate, total=sides * copies * rate, duplex=duplex)


# --------------------------------------------------------------- الرسم على الورق
def _page_image(document, index, cell_w, cell_h, auto_rotate=True, max_scale=4.0):
    """يرسم صفحة بمقاس الخانة (بكسل)، مع تدوير تلقائي إذا كان الاتجاه معاكساً."""
    width_pt, height_pt = document.size(index)
    rotate = auto_rotate and ((width_pt > height_pt) != (cell_w > cell_h))
    target_w, target_h = (height_pt, width_pt) if rotate else (width_pt, height_pt)
    scale = min(cell_w / max(1.0, target_w), cell_h / max(1.0, target_h))
    scale = max(0.2, min(max_scale, scale))
    image = document.render(index, scale=scale)
    if rotate:
        image = image.transformed(QTransform().rotate(90))
    return image


def compose_side(painter, document, side, rect, auto_rotate=True, gap=8.0, frame=False):
    """يرسم وجه واحد: الصفحات موزعة على خانات متساوية داخل rect (بالبكسل)."""
    cells = len(side)
    if not cells:
        return
    if cells == 1:
        boxes = [QRectF(rect)]
    else:
        cell_w = (rect.width() - gap * (cells - 1)) / cells
        boxes = [QRectF(rect.x() + i * (cell_w + gap), rect.y(), cell_w, rect.height())
                 for i in range(cells)]
    for box, index in zip(boxes, side):
        if index is None:
            continue
        image = _page_image(document, index, box.width(), box.height(), auto_rotate)
        target = QSizeF(image.width(), image.height())
        target.scale(QSizeF(box.width(), box.height()), Qt.KeepAspectRatio)
        left = box.x() + (box.width() - target.width()) / 2
        top = box.y() + (box.height() - target.height()) / 2
        place = QRectF(left, top, target.width(), target.height())
        painter.drawImage(place, image)
        if frame:
            painter.setPen(QColor(0, 0, 0, 60))
            painter.drawRect(place)


def preview_sheet(document, side, width=320, auto_rotate=True, gap=8.0):
    """صورة معاينة للوجه الأول قبل الطباعة."""
    if not side:
        return QImage()
    first = next((index for index in side if index is not None), None)
    if first is None:
        return QImage()
    width_pt, height_pt = document.size(first)
    cells = len([index for index in side if index is not None]) or 1
    sheet_w = width * cells
    sheet_h = int(sheet_w * (height_pt / max(1.0, width_pt)))
    image = QImage(sheet_w, sheet_h, QImage.Format.Format_ARGB32)
    image.fill(0xFFFFFFFF)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    try:
        compose_side(painter, document, side, QRectF(0, 0, sheet_w, sheet_h),
                     auto_rotate=auto_rotate, gap=gap, frame=True)
    finally:
        painter.end()
    return image


# -------------------------------------------------------------------- الطابعات
def available_printers():
    try:
        return [printer.printerName() for printer in QPrinterInfo.availablePrinters()]
    except Exception:
        return []


def default_printer():
    try:
        return QPrinterInfo.defaultPrinter().printerName()
    except Exception:
        return ''


def paper_sizes_for(printer_name):
    """مقاسات الورق اللي تعرضها الطابعة نفسها، مع المقاسات المعروفة أولاً."""
    names = list(PAPER_CHOICES)
    try:
        info = QPrinterInfo.printerInfo(printer_name) if printer_name else QPrinterInfo.defaultPrinter()
        for size in info.supportedPageSizes():
            label = size.name()
            if label and label not in names:
                names.append(label)
    except Exception:
        pass
    return names


def page_size_for(name):
    mapping = {
        'A4': QPageSize.A4, 'A5': QPageSize.A5, 'A3': QPageSize.A3, 'A6': QPageSize.A6,
        'Letter': QPageSize.Letter, 'Legal': QPageSize.Legal, 'B5': QPageSize.B5,
    }
    if name in mapping:
        return QPageSize(mapping[name])
    return QPageSize(name)


# ------------------------------------------------------------------ عامل الطباعة
class PrintWorker(QThread):
    """يطبع وجه واحد أو أكثر في الخلفية، ويگول كم صفحة خلصت."""

    progress = Signal(int, int)          # (خلص, المجموع)
    failed = Signal(str)
    finished_ok = Signal(bool)           # True إذا كمّلت، False إذا انلغت

    def __init__(self, document, sides, printer_name, paper, landscape, duplex, copies,
                 auto_rotate=True, parent=None):
        super().__init__(parent)
        self.document = document
        self.sides = sides
        self.printer_name = printer_name
        self.paper = paper
        self.landscape = landscape
        self.duplex = duplex
        self.copies = copies
        self.auto_rotate = auto_rotate
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    def run(self):
        painter = None
        try:
            printer = QPrinter(QPrinter.HighResolution)
            if self.printer_name:
                printer.setPrinterName(self.printer_name)
            printer.setPageSize(page_size_for(self.paper))
            printer.setPageOrientation(QPageLayout.Landscape if self.landscape
                                       else QPageLayout.Portrait)
            printer.setPageMargins(QMarginsF(6, 6, 6, 6), QPageLayout.Millimeter)
            if self.duplex == 'duplex_long':
                printer.setDuplex(QPrinter.DuplexLongSide)
            elif self.duplex == 'duplex_short':
                printer.setDuplex(QPrinter.DuplexShortSide)
            else:
                printer.setDuplex(QPrinter.DuplexNone)
            printer.setCopyCount(max(1, int(self.copies)))
            printer.setFullPage(False)
            if not printer.isValid():
                self.failed.emit('الطابعة مو جاهزة — تأكد إنها موصولة ومختارة.')
                return
            painter = QPainter()
            if not painter.begin(printer):
                self.failed.emit('ما قدرنا نبدأ الطباعة على هذي الطابعة.')
                return
            resolution = printer.resolution()
            rect = printer.pageLayout().paintRectPixels(resolution)
            total = len(self.sides)
            for position, side in enumerate(self.sides):
                if self.cancelled:
                    try:
                        printer.abort()
                    except Exception:
                        pass
                    self.finished_ok.emit(False)
                    return
                compose_side(painter, self.document, side, QRectF(rect), self.auto_rotate)
                if position != total - 1:
                    if not printer.newPage():
                        self.failed.emit('الطابعة رفضت تكملة الصفحات.')
                        return
                self.progress.emit(position + 1, total)
            painter.end()
            painter = None
            self.finished_ok.emit(True)
        except Exception as error:
            self.failed.emit(f'خطأ بالطباعة: {error}')
        finally:
            if painter is not None:
                try:
                    painter.end()
                except Exception:
                    pass


def export_sides_to_pdf(document, sides, target, paper='A4', landscape=True, auto_rotate=True):
    """يكتب الأوجه في ملف PDF بدل الطابعة (اختبار وتصدير)."""
    writer = QPdfWriter(str(target))
    writer.setPageSize(page_size_for(paper))
    writer.setPageOrientation(QPageLayout.Landscape if landscape else QPageLayout.Portrait)
    writer.setResolution(150)
    painter = QPainter(writer)
    try:
        rect = writer.pageLayout().paintRectPixels(writer.resolution())
        for position, side in enumerate(sides):
            if position:
                writer.newPage()
            compose_side(painter, document, side, QRectF(rect), auto_rotate)
    finally:
        painter.end()
    return target
