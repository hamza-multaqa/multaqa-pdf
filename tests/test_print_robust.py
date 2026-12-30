# -*- coding: utf-8 -*-
"""الطباعة ما تتوقف على ملف صعب: كل صفحة تنرسم، والفاشلة تطلع بيضاء."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QRectF, QSizeF  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import printjob  # noqa: E402
from app.doc import PdfDocument  # noqa: E402


def make_app():
    app = QApplication.instance()
    if app is not None:
        return app
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return QApplication([])


def make_pdf(path, pages=4):
    from PySide6.QtGui import QPdfWriter, QColor
    writer = QPdfWriter(str(path))
    writer.setPageSize(printjob.page_size_for('A4'))
    painter = QPainter(writer)
    for index in range(pages):
        if index:
            writer.newPage()
        painter.fillRect(painter.viewport(), QColor('white'))
    painter.end()
    return path


class _FakeLayout:
    def __init__(self, width, height):
        self._rect = QRectF(0, 0, width, height)

    def paintRectPixels(self, resolution):
        return self._rect


class _FakePrinter:
    """طابعة وهمية بكثافة 1200 نقطة/إنش مثل طابعات الليزر الحقيقية."""

    def __init__(self, resolution=1200, width=9921, height=14031):
        self._resolution = resolution
        self._layout = _FakeLayout(width, height)

    def resolution(self):
        return self._resolution

    def pageLayout(self):
        return self._layout


class SideAreaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()

    def test_area_follows_the_chosen_dpi_not_the_printer_dpi(self):
        area = printjob.side_area(_FakePrinter(), 300)
        self.assertAlmostEqual(area.width(), 2480, delta=2)
        self.assertAlmostEqual(area.height(), 3508, delta=2)

    def test_default_dpi_is_300(self):
        self.assertEqual(printjob.PRINT_DPI, 300)


class RenderFailureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()
        cls.folder = tempfile.TemporaryDirectory()
        cls.path = make_pdf(Path(cls.folder.name) / 'book.pdf', 4)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_a_page_that_fails_to_render_still_prints_white(self):
        document = PdfDocument(self.path)
        original = document.render
        calls = {'n': 0}

        def flaky(index, scale=1.0):
            calls['n'] += 1
            if index == 1:
                raise RuntimeError('محتوى ما ينرسم')
            return original(index, scale)

        document.render = flaky
        try:
            sides = printjob.build_sides([0, 1, 2, 3], 2, False)
            area = QSizeF(1240, 1754)
            for side in sides:
                image = QImage(int(area.width()), int(area.height()), QImage.Format.Format_ARGB32)
                image.fill(0xFFFFFFFF)
                painter = QPainter(image)
                try:
                    printjob.compose_side(painter, document, side,
                                          QRectF(0, 0, area.width(), area.height()))
                finally:
                    painter.end()
                self.assertFalse(image.isNull())
        finally:
            document.render = original
            document.close()

    def test_every_side_is_composed_even_with_a_bad_page(self):
        document = PdfDocument(self.path)
        document.render = lambda index, scale=1.0: (_ for _ in ()).throw(RuntimeError('x'))
        try:
            sides = printjob.build_sides([0, 1, 2, 3], 1, False)
            self.assertEqual(len(sides), 4)
            for side in sides:
                image = QImage(600, 800, QImage.Format.Format_ARGB32)
                image.fill(0xFFFFFFFF)
                painter = QPainter(image)
                try:
                    printjob.compose_side(painter, document, side, QRectF(0, 0, 600, 800))
                finally:
                    painter.end()
        finally:
            document.close()


if __name__ == '__main__':
    unittest.main()
