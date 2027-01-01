# -*- coding: utf-8 -*-
"""حساب الطباعة: النطاق، ترتيب الأوراق، والسعر.

السعر نفس حساب تطبيق المكتبة: الورقة = وجه مطبوع، صفحتان على الوجه،
والقلب يوفّر ورقاً ولا يغيّر السعر.
"""
import os
import tempfile
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import printjob


class PagesTest(unittest.TestCase):
    def test_simple_range(self):
        self.assertEqual(printjob.parse_pages('1-3', 10), [0, 1, 2])

    def test_mixed_range(self):
        self.assertEqual(printjob.parse_pages('1-2, 5, 8-', 10), [0, 1, 4, 7, 8, 9])

    def test_arabic_digits(self):
        self.assertEqual(printjob.parse_pages('١-٣', 10), [0, 1, 2])

    def test_out_of_bounds_ignored(self):
        self.assertEqual(printjob.parse_pages('9-40', 10), [8, 9])

    def test_garbage_raises(self):
        with self.assertRaises(printjob.RangeError):
            printjob.parse_pages('abc', 10)

    def test_odd_even_and_reverse(self):
        self.assertEqual(printjob.select_pages(6, 'all', parity='odd'), [0, 2, 4])
        self.assertEqual(printjob.select_pages(6, 'all', parity='even'), [1, 3, 5])
        self.assertEqual(printjob.select_pages(4, 'all', reverse=True), [3, 2, 1, 0])

    def test_current_page(self):
        self.assertEqual(printjob.select_pages(20, 'current', current=7), [7])


class SheetsTest(unittest.TestCase):
    def test_two_up_sides(self):
        sides = printjob.build_sides(list(range(5)), 2)
        self.assertEqual(sides, [[0, 1], [2, 3], [4, None]])

    def test_single_up(self):
        self.assertEqual(printjob.build_sides([0, 1, 2], 1), [[0], [1], [2]])

    def test_booklet_order_is_saddle_stitch(self):
        # 8 صفحات: الغلاف (8، 1) ثم (2، 7) ثم (6، 3) ثم (4، 5)
        sides = printjob.build_sides(list(range(8)), 1, booklet=True)
        self.assertEqual(sides, [[7, 0], [1, 6], [5, 2], [3, 4]])

    def test_booklet_pads_to_multiple_of_four(self):
        sides = printjob.build_sides(list(range(6)), 1, booklet=True)
        self.assertEqual(len(sides), 4)
        flat = [page for side in sides for page in side if page is not None]
        self.assertEqual(sorted(flat), list(range(6)))

    def test_booklet_sheet_count(self):
        self.assertEqual(printjob.sheet_count(8, 1, booklet=True), 4)
        self.assertEqual(printjob.sheet_count(6, 1, booklet=True), 4)


class CostTest(unittest.TestCase):
    """نفس أرقام تطبيق المكتبة، حتى البرنامجين ما يختلفون على دينار."""

    def test_library_formula_240_pages(self):
        # 240 صفحة بوجهين = 120 ورقة = 4,800 دينار على 40 (نفس رقم المكتبة)
        cost = printjob.estimate(240, 1, 1, 40, duplex=True)
        self.assertEqual(cost.charged, 120)
        self.assertEqual(cost.total, 4800)

    def test_five_pages_duplex_is_three_sheets(self):
        # المثال اللي أكده: 5 صفحات وجهين = 3 أوراق = 120
        cost = printjob.estimate(5, 1, 1, 40, duplex=True)
        self.assertEqual(cost.charged, 3)
        self.assertEqual(cost.total, 120)

    def test_single_sided_charges_every_page(self):
        # المكتبة تحسب الوجه الواحد صفحة بصفحة
        cost = printjob.estimate(24, 1, 1, 40, duplex=False)
        self.assertEqual(cost.charged, 24)
        self.assertEqual(cost.total, 960)

    def test_two_up_does_not_change_the_charge(self):
        one_up = printjob.estimate(24, 1, 1, 40, duplex=True)
        two_up = printjob.estimate(24, 2, 1, 40, duplex=True)
        self.assertEqual(one_up.total, two_up.total)
        self.assertEqual(two_up.sides, 12)      # 12 وجه مطبوع
        self.assertEqual(two_up.paper_sheets, 6)  # 6 ورق فعلي

    def test_copies_multiply(self):
        cost = printjob.estimate(10, 1, 3, 40, duplex=True)
        self.assertEqual(cost.charged, 5)
        self.assertEqual(cost.total, 600)

    def test_odd_page_count_rounds_up(self):
        cost = printjob.estimate(7, 1, 1, 40, duplex=True)
        self.assertEqual(cost.charged, 4)


if __name__ == '__main__':
    unittest.main()


