# -*- coding: utf-8 -*-
"""الحماية: كلمة سر، إزالة صفحات، وتفريغها."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QColor, QPainter, QPdfWriter  # noqa: E402

from app import printjob, protect  # noqa: E402
from pypdf import PdfReader  # noqa: E402


def make_pdf(path, pages=6):
    writer = QPdfWriter(str(path))
    writer.setPageSize(printjob.page_size_for('A4'))
    painter = QPainter(writer)
    for index in range(pages):
        if index:
            writer.newPage()
        painter.fillRect(painter.viewport(), QColor('white'))
    painter.end()
    return path


class ProtectTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.source = make_pdf(Path(cls.folder.name) / 'book.pdf', 6)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def target(self, name):
        return Path(self.folder.name) / name

    def test_password_locks_the_file(self):
        out = self.target('locked.pdf')
        pages, locked = protect.protect(self.source, out, password='1234')
        self.assertTrue(locked)
        self.assertEqual(pages, 6)
        reader = PdfReader(str(out))
        self.assertTrue(reader.is_encrypted)
        self.assertTrue(reader.decrypt('1234'))
        self.assertEqual(len(reader.pages), 6)

    def test_hiding_removes_the_pages(self):
        out = self.target('hidden.pdf')
        pages, locked = protect.protect(self.source, out, hide='2-3')
        self.assertFalse(locked)
        self.assertEqual(pages, 4)
        self.assertEqual(len(PdfReader(str(out)).pages), 4)

    def test_blank_mode_keeps_the_page_count(self):
        out = self.target('blank.pdf')
        pages, _ = protect.protect(self.source, out, hide='2-3', mode='blank')
        self.assertEqual(pages, 6)
        self.assertEqual(len(PdfReader(str(out)).pages), 6)

    def test_short_password_is_refused(self):
        with self.assertRaises(protect.ProtectError):
            protect.protect(self.source, self.target('x.pdf'), password='12')

    def test_hiding_everything_is_refused(self):
        with self.assertRaises(protect.ProtectError):
            protect.protect(self.source, self.target('y.pdf'), hide='1-6')

    def test_arabic_digits_in_the_range(self):
        out = self.target('arabic.pdf')
        pages, _ = protect.protect(self.source, out, hide='٢-٣')
        self.assertEqual(pages, 4)


if __name__ == '__main__':
    unittest.main()
