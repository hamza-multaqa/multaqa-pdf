# -*- coding: utf-8 -*-
"""هندسة الطباعة مثل كروم: صفحة A4 على ورق A4 تطلع ١٠٠٪ بلا فراغات زايدة."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QMarginsF, QRectF, QSizeF
from PySide6.QtGui import QColor, QImage, QPageSize, QPainter, QPdfWriter
from PySide6.QtWidgets import QApplication

from app import printjob
from app.doc import PdfDocument

DPI = 300
PT_PER_MM = 72.0 / 25.4


def make_app():
    app = QApplication.instance()
    if app is not None:
        return app
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return QApplication([])


class FakeLayout:
    """ورقة كاملة + مساحة طباعة ناقصة هامش الجهاز (زي أي طابعة حقيقية)."""

    def __init__(self, width_pt, height_pt, margin_mm=4.0):
        self.full = QRectF(0, 0, width_pt * 600 / 72.0, height_pt * 600 / 72.0)
        margin = margin_mm * PT_PER_MM * 600 / 72.0
        self.paint = QRectF(margin, margin, self.full.width() - 2 * margin,
                            self.full.height() - 2 * margin)

    def fullRectPixels(self, resolution):
        return self.full

    def paintRectPixels(self, resolution):
        return self.paint


class FakePrinter:
    def __init__(self, paper_pt=(595.28, 841.89), margin_mm=4.0):
        self._layout = FakeLayout(paper_pt[0], paper_pt[1], margin_mm)

    def resolution(self):
        return 600

    def pageLayout(self):
        return self._layout


def make_page(path, width_pt, height_pt):
    """صفحة بإطار أسود على حدودها — نقيس وين ينزل الإطار."""
    writer = QPdfWriter(str(path))
    writer.setResolution(72)
    writer.setPageSize(QPageSize(QSizeF(width_pt, height_pt), QPageSize.Unit.Point))
    layout = writer.pageLayout()
    layout.setMargins(QMarginsF(0, 0, 0, 0))
    writer.setPageLayout(layout)
    painter = QPainter(writer)
    painter.fillRect(0, 0, int(width_pt), int(height_pt), QColor('white'))
    pen = painter.pen()
    pen.setWidth(4)
    pen.setColor(QColor('black'))
    painter.setPen(pen)
    painter.drawRect(2, 2, int(width_pt) - 4, int(height_pt) - 4)
    painter.end()
    return path


def ink_box(image):
    """أطراف الحبر (غير الأبيض) بالبكسل: (يسار، فوق، يمين، تحت)."""
    left = top = None
    right = bottom = -1
    for y in range(0, image.height(), 2):
        for x in range(0, image.width(), 2):
            if image.pixelColor(x, y).lightness() < 200:
                if left is None or x < left:
                    left = x
                if top is None:
                    top = y
                if x > right:
                    right = x
                if y > bottom:
                    bottom = y
    return left, top, right, bottom


class PrintGeometryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()
        cls.folder = tempfile.TemporaryDirectory()
        cls.a4 = make_page(Path(cls.folder.name) / 'a4.pdf', 595, 842)
        cls.a5 = make_page(Path(cls.folder.name) / 'a5.pdf', 420, 595)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def compose(self, path, mode='default', paper=(595.28, 841.89), percent=100):
        printer = FakePrinter(paper)
        area = printjob.side_area(printer, DPI)
        printable = printjob.printable_area(printer, DPI)
        document = PdfDocument(path)
        sides = printjob.build_sides([0], 1, False)
        image = QImage(int(area.width()), int(area.height()), QImage.Format.Format_ARGB32)
        image.fill(0xFFFFFFFF)
        painter = QPainter(image)
        try:
            printjob.compose_side(painter, document, sides[0],
                                  QRectF(0, 0, area.width(), area.height()),
                                  auto_rotate=True, scale_mode=mode, scale_percent=percent,
                                  natural_scale=DPI / 72.0, printable=printable)
        finally:
            painter.end()
        return image

    def test_canvas_is_the_whole_sheet_not_the_printable_area(self):
        area = printjob.side_area(FakePrinter(), DPI)
        self.assertAlmostEqual(area.width(), 2480, delta=3)
        self.assertAlmostEqual(area.height(), 3508, delta=3)
        printable = printjob.printable_area(FakePrinter(), DPI)
        self.assertLess(printable.width(), area.width() - 80)

    def test_a4_page_on_a4_paper_prints_at_100_percent(self):
        image = self.compose(self.a4)
        left, top, right, bottom = ink_box(image)
        self.assertLessEqual(left, 4)
        self.assertLessEqual(top, 4)
        self.assertGreaterEqual(right, image.width() - 6)
        self.assertGreaterEqual(bottom, image.height() - 6)

    def test_fit_to_printable_area_still_keeps_the_printer_margin(self):
        image = self.compose(self.a4, mode='printable')
        left, top, right, bottom = ink_box(image)
        margin = 4 * DPI / 25.4
        self.assertGreater(left, margin - 6)
        self.assertGreater(top, margin - 6)
        self.assertLess(right, image.width() - margin + 6)
        self.assertLess(bottom, image.height() - margin + 6)

    def test_a_smaller_page_is_centred_at_natural_size(self):
        image = self.compose(self.a5)
        left, top, right, bottom = ink_box(image)
        self.assertAlmostEqual(left, image.width() - right, delta=6)
        self.assertAlmostEqual(top, image.height() - bottom, delta=6)
        self.assertAlmostEqual((right - left) / DPI * 25.4, 148, delta=2)

    def test_custom_100_is_natural_size_and_never_crops(self):
        image = self.compose(self.a4, mode='custom', percent=100)
        left, top, right, bottom = ink_box(image)
        self.assertLessEqual(left, 4)
        self.assertGreaterEqual(bottom, image.height() - 6)

    def test_landscape_page_on_portrait_paper_is_rotated_not_cropped(self):
        image = self.compose(self.a5, paper=(841.89, 595.28))
        left, top, right, bottom = ink_box(image)
        self.assertGreaterEqual(left, 0)
        self.assertGreaterEqual(top, 0)
        self.assertLessEqual(right, image.width() - 1)
        self.assertLessEqual(bottom, image.height() - 1)
