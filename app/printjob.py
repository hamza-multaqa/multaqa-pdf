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

from . import mediatype, printing
from .doc import ARABIC_DIGITS

PAPER_CHOICES = ['A4', 'A5', 'A3', 'Letter', 'Legal', 'B5', 'A6']

# خدمات المكتبة: (المفتاح، الاسم، السعر الثابت) — تُضاف على سعر الأوراق.
SERVICES = [
    ('spiral', 'سبايرول', 1000),
    ('press', 'كبس', 500),
]
SERVICE_NAMES = {key: name for key, name, _ in SERVICES}
SERVICE_PRICES = {key: price for key, _, price in SERVICES}

# نوع الحبر: أسود أو ملون. سعر الملون للورقة، ويبقى قابلاً للتعديل في النافذة.
COLOUR_RATE_DEFAULT = 100
INK_OPTIONS = [('black', 'أسود'), ('colour', 'ملون')]

ADDON_SPIRAL = SERVICE_PRICES['spiral']     # أسماء قديمة، تُبقى للتوافق
ADDON_PRESS = SERVICE_PRICES['press']
# قاعدة الإضافات: لكل نسخة — صاحب المطبعة أكّدها (رسمه: سبايرول 2 نسخة = 2,000).
# القاعدة بمكان واحد: بدّلها هنا فقط ولا تحسبها في أي مكان ثاني.
#   'order' = مرة واحدة للطلب · 'copy' = لكل نسخة
ADDON_MODE = 'copy'

# كثافة رسم الوجه قبل إرساله للطابعة. الطابعة عادة تعلن 1200 نقطة/إنش، ورسم
# وجه A4 بهذي الكثافة يعني صورة بحجم ~550 ميجا للوجه الواحد — بطيء جداً على
# شبّاك فيه زبون واقف. 300 نقطة/إنش حادّة للطباعة وأسرع بمرات.
PRINT_DPI = 300


def _layout_rect(printer, full=False):
    """مستطيل الورقة أو مساحة الطباعة بالبكسل الأصلي للطابعة."""
    layout = printer.pageLayout()
    if full and hasattr(layout, 'fullRectPixels'):
        return layout.fullRectPixels(printer.resolution())
    return layout.paintRectPixels(printer.resolution())


def _scaled(rect, printer, dpi):
    factor = float(dpi) / max(1, printer.resolution())
    return QSizeF(max(1.0, rect.width() * factor), max(1.0, rect.height() * factor))


def side_area(printer, dpi=PRINT_DPI):
    """مقاس صورة الوجه = الورقة كاملة، بكثافة الطباعة المختارة.

    كروم يرسم صفحة الـPDF على الورقة كاملة (مو على مساحة الطباعة الضيقة):
    صفحة A4 على ورق A4 تطلع ١٠٠٪ بلا فراغات، وأطراف الصفحة تنقص بس بمقدار
    هامش الطابعة نفسه — نفس اللي يصير بكروم بالضبط.
    """
    return _scaled(_layout_rect(printer, full=True), printer, dpi)


def printable_area(printer, dpi=PRINT_DPI):
    """مقاس مساحة الطباعة الحقيقية للطابعة (الورقة ناقص هوامش الجهاز)."""
    return _scaled(_layout_rect(printer, full=False), printer, dpi)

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
    sides: int            # الأوجه المطبوعة بعد 2-up
    charged: int          # الأوراق اللي ينحسب عليها السعر (حساب المكتبة)
    paper_sheets: int     # ورق فعلي
    copies: int
    rate: int
    total: int
    duplex: bool
    sheets_total: int = 0     # سعر الأوراق وحده
    spiral: int = 0           # نصيب تغليف الحلزون
    press: int = 0            # نصيب الكبس الحراري/الدبوس
    addons: int = 0           # مجموع الخدمات
    ink: str = 'black'        # أسود أو ملون
    unit_rate: int = 0        # سعر الورقة المستخدم فعلاً


def services_total(services=None, copies=1, mode=None, prices=None):
    """قيمة كل خدمة على حدة، ومجموعها، حسب قاعدة ADDON_MODE."""
    chosen = services or {}
    rule = mode or ADDON_MODE
    times = max(1, int(copies)) if rule == 'copy' else 1
    override = prices or {}
    parts = {}
    for key, _, price in SERVICES:
        value = int(override.get(key, price))
        parts[key] = value * times if chosen.get(key) else 0
    return parts, sum(parts.values())


