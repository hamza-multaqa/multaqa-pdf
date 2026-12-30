# -*- coding: utf-8 -*-
"""وورد ← PDF: المحوّل الداخلي، والأخطاء الواضحة."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

from app import word_to_pdf  # noqa: E402
from app.doc import normalize  # noqa: E402


def make_app():
    app = QApplication.instance()
    if app is not None:
        return app
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return QApplication([])


def make_docx(path):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    document = Document()
    heading = document.add_heading('الفصل الأول: الأعداد النسبية', level=1)
    heading.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    paragraph = document.add_paragraph('المجموعة الأولى من التمارين تشرح جمع الكسور وطرحها.')
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = 'العدد'
    table.cell(0, 1).text = 'المقلوب'
    table.cell(1, 0).text = '٣/٤'
    table.cell(1, 1).text = '٤/٣'
    document.save(str(path))
    return path


class BuiltinEngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()
        # نفس خطوط البرنامج، حتى يكون الـPDF الناتج مثل اللي يطلع عنده
        try:
            from main import load_fonts
            load_fonts()
        except Exception:
            pass
        cls.folder = tempfile.TemporaryDirectory()
        cls.source = make_docx(Path(cls.folder.name) / 'درس.docx')

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def setUp(self):
        self._real = word_to_pdf.engines
        word_to_pdf.engines = lambda: [('builtin', 'المحوّل الداخلي')]

    def tearDown(self):
        word_to_pdf.engines = self._real

    def test_builtin_makes_a_pdf_with_the_arabic_text(self):
        from pypdfium2 import PdfDocument
        target = Path(self.folder.name) / 'درس.pdf'
        engine = word_to_pdf.convert(self.source, target)
        self.assertEqual(engine, 'builtin')
        self.assertTrue(target.is_file())
        pdf = PdfDocument(str(target))
        try:
            self.assertGreaterEqual(len(pdf), 1)
            text = pdf[0].get_textpage().get_text_range()
        finally:
            pdf.close()
        # المقارنة على النص المطبَّع، وبكلمات بلا همزة: ويندوز يستخرج الهمزة
        # أحياناً كرموز تحكّم حتى لو الرسم بالملف صحيح (الملف يُطبع ويُعرض سليماً)
        self.assertIn(normalize('الفصل'), normalize(text))
        self.assertIn(normalize('المقلوب'), normalize(text))

    def test_missing_file_is_refused(self):
        with self.assertRaises(word_to_pdf.WordToPdfError):
            word_to_pdf.convert(Path(self.folder.name) / 'ما-موجود.docx',
                                Path(self.folder.name) / 'x.pdf')

    def test_wrong_extension_is_refused(self):
        other = Path(self.folder.name) / 'ملف.txt'
        other.write_text('نص', encoding='utf-8')
        with self.assertRaises(word_to_pdf.WordToPdfError):
            word_to_pdf.convert(other, Path(self.folder.name) / 'y.pdf')

    def test_old_doc_needs_word_or_libreoffice(self):
        old = Path(self.folder.name) / 'قديم.doc'
        old.write_bytes(b'\xd0\xcf\x11\xe0')
        with self.assertRaises(word_to_pdf.WordToPdfError):
            word_to_pdf.convert(old, Path(self.folder.name) / 'z.pdf')

    def test_engine_order_puts_word_first_when_present(self):
        word_to_pdf.engines = lambda: [('word', 'وورد'), ('builtin', 'داخلي')]
        self.assertEqual(word_to_pdf.best_engine(), 'word')
        word_to_pdf.engines = lambda: [('builtin', 'داخلي')]
        self.assertEqual(word_to_pdf.best_engine(), 'builtin')


if __name__ == '__main__':
    unittest.main()
