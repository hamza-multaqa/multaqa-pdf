# -*- coding: utf-8 -*-
"""الطباعة الفعلية على الطابعة: نفس المسار اللي اشتغل على طابعة المكتبة.

هذي الوحدة منقولة من تطبيق المكتبة (multaqa-library/main.py: paper_setup،
duplex_mode، send_pages) حتى البرنامجين يطبعون بنفس الطريقة ولا يختلفون:
نفس إعداد الورق، نفس القلب، نفس العدّ، ونفس التعامل مع الإلغاء.

الفرق الوحيد إن القارئ يقدر يحط صفحتين أو كتيّب على الوجه، فالوجه ينرسم صورة
واحدة أول، بعدين ينرسل عبر send_pages نفسه.
"""
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPageLayout, QPageSize, QPainter
from PySide6.QtPrintSupport import QPrinter

import pypdfium2 as pdfium


def duplex_mode(mode):
    """إعداد القلب من الوضع المختار: وجهين = قلب طويل، غيرها = وجه واحد."""
    return (QPrinter.DuplexMode.DuplexLongSide if mode in ('duplex_long', 'booklet')
            else QPrinter.DuplexMode.DuplexNone)


def paper_setup(printer, path):
    """يثبّت الورقة على A4، وعرضية إذا صفحات الملف أعرض من طولها.

    المكتبة تطبع A4: المقاس ينثبت هنا بدل ما يترك للطابعة، حتى ما تطلع ورقة
    Letter من جهاز معدّ غلط.
    """
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    landscape = False
    try:
        document = pdfium.PdfDocument(str(path))
        if len(document):
            width, height = document[0].get_size()
            landscape = width > height * 1.05
    except Exception:
        landscape = False
    printer.setPageOrientation(QPageLayout.Orientation.Landscape if landscape
                               else QPageLayout.Orientation.Portrait)


def send_pages(printer, pages, progress=None):
    """يرسم الصور المحضّرة على الطابعة، ببيان تقدّم وإمكانية وقف.

    نفس دالة تطبيق المكتبة حرفياً: صورة واحدة لكل وجه، وتمركز داخل مساحة
    الطباعة، وإلغاء حقيقي عبر printer.abort().
    """
    painter = QPainter(printer)
    if not painter.isActive():
        raise RuntimeError('تعذّر بدء مهمة الطباعة على هذي الطابعة.')
    layout = printer.pageLayout()
    area = (layout.fullRectPixels(printer.resolution())
            if hasattr(layout, 'fullRectPixels') else layout.paintRectPixels(printer.resolution()))
    sent = 0
    try:
        for index, data in enumerate(pages):
            if progress is not None and progress.stopped:
                printer.abort()
                return False
            if index:
                printer.newPage()
            image = data if isinstance(data, QImage) else QImage.fromData(data)
            if image.isNull():
                # وجه بلا صورة: نطلّع ورقة بيضاء بدل ما نبلع الصفحة — بلعها
                # يزحزح ترتيب الأوجه على الوجهين ويخرّب الكتاب.
                image = QImage(1, 1, QImage.Format.Format_ARGB32)
                image.fill(0xFFFFFFFF)
            scale = min(area.width() / image.width(), area.height() / image.height())
            width, height = image.width() * scale, image.height() * scale
            painter.drawImage(QRectF((area.width() - width) / 2,
                                     (area.height() - height) / 2,
                                     width, height), image)
            sent += 1
            if progress is not None:
                progress.set_page(index + 1, len(pages))
    finally:
        painter.end()
    return sent > 0


def make_printer(path, printer_name='', paper='A4', landscape=None, mode='duplex_long', copies=1):
    """يبني الطابعة بنفس ترتيب المكتبة، بعدين يطبّق اختيار المستخدم إذا غيّره."""
    printer = QPrinter(QPrinter.HighResolution)
    if printer_name:
        printer.setPrinterName(printer_name)
    paper_setup(printer, path)                      # الضمانة: A4 والاتجاه من الملف
    if paper and paper != 'A4':
        printer.setPageSize(QPageSize(_page_id(paper)))
    if landscape is not None:
        printer.setPageOrientation(QPageLayout.Orientation.Landscape if landscape
                                   else QPageLayout.Orientation.Portrait)
    printer.setDuplex(duplex_mode(mode))
    printer.setCopyCount(max(1, int(copies)))
    printer.setFullPage(True)      # نرسم على الورقة كاملة مثل كروم
    return printer


def _page_id(name):
    mapping = {
        'A4': QPageSize.PageSizeId.A4, 'A5': QPageSize.PageSizeId.A5,
        'A3': QPageSize.PageSizeId.A3, 'A6': QPageSize.PageSizeId.A6,
        'Letter': QPageSize.PageSizeId.Letter, 'Legal': QPageSize.PageSizeId.Legal,
        'B5': QPageSize.PageSizeId.B5,
    }
    return mapping.get(name, QPageSize.PageSizeId.A4)