def addon_total(spiral=False, press=False, copies=1, mode=None):
    """(سبايرول، كبس، المجموع) — توافق للنداءات القديمة."""
    parts, total = services_total({'spiral': spiral, 'press': press}, copies, mode)
    return parts['spiral'], parts['press'], total


def page_has_colour(document, index, tolerance=26):
    """هل الصفحة فيها لون؟ نرسمها صغيرة ونفحص تشبّع البكسل — سريع ولا يلمس الملف."""
    try:
        image = document.render(index, scale=0.18)
    except Exception:
        return False
    if image.isNull():
        return False
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    width, height = image.width(), image.height()
    if not width or not height:
        return False
    step = max(1, min(width, height) // 60)
    for y in range(0, height, step):
        for x in range(0, width, step):
            pixel = image.pixel(x, y)
            red, green, blue = (pixel >> 16) & 0xFF, (pixel >> 8) & 0xFF, pixel & 0xFF
            if max(red, green, blue) - min(red, green, blue) > tolerance:
                return True
    return False


def estimate(pages, pages_per_sheet=2, copies=1, rate=40, duplex=True, booklet=False,
             spiral=False, press=False, addon_mode=None, services=None,
             ink='black', colour_rate=COLOUR_RATE_DEFAULT, service_prices=None):
    """نفس حساب تطبيق المكتبة حرفياً: الوجهين ورقة تحمل صفحتين، والوجه الواحد صفحة.

    240 صفحة وجهين = 120 ورقة = 4,800 دينار على 40 — نفس الرقم اللي يطلع بالمكتبة.
    صفحتين بالورقة (2-up) تغيّر شكل الورقة، ما تغيّر التسعيرة: التسعير على
    الصفحات والوجهين مثل المكتبة.
    """
    pages = max(0, int(pages))
    copies = max(1, int(copies))
    rate = max(0, int(rate))
    both_sides = bool(duplex or booklet)
    per = max(1, int(pages_per_sheet))
    sides = math.ceil(pages / per) if pages else 0
    # قاعدة صاحب المطبعة: الصفحتان على الورقة تُحسبان مرة واحدة فقط.
    # الورقة تحمل صفحتين إذا كان الطباعة على الوجهين أو كان الإعداد صفحتين
    # بالورقة — وما تنقسم مرتين أبداً، والوجهان ما ينقصان السعر.
    divisor = max(per, 2 if both_sides else 1)
    charged = math.ceil(pages / divisor) if pages else 0
    paper_sheets = math.ceil(charged / 2) if both_sides else charged
    # سعر واحد لكل ورقة — الطباعة ملونة دائماً، ما فيه سعر ثاني للحبر
    ink = 'colour'
    unit_rate = int(rate)
    sheets_total = charged * copies * unit_rate
    chosen = dict(services or {})
    if spiral:
        chosen['spiral'] = True
    if press:
        chosen['press'] = True
    parts, extras = services_total(chosen, copies, addon_mode, service_prices)
    return Cost(pages=pages, sides=sides, charged=charged, paper_sheets=paper_sheets,
                copies=copies, rate=rate, total=sheets_total + extras, duplex=both_sides,
                ink=ink, unit_rate=unit_rate,
                sheets_total=sheets_total, spiral=parts['spiral'], press=parts['press'],
                addons=extras)


# --------------------------------------------------------------- الرسم على الورق
SCALE_OPTIONS = [
    ('default', 'Default'),
    ('printable', 'Fit to printable area'),
    ('paper', 'Fit to paper'),
    ('custom', 'Custom'),
]


def _page_image(document, index, cell_w, cell_h, auto_rotate=True, max_scale=8.0,
                scale_mode='default', scale_percent=100, natural_scale=None,
                printable=None):
    """يرسم صفحة بحجمها المطلوب (بكسل)، مع تدوير تلقائي إذا كان الاتجاه معاكساً.

    natural_scale = كم بكسل بالنقطة الوحدة إذا طبعت الصفحة بحجمها الطبيعي
    (كثافة الطباعة ÷ 72). بدونها يُحسب القياس على خانة الرسم نفسها.
    """
    width_pt, height_pt = document.size(index)
    rotate = auto_rotate and ((width_pt > height_pt) != (cell_w > cell_h))
    target_w, target_h = (height_pt, width_pt) if rotate else (width_pt, height_pt)
    # هامش بكسل واحد: يمنع فرق التقريب يطلّع صورة أكبر من الخانة بنص بكسل
    fit = min(max(1.0, cell_w - 1.0) / max(1.0, target_w),
              max(1.0, cell_h - 1.0) / max(1.0, target_h))
    natural = fit if not natural_scale else float(natural_scale)
    # مساحة الطباعة أضيق من الورقة (هوامش الجهاز). «ملاءمة منطقة الطباعة» هي
    # الوحيدة اللي تستخدمها — باقي الأوضاع ترسم على الورقة مثل كروم.
    if printable is not None and printable.width() > 1 and printable.height() > 1:
        printable_fit = min(printable.width() / max(1.0, target_w),
                            printable.height() / max(1.0, target_h))
    else:
        printable_fit = fit
    # قاعدة ثابتة: الصفحة كاملة دايماً داخل الورقة. أي وضع يقصّر القياس على «fit»
    # حتى ما ينقص طرف من أي جهة — حتى «ملاءمة الورقة» و«المخصص» ما يقصّون.
    if scale_mode == 'paper':
        # ملاءمة الورقة: نكبّر لأكبر حجم تدخل بيه الصفحة كاملة (بلا قص)
        scale = fit
    elif scale_mode == 'printable':
        # ملاءمة منطقة الطباعة: تتكبّر أو تتقلّص لتملأ المنطقة القابلة للطباعة
        scale = printable_fit
    elif scale_mode == 'custom':
        try:
            factor = max(10, min(400, int(scale_percent))) / 100.0
        except (TypeError, ValueError):
            factor = 1.0
        scale = min(fit, natural * factor)
    else:
        # افتراضي (نفس كروم): الصفحة بحجمها الطبيعي ١٠٠٪ — وصفحة A4 على ورق A4
        # تطلع مطابقة للأصل بلا فراغات. تتقلّص بس إذا كانت أكبر من الورقة،
        # فما ينقص طرف من أي جهة.
        scale = min(fit, natural)
    # بدون حد أدنى عالي: الحد القديم (0.2) كان يكسر الصفحات الكبيرة على خانات
    # صغيرة (شرائح 16:9 بمعاينة الملخص) فتنقص من الطرفين.
    scale = max(0.01, min(max_scale, scale))
    try:
        image = document.render(index, scale=scale)
    except Exception:
        # صفحة تعذّر رسمها (محتوى غريب، خط تالف، ذاكرة): نطبعها بيضاء ونكمل
        width = max(1, int(round(target_w * scale)))
        height = max(1, int(round(target_h * scale)))
        image = QImage(width, height, QImage.Format.Format_ARGB32)
        image.fill(0xFFFFFFFF)
    if rotate:
        image = image.transformed(QTransform().rotate(90))
    return image


def sheet_cells(document, side, rect, gap=8.0):
    """يقسّم الوجه خانات متساوية بالاتجاه اللي يناسب الصفحات.

    صفحة بالعرض على ورقة بالطول (شرائح، عرض تقديمي): الخانات تُصفّ فوق بعضها،
    فتطلع الصفحة كاملة بعرض الورقة والورقة تبقى بالطول. وصفحة بالطول على ورقة
    بالطول: الخانات جنب بعضها مثل قبل.
    """
    cells = len(side)
    if cells <= 1:
        return [QRectF(rect)]
    first = next((index for index in side if index is not None), None)
    page_landscape = sheet_landscape = None
    if first is not None:
        try:
            width_pt, height_pt = document.size(first)
            page_landscape = width_pt > height_pt
        except Exception:
            page_landscape = None
    sheet_landscape = rect.width() > rect.height()
    if page_landscape is not None and page_landscape != sheet_landscape:
        # فوق بعضها: كل خانة بعرض الورقة ونص طولها
        cell_h = (rect.height() - gap * (cells - 1)) / cells
        return [QRectF(rect.x(), rect.y() + i * (cell_h + gap), rect.width(), cell_h)
                for i in range(cells)]
    cell_w = (rect.width() - gap * (cells - 1)) / cells
    return [QRectF(rect.x() + i * (cell_w + gap), rect.y(), cell_w, rect.height())
            for i in range(cells)]


def compose_side(painter, document, side, rect, auto_rotate=True, gap=8.0, frame=False,
                 scale_mode='default', scale_percent=100, natural_scale=None,
                 printable=None):
    """يرسم وجه واحد: الصفحات موزعة على خانات متساوية داخل rect (بالبكسل)."""
    cells = len(side)
    if not cells:
        return
    boxes = sheet_cells(document, side, rect, gap)
    for box, index in zip(boxes, side):
        if index is None:
            continue
        image = _page_image(document, index, box.width(), box.height(), auto_rotate,
                            scale_mode=scale_mode, scale_percent=scale_percent,
                            natural_scale=natural_scale, printable=printable)
        # الحجم المرسوم = حجم الصورة نفسها (القياس صار داخل _page_image)،
        # وتنقص الأطراف الزايدة بدل ما ترجع تتلاءم مع الخانة.
        left = box.x() + (box.width() - image.width()) / 2
        top = box.y() + (box.height() - image.height()) / 2
        place = QRectF(left, top, image.width(), image.height())
        painter.save()
        painter.setClipRect(box)
        painter.drawImage(place, image)
        if frame:
            painter.setPen(QColor(0, 0, 0, 60))
            painter.drawRect(place)
        painter.restore()


def sheet_aspect(paper='A4', landscape=False):
    """نسبة عرض الورقة إلى طولها (بالبكسل أو النقاط، النسبة نفسها)."""
    try:
        size = page_size_for(paper).size(QPageSize.Point)
        width_pt, height_pt = float(size.width()), float(size.height())
    except Exception:
        width_pt, height_pt = 595.0, 842.0
    if width_pt <= 0 or height_pt <= 0:
        width_pt, height_pt = 595.0, 842.0
    return (height_pt / width_pt) if landscape else (width_pt / height_pt)


def preview_sheet(document, side, width=320, auto_rotate=True, gap=8.0, aspect=None,
                  scale_mode='default', scale_percent=100, paper=None):
    """صورة معاينة للوجه الأول قبل الطباعة، بنفس شكل الورقة المختارة."""
    if not side:
        return QImage()
    first = next((index for index in side if index is not None), None)
    if first is None:
        return QImage()
    width_pt, height_pt = document.size(first)
    cells = len([index for index in side if index is not None]) or 1
    sheet_w = width
    if aspect:
        sheet_h = max(1, int(round(sheet_w / float(aspect))))
    else:
        sheet_h = int(sheet_w * (height_pt / max(1.0, width_pt)))
    image = QImage(sheet_w, sheet_h, QImage.Format.Format_ARGB32)
    image.fill(0xFFFFFFFF)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    # كثافة المعاينة: كم بكسل بالمعاينة مقابل النقطة على الورق الحقيقية
    try:
        sheet_pt = float(page_size_for(paper).size(QPageSize.Point).width()) if paper else 595.0
    except Exception:
        sheet_pt = 595.0
    if sheet_pt <= 0:
        sheet_pt = 595.0
    natural_scale = sheet_w / sheet_pt
    try:
        compose_side(painter, document, side, QRectF(0, 0, sheet_w, sheet_h),
                     auto_rotate=auto_rotate, gap=gap, frame=True,
                     scale_mode=scale_mode, scale_percent=scale_percent,
                     natural_scale=natural_scale)
    finally:
        painter.end()
    return image


# -------------------------------------------------------------------- الطابعات
def _windows_printers():
    """كل طابعات ويندوز من سجل النظام — حتى اللي Qt ما يعرضها أحياناً."""
    names = []
    try:
        import winreg
    except Exception:
        return names
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                             r'SYSTEM\CurrentControlSet\Control\Print\Printers')
        total = winreg.QueryInfoKey(key)[0]
        for index in range(total):
            try:
                names.append(winreg.EnumKey(key, index))
            except OSError:
                continue
    except Exception:
        return names
    return names


