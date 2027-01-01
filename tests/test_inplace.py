# -*- coding: utf-8 -*-
"""التعديل المباشر: نلقى السطر، نحذف حروفه، نكتب البديل، والباقي ما يتحرك."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QPainter, QPdfWriter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import inplace, printjob  # noqa: E402


def make_app():
    app = QApplication.instance()
    if app is not None:
        return app
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return QApplication([])


def make_page(path, lines):
    """صفحة A4 فيها سطور نص عربية مرسومة بخط البرنامج."""
    writer = QPdfWriter(str(path))
    writer.setPageSize(printjob.page_size_for('A4'))
    writer.setResolution(300)
    painter = QPainter(writer)
    font = QFont('Tajawal')
    font.setPixelSize(48)
    painter.setFont(font)
    painter.setPen(QColor('#000000'))
    top = 200
    for line in lines:
        painter.drawText(QRectF(150, top, 2000, 90), Qt.AlignRight | Qt.AlignVCenter, line)
        top += 110
    painter.end()
    return path


class InplaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()
        cls.folder = Path(tempfile.mkdtemp(prefix='inplace-test-'))
        cls.source = cls.folder / 'sample.pdf'
        make_page(cls.source, ['الرياضيات للصف السادس', 'الفصل الأول: الدوال', 'تمرين محلول'])
        cls.single = cls.folder / 'single.pdf'
        make_page(cls.single, ['الرياضيات للصف السادس'])

    def open_textpage(self, path=None):
        import pypdfium2 as pdfium
        document = pdfium.PdfDocument(str(path or self.source))
        page = document[0]
        return page, page.get_textpage()

    def first_line_point(self, textpage):
        """نقطة في وسط أول سطر مرسوم بالصفحة."""
        lines = inplace.runs(textpage)
        self.assertTrue(lines, 'الصفحة بلا سطور')
        left, bottom, right, top = lines[0]['box']
        return (left + right) / 2, (bottom + top) / 2

    def test_finds_line_under_point(self):
        page, textpage = self.open_textpage()
        self.assertGreater(textpage.count_chars(), 10)
        run = inplace.run_at(textpage, *self.first_line_point(textpage))
        self.assertIsNotNone(run, 'ما لقينا نص تحت النقطة')
        left, bottom, right, top = run['box']
        self.assertGreater(right - left, 10)
        self.assertGreater(run['size'], 4)
        page.close()

    def test_replaces_text_and_keeps_rest(self):
        page, textpage = self.open_textpage(self.single)
        run = inplace.run_at(textpage, *self.first_line_point(textpage))
        page.close()
        target = self.folder / 'edited.pdf'
        info = inplace.replace(self.single, 0, run['box'], 'الرياضيات للصف السابع', target)
        self.assertTrue(target.is_file())
        self.assertFalse(info['embedded'])

        edited_page, edited_text = self.open_textpage(target)
        text = edited_text.get_text_range()
        # ترتيب القراءة يعتمد على محرك القارئ (بعضها يعيد ترتيب العربية وبعضها لا)،
        # فنتأكد أن حروف البديل موجودة وأن القديم انحذف فعلاً.
        self.assertTrue('السابع' in text or 'عباسلا' in text, 'البديل لازم ينقرأ من الملف')
        self.assertNotIn('السادس', text, 'القديم لازم ينحذف')
        self.assertNotIn('سداسلا', text, 'القديم لازم ينحذف')
        edited_page.close()

    def test_other_lines_stay(self):
        page, textpage = self.open_textpage()
        run = inplace.run_at(textpage, *self.first_line_point(textpage))
        page.close()
        target = self.folder / 'others.pdf'
        inplace.replace(self.source, 0, run['box'], 'سطر جديد', target)
        edited_page, edited_text = self.open_textpage(target)
        self.assertIn('تمرين محلول', edited_text.get_text_range(), 'باقي السطور لازم تبقى')
        edited_page.close()

    def test_longer_text_extends_or_fits(self):
        page, textpage = self.open_textpage()
        run = inplace.run_at(textpage, *self.first_line_point(textpage))
        page.close()
        target = self.folder / 'fitted.pdf'
        info = inplace.replace(self.source, 0, run['box'],
                               'الرياضيات للصف السادس الإعدادي',
                               target, fit=True)
        self.assertTrue(info['overflow'] is False, 'مع الضغط ما لازم يتجاوز عرض السطر')
        self.assertLessEqual(info['text_width'], info['width'] + 1)

    def test_empty_text_refused(self):
        with self.assertRaises(inplace.InplaceError):
            inplace.replace(self.source, 0, (0, 0, 10, 10), '   ', self.folder / 'x.pdf')

    def test_cmap_maps_glyphs(self):
        font = Path(__file__).resolve().parent.parent / 'assets' / 'fonts' / 'Tajawal-Regular.ttf'
        table = inplace._font_cmap(font.read_bytes())
        self.assertTrue(table, 'جدول cmap فاضي')
        letters = set(table.values())
        for letter in 'ابج':
            self.assertIn(letter, letters)


if __name__ == '__main__':
    unittest.main()
