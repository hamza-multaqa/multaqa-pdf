# -*- coding: utf-8 -*-
"""حساب الطباعة: النطاق، ترتيب الأوراق، والسعر.

السعر نفس حساب تطبيق المكتبة: الورقة = وجه مطبوع، صفحتان على الوجه،
والقلب يوفّر ورقاً ولا يغيّر السعر.
"""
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
    def test_library_formula_240_pages(self):
        # نفس مثال تطبيق المكتبة: 240 صفحة = 120 ورقة = 4,800 دينار على 40
        cost = printjob.estimate(240, 2, 1, 40, duplex=True)
        self.assertEqual(cost.sides, 120)
        self.assertEqual(cost.total, 4800)

    def test_duplex_does_not_change_price(self):
        single = printjob.estimate(24, 2, 1, 40, duplex=False)
        duplex = printjob.estimate(24, 2, 1, 40, duplex=True)
        self.assertEqual(single.total, duplex.total)
        self.assertEqual(single.sides, 12)

    def test_physical_paper_halves_on_duplex(self):
        duplex = printjob.estimate(24, 2, 1, 40, duplex=True)
        self.assertEqual(duplex.paper_sheets, 6)
        single = printjob.estimate(24, 2, 1, 40, duplex=False)
        self.assertEqual(single.paper_sheets, 12)

    def test_copies_multiply(self):
        cost = printjob.estimate(10, 2, 3, 40, duplex=True)
        self.assertEqual(cost.sides, 5)
        self.assertEqual(cost.total, 600)

    def test_odd_page_count_rounds_up(self):
        cost = printjob.estimate(7, 2, 1, 40, duplex=True)
        self.assertEqual(cost.sides, 4)


if __name__ == '__main__':
    unittest.main()
