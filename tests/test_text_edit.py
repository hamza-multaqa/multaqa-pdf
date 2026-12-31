# -*- coding: utf-8 -*-
"""تعديل النص: يُرسم على الصفحة، يُحفظ بالملف، ويُلغى بالتراجع."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QRectF  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPdfWriter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import ops, printjob, text_edit  # noqa: E402
from app.doc import PdfDocument  # noqa: E402


def make_app():
    app = QApplication.instance()
    if app is not None:
        return app
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return QApplication([])


def make_pdf(path, pages=2):
    writer = QPdfWriter(str(path))
    writer.setPageSize(printjob.page_size_for('A4'))
    painter = QPainter(writer)
    for index in range(pages):
        if index:
            writer.newPage()
        painter.fillRect(painter.viewport(), QColor('white'))
    painter.end()
    return path


class TextEditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()
        cls.folder = tempfile.TemporaryDirectory()
        cls.path = make_pdf(Path(cls.folder.name) / 'book.pdf', 2)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_edit_is_painted_on_the_page(self):
        document = PdfDocument(self.path)
        try:
            def inked(image):
                for y in range(20, 60):
                    for x in range(20, 220):
                        if image.pixelColor(x, y).name() != '#ffffff':
                            return True
                return False

            before = document.render(0, scale=1.0)
            self.assertFalse(inked(before))
            document.plan.specs[0].edits.append(
                text_edit.make_edit(20, 20, 200, 40, 'TEST 123', size=18))
            after = document.render(0, scale=1.0)
            self.assertTrue(inked(after))
        finally:
            document.close()

    def test_saved_file_contains_the_new_text(self):
        from pypdfium2 import PdfDocument as Pdfium
        document = PdfDocument(self.path)
        target = Path(self.folder.name) / 'edited.pdf'
        try:
            document.plan.snapshot('تعديل نص')
            document.plan.specs[0].edits.append(
                text_edit.make_edit(30, 40, 240, 40, 'EDITED TEXT', size=20))
            ops.save_plan(document, target)
        finally:
            document.close()
        pdf = Pdfium(str(target))
        try:
            text = pdf[0].get_textpage().get_text_range()
        finally:
            pdf.close()
        self.assertIn('EDITED', text)

    def test_undo_removes_the_edit(self):
        document = PdfDocument(self.path)
        try:
            document.plan.snapshot('قبل')
            document.plan.specs[0].edits.append(
                text_edit.make_edit(10, 10, 100, 30, 'X'))
            self.assertEqual(len(document.plan.specs[0].edits), 1)
            self.assertTrue(document.plan.undo())
            self.assertEqual(document.plan.specs[0].edits, [])
        finally:
            document.close()

    def test_plan_reports_the_change(self):
        document = PdfDocument(self.path)
        try:
            self.assertFalse(document.plan.changed())
            document.plan.specs[1].edits.append(
                text_edit.make_edit(10, 10, 100, 30, 'X'))
            self.assertTrue(document.plan.changed())
        finally:
            document.close()

    def test_empty_overlay_is_refused(self):
        with self.assertRaises(text_edit.TextEditError):
            text_edit.build_overlay(595, 842, [], Path(self.folder.name) / 'x.pdf')


if __name__ == '__main__':
    unittest.main()
