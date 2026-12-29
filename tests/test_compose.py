# -*- coding: utf-8 -*-
"""تركيب الأوراق على الورق: عدد الأوجه، وترتيب الكتيّب، والتصدير لملف PDF.

هذا الاختبار يشغّل نفس كود الطباعة (compose_side) لكن على ملف بدل الطابعة،
فيشتغل على أي جهاز بلا طابعة مثبتة.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

from app import printjob  # noqa: E402
from app.doc import PageSpec, PdfDocument  # noqa: E402

SAMPLE = Path(__file__).resolve().parent.parent / 'tests' / 'sample.pdf'


def make_app():
    """QApplication على أي منصة: لو ما فيه شاشة، نرجع للـoffscreen."""
    app = QApplication.instance()
    if app is not None:
        return app
    try:
        return QApplication([])
    except Exception:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
        return QApplication([])


def make_sample(path):
    """صفحات بيضاء بمقاس A5 — العينة تُبنى بالكود حتى ما نحتاج ملف بالريبو."""
    from PySide6.QtGui import QColor, QPainter, QPdfWriter
    writer = QPdfWriter(str(path))
    writer.setPageSize(printjob.page_size_for('A5'))
    writer.setResolution(72)
    painter = QPainter(writer)
    for index in range(8):
        if index:
            writer.newPage()
        painter.fillRect(painter.viewport(), QColor('white'))
        painter.setPen(QColor('black'))
        painter.drawText(painter.viewport().adjusted(10, 10, -10, -10), 0x0084,
                         f'page {index + 1}')
    painter.end()
    return path


class ComposeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()
        cls.folder = tempfile.TemporaryDirectory()
        cls.sample = Path(cls.folder.name) / 'sample.pdf'
        make_sample(cls.sample)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_two_up_export_has_one_side_per_sheet(self):
        document = PdfDocument(self.sample)
        try:
            sides = printjob.build_sides(list(range(8)), 2)
            target = Path(self.folder.name) / 'two-up.pdf'
            printjob.export_sides_to_pdf(document, sides, target, paper='A4', landscape=True)
            self.assertTrue(target.is_file() and target.stat().st_size > 0)
            produced = PdfDocument(target)
            try:
                self.assertEqual(produced.page_count(), 4)
            finally:
                produced.close()
        finally:
            document.close()

    def test_booklet_export_has_two_sides_per_sheet(self):
        document = PdfDocument(self.sample)
        try:
            sides = printjob.build_sides(list(range(8)), 1, booklet=True)
            target = Path(self.folder.name) / 'booklet.pdf'
            printjob.export_sides_to_pdf(document, sides, target, paper='A4', landscape=True)
            produced = PdfDocument(target)
            try:
                self.assertEqual(produced.page_count(), 4)
            finally:
                produced.close()
        finally:
            document.close()

    def test_blank_page_and_rotation_render(self):
        document = PdfDocument(self.sample)
        try:
            document.plan.specs.insert(1, PageSpec(None, 0, (420, 595)))
            document.plan.specs[0].rotation = 90
            image = document.render(0, scale=0.5)
            self.assertFalse(image.isNull())
            self.assertGreater(image.width(), 0)
            blank = document.render(1, scale=0.5)
            self.assertEqual(blank.pixelColor(2, 2).name(), '#ffffff')
        finally:
            document.close()


if __name__ == '__main__':
    unittest.main()