class AddOnsTest(unittest.TestCase):
    """التشطيب: سبايرول 1,000 وكبس 500 فوق سعر الأوراق."""

    def test_addons_add_on_top_of_sheets(self):
        cost = printjob.estimate(240, 2, 1, 40, True, False, spiral=True, press=True)
        self.assertEqual(cost.sheets_total, 4800)
        self.assertEqual(cost.spiral, 1000)
        self.assertEqual(cost.press, 500)
        self.assertEqual(cost.total, 6300)

    def test_no_addons_keeps_the_library_total(self):
        cost = printjob.estimate(240, 2, 1, 40, True, False)
        self.assertEqual(cost.total, 4800)
        self.assertEqual(cost.addons, 0)

    def test_spiral_only(self):
        cost = printjob.estimate(5, 2, 1, 40, True, False, spiral=True)
        self.assertEqual(cost.sheets_total, 120)
        self.assertEqual(cost.total, 1120)

    def test_press_only(self):
        cost = printjob.estimate(5, 1, 1, 40, False, False, press=True)
        self.assertEqual(cost.sheets_total, 200)
        self.assertEqual(cost.total, 700)

    def test_rule_is_one_setting_order_or_copy(self):
        once = printjob.estimate(5, 2, 3, 40, True, False, True, True, addon_mode='order')
        each = printjob.estimate(5, 2, 3, 40, True, False, True, True, addon_mode='copy')
        self.assertEqual(once.addons, 1500)
        self.assertEqual(each.addons, 4500)
        self.assertEqual(once.total, 360 + 1500)
        self.assertEqual(each.total, 360 + 4500)

    def test_default_rule_comes_from_the_single_constant(self):
        self.assertIn(printjob.ADDON_MODE, ('order', 'copy'))
        cost = printjob.estimate(5, 2, 2, 40, True, False, True, True)
        self.assertEqual(cost.addons, printjob.addon_total(True, True, 2)[2])


class ServicesTest(unittest.TestCase):
    """خدمتا المكتبة: سبايرول 1,000 وكبس 500، لكل نسخة."""

    def test_only_two_services(self):
        self.assertEqual([key for key, _, _ in printjob.SERVICES], ['spiral', 'press'])
        self.assertEqual(printjob.SERVICE_PRICES['spiral'], 1000)
        self.assertEqual(printjob.SERVICE_PRICES['press'], 500)

    def test_two_copies_charge_each_service_twice(self):
        cost = printjob.estimate(96, 2, 2, 40, True, False,
                                 services={'spiral': True, 'press': True})
        self.assertEqual(cost.sheets_total, 3840)
        self.assertEqual(cost.spiral, 2000)
        self.assertEqual(cost.press, 1000)
        self.assertEqual(cost.total, 3840 + 3000)

    def test_one_copy(self):
        cost = printjob.estimate(10, 2, 1, 40, True, False, services={'spiral': True})
        self.assertEqual(cost.addons, 1000)
        self.assertEqual(cost.total, 200 + 1000)

    def test_old_spiral_press_arguments_still_work(self):
        cost = printjob.estimate(5, 2, 1, 40, True, False, spiral=True, press=True)
        self.assertEqual(cost.total, 120 + 1500)


class InkTest(unittest.TestCase):
    """نوع الحبر: أسود بسعر الورقة، وملون بسعره الخاص."""

    def test_colour_uses_its_own_rate(self):
        black = printjob.estimate(96, 2, 1, 40, True, False)
        colour = printjob.estimate(96, 2, 1, 40, True, False, ink='colour', colour_rate=100)
        self.assertEqual(black.total, 1920)
        self.assertEqual(colour.total, 4800)
        self.assertEqual(colour.unit_rate, 100)
        self.assertEqual(colour.ink, 'colour')

    def test_colour_rate_is_editable(self):
        cost = printjob.estimate(96, 2, 1, 40, True, False, ink='colour', colour_rate=150)
        self.assertEqual(cost.total, 48 * 150)

    def test_colour_with_services(self):
        cost = printjob.estimate(96, 2, 1, 40, True, False, ink='colour', colour_rate=100,
                                 services={'spiral': True})
        self.assertEqual(cost.total, 4800 + 1000)

    def test_default_is_black(self):
        self.assertEqual(printjob.estimate(10, 2, 1, 40, True, False).ink, 'black')


class ColourDetectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        cls.folder = tempfile.TemporaryDirectory()

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def _pdf(self, name, colour):
        from PySide6.QtGui import QColor, QPainter, QPdfWriter
        path = Path(self.folder.name) / name
        writer = QPdfWriter(str(path))
        writer.setPageSize(printjob.page_size_for('A4'))
        painter = QPainter(writer)
        painter.fillRect(painter.viewport(), QColor('white'))
        painter.fillRect(80, 80, 300, 200, QColor(colour))
        painter.end()
        return path

    def test_detects_a_coloured_page(self):
        from app.doc import PdfDocument
        document = PdfDocument(self._pdf('colour.pdf', '#D42A2A'))
        try:
            self.assertTrue(printjob.page_has_colour(document, 0))
        finally:
            document.close()

    def test_black_page_is_not_coloured(self):
        from app.doc import PdfDocument
        document = PdfDocument(self._pdf('black.pdf', '#000000'))
        try:
            self.assertFalse(printjob.page_has_colour(document, 0))
        finally:
            document.close()


class OwnerSheetRuleTest(unittest.TestCase):
    """قاعدة صاحب المطبعة: 100 صفحة = 50 ورقة = 2,000، والوجهان ما ينقصون السعر.

    الأرقام الأربعة هذي طلبها بنفسه كإثبات.
    """

    def test_100_pages_two_up_duplex(self):
        cost = printjob.estimate(100, 2, 1, 40, duplex=True)
        self.assertEqual(cost.charged, 50)
        self.assertEqual(cost.total, 2000)

    def test_100_pages_two_up_single_sided(self):
        cost = printjob.estimate(100, 2, 1, 40, duplex=False)
        self.assertEqual(cost.charged, 50)
        self.assertEqual(cost.total, 2000)

    def test_100_pages_one_per_sheet_duplex(self):
        cost = printjob.estimate(100, 1, 1, 40, duplex=True)
        self.assertEqual(cost.charged, 50)
        self.assertEqual(cost.total, 2000)

    def test_100_pages_one_per_sheet_single_sided(self):
        cost = printjob.estimate(100, 1, 1, 40, duplex=False)
        self.assertEqual(cost.charged, 100)
        self.assertEqual(cost.total, 4000)

    def test_two_up_single_sided_is_not_double_charged(self):
        # 2-up على وجه واحد: 50 ورقة، مو 100 — هذا اللي كان يغلّط السعر
        cost = printjob.estimate(100, 2, 1, 40, duplex=False)
        self.assertEqual(cost.sides, 50)
        self.assertEqual(cost.charged, 50)

    def test_no_double_division(self):
        # 200 صفحة: 100 ورقة، مو 50
        cost = printjob.estimate(200, 2, 1, 40, duplex=True)
        self.assertEqual(cost.charged, 100)
        self.assertEqual(cost.total, 4000)


class SalesLogTest(unittest.TestCase):
    """سجل المبيعات: العمودان الباقيان (سبايرول وكبس) وترقية القواعد القديمة."""

    def test_logs_the_two_services(self):
        import sqlite3
        from app.sales import SalesLog
        path = tempfile.mktemp(suffix='.db')
        log = SalesLog(path)
        row = log.log('كتاب', 100, 50, 1, 40, 3000, mode='duplex_long', paper='A4',
                      printer='Epson', spiral=1000, press=500, ink='black')
        self.assertIsNotNone(row)
        db = sqlite3.connect(path)
        try:
            values = list(db.execute('SELECT sheets, total, spiral, press FROM sales'))[0]
            columns = [item[1] for item in db.execute('PRAGMA table_info(sales)')]
        finally:
            db.close()
        self.assertEqual(tuple(values), (50, 3000, 1000, 500))
        self.assertIn('spiral', columns)
        self.assertIn('press', columns)
        for gone in ('cover', 'press_a5', 'stamp', 'numbering'):
            self.assertNotIn(gone, columns)

    def test_old_database_is_upgraded_without_losing_rows(self):
        import sqlite3
        from app.sales import SalesLog
        path = tempfile.mktemp(suffix='.db')
        db = sqlite3.connect(path)
        db.executescript('''CREATE TABLE sales (id INTEGER PRIMARY KEY AUTOINCREMENT,
            at TEXT NOT NULL, title TEXT NOT NULL, file TEXT, pages INTEGER NOT NULL,
            sheets INTEGER NOT NULL, copies INTEGER NOT NULL, unit_price INTEGER NOT NULL,
            total INTEGER NOT NULL, mode TEXT, paper TEXT, printer TEXT,
            spiral INTEGER DEFAULT 0, cover INTEGER DEFAULT 0, stamp INTEGER DEFAULT 0);''')
        db.execute("INSERT INTO sales (at,title,pages,sheets,copies,unit_price,total,spiral)"
                   " VALUES ('2026-12-01','قديم',96,48,1,40,1920,1000)")
        db.commit()
        db.close()
        SalesLog(path)
        db = sqlite3.connect(path)
        try:
            rows = list(db.execute('SELECT title, total, spiral FROM sales'))
            columns = [item[1] for item in db.execute('PRAGMA table_info(sales)')]
        finally:
            db.close()
        self.assertEqual(rows, [('قديم', 1920, 1000)])
        self.assertNotIn('cover', columns)
