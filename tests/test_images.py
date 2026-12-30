# -*- coding: utf-8 -*-
"""الاتجاهين: صفحات PDF تصير صوراً، وصور تصير PDF."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QColor, QImage, QPainter, QPdfWriter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import export_images, images_to_pdf, printjob  # noqa: E402
from app.doc import PdfDocument  # noqa: E402


def make_app():
    app = QApplication.instance()
    if app is not None:
        return app
    try:
        return QApplication([])
    except Exception:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
        return QApplication([])


def make_pdf(path, pages=3):
    writer = QPdfWriter(str(path))
    writer.setPageSize(printjob.page_size_for('A5'))
    writer.setResolution(72)
    painter = QPainter(writer)
    for index in range(pages):
        if index:
            writer.newPage()
        painter.fillRect(painter.viewport(), QColor('white'))
        painter.setPen(QColor('black'))
        painter.drawText(painter.viewport().adjusted(12, 12, -12, -12), 0x0084,
                         f'صفحة {index + 1}')
    painter.end()
    return path


def make_image(path, width=300, height=420, color='#801435'):
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor(color))
    painter = QPainter(image)
    painter.setPen(QColor('white'))
    painter.drawRect(20, 20, width - 40, height - 40)
    painter.end()
    assert image.save(str(path))
    return path


class ExportImagesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()
        cls.folder = tempfile.TemporaryDirectory()
        cls.pdf = make_pdf(Path(cls.folder.name) / 'book.pdf', 4)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_exports_selected_pages_as_png(self):
        document = PdfDocument(self.pdf)
        try:
            target = Path(self.folder.name) / 'out-png'
            written = export_images.export_sync(document, [0, 2], target, 'كتاب', 'png', 150)
            self.assertEqual(written, 2)
            files = sorted(target.glob('*.png'))
            self.assertEqual(len(files), 2)
            image = QImage(str(files[0]))
            self.assertFalse(image.isNull())
            # A5 عند 150 نقطة/إنش ≈ 620×875 بكسل
            self.assertGreater(image.width(), 500)
            self.assertLess(abs(image.width() / image.height() - 420 / 595), 0.02)
        finally:
            document.close()

    def test_exports_jpg(self):
        document = PdfDocument(self.pdf)
        try:
            target = Path(self.folder.name) / 'out-jpg'
            written = export_images.export_sync(document, [1], target, 'كتاب', 'jpg', 100)
            self.assertEqual(written, 1)
            self.assertTrue(list(target.glob('*.jpg')))
        finally:
            document.close()

    def test_page_range_respected(self):
        document = PdfDocument(self.pdf)
        try:
            pages = printjob.select_pages(document.page_count(), 'range', '2-3')
            self.assertEqual(pages, [1, 2])
            target = Path(self.folder.name) / 'out-range'
            written = export_images.export_sync(document, pages, target, 'كتاب', 'png', 96)
            self.assertEqual(written, 2)
        finally:
            document.close()


class ImagesToPdfTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()
        cls.folder = tempfile.TemporaryDirectory()

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_builds_one_page_per_image(self):
        images = [make_image(Path(self.folder.name) / f'i{n}.png') for n in range(3)]
        target = Path(self.folder.name) / 'built.pdf'
        images_to_pdf.build_pdf([str(path) for path in images], {}, target, 'image', 150)
        self.assertTrue(target.is_file())
        document = PdfDocument(target)
        try:
            self.assertEqual(document.page_count(), 3)
            width, height = document.size(0)
            self.assertGreater(height, width)     # الصورة طولية
        finally:
            document.close()

    def test_a4_mode_and_rotation(self):
        images = [make_image(Path(self.folder.name) / 'r1.png', 400, 200)]
        target = Path(self.folder.name) / 'a4.pdf'
        images_to_pdf.build_pdf([str(path) for path in images], {0: 90}, target, 'a4', 150)
        document = PdfDocument(target)
        try:
            self.assertEqual(document.page_count(), 1)
            width, height = document.size(0)
            self.assertGreater(height, width)     # A4 عمودية بعد دوران الصورة
        finally:
            document.close()

    def test_empty_list_is_refused(self):
        with self.assertRaises(images_to_pdf.ImagesToPdfError):
            images_to_pdf.build_pdf([], {}, Path(self.folder.name) / 'x.pdf', 'image')


if __name__ == '__main__':
    unittest.main()