def available_printers():
    """كل الطابعات المثبّتة، والافتراضية أولها.

    نجمع بين قائمة Qt وقائمة سجل ويندوز: بعض الأجهزة (طابعات الشبكة القديمة،
    والطابعات المضافة بعد تشغيل البرنامج) تظهر بواحدة وتغيب عن الثانية.
    """
    names = []
    try:
        names = [printer.printerName() for printer in QPrinterInfo.availablePrinters()]
    except Exception:
        names = []
    for extra in _windows_printers():
        if extra not in names:
            names.append(extra)
    default = default_printer()
    if default and default in names:
        names.remove(default)
        names.insert(0, default)
    return names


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
class _SideImages:
    """الصور تُحضّر عند الطلب: صفحة واحدة بالذاكرة بدل 96 صورة A4 مرة وحدة."""

    def __init__(self, document, sides, area, auto_rotate, scale_mode='default',
                 scale_percent=100, dpi=PRINT_DPI, printable=None):
        self.document = document
        self.sides = sides
        self.area = area
        self.printable = printable
        self.auto_rotate = auto_rotate
        self.scale_mode = scale_mode
        self.scale_percent = scale_percent
        self.natural_scale = float(dpi) / 72.0

    def __len__(self):
        return len(self.sides)

    def __getitem__(self, index):
        image = QImage(max(1, int(self.area.width())), max(1, int(self.area.height())),
                       QImage.Format.Format_ARGB32)
        image.fill(0xFFFFFFFF)
        painter = QPainter(image)
        try:
            compose_side(painter, self.document, self.sides[index],
                         QRectF(0, 0, self.area.width(), self.area.height()),
                         self.auto_rotate, scale_mode=self.scale_mode,
                         scale_percent=self.scale_percent,
                         natural_scale=self.natural_scale, printable=self.printable)
        finally:
            painter.end()
        return image


class _Progress:
    """يوصّل تقدّم send_pages إلى الواجهة، ويحمل علم الإلغاء اللي تقرأه."""

    def __init__(self, worker):
        self.worker = worker
        self.stopped = False

    def set_page(self, done, total):
        self.worker.progress.emit(done, total)


class PrintWorker(QThread):
    """يطبع الأوجه في الخلفية بنفس مسار تطبيق المكتبة (printing.send_pages)."""

    progress = Signal(int, int)
    failed = Signal(str)
    finished_ok = Signal(bool)

    def __init__(self, document, sides, printer_name, paper, landscape, duplex, copies,
                 auto_rotate=True, parent=None, scale_mode='default', scale_percent=100,
                 dpi=PRINT_DPI, media_type=None):
        super().__init__(parent)
        self.document = document
        self.sides = sides
        self.printer_name = printer_name
        self.paper = paper
        self.media_type = media_type
        self.landscape = landscape
        self.duplex = duplex
        self.copies = copies
        self.auto_rotate = auto_rotate
        self.scale_mode = scale_mode
        self.scale_percent = scale_percent
        self.dpi = int(dpi or PRINT_DPI)
        self.cancelled = False
        self._progress = None

    def cancel(self):
        self.cancelled = True
        if self._progress is not None:
            self._progress.stopped = True

    def run(self):
        try:
            # نوع الورق ينحط على الطابعة قبل بدء المهمة، وينرجع بعد ما تخلص
            with mediatype.applied(self.printer_name, self.media_type):
                printer = printing.make_printer(self.document.path, self.printer_name, self.paper,
                                                self.landscape, self.duplex, self.copies)
                if not printer.isValid():
                    self.failed.emit('الطابعة مو جاهزة — تأكد إنها موصولة ومختارة.')
                    return
                area = side_area(printer, self.dpi)
                printable = printable_area(printer, self.dpi)
                pages = _SideImages(self.document, self.sides, area, self.auto_rotate,
                                    self.scale_mode, self.scale_percent, dpi=self.dpi,
                                    printable=printable)
                progress = _Progress(self)
                self._progress = progress
                if self.cancelled:
                    progress.stopped = True
                sent = printing.send_pages(printer, pages, progress)
            self.finished_ok.emit(bool(sent))
        except Exception as error:
            self.failed.emit(f'خطأ بالطباعة: {error}')


def export_sides_to_pdf(document, sides, target, paper='A4', landscape=True, auto_rotate=True):
    """يكتب الأوجه في ملف PDF بدل الطابعة (اختبار وتصدير)."""
    writer = QPdfWriter(str(target))
    writer.setPageSize(page_size_for(paper))
    writer.setPageOrientation(QPageLayout.Landscape if landscape else QPageLayout.Portrait)
    writer.setResolution(150)
    painter = QPainter(writer)
    try:
        layout = writer.pageLayout()
        rect = layout.fullRectPixels(writer.resolution())
        printable = _scaled(layout.paintRectPixels(writer.resolution()), writer,
                            writer.resolution())
        for position, side in enumerate(sides):
            if position:
                writer.newPage()
            compose_side(painter, document, side, QRectF(0, 0, rect.width(), rect.height()),
                         auto_rotate, natural_scale=writer.resolution() / 72.0,
                         printable=printable)
    finally:
        painter.end()
    return target
