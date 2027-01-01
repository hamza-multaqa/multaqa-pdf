# -*- coding: utf-8 -*-
"""اختبارات نوع الورق: المطابقة والسلوك على غير ويندوز."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import mediatype  # noqa: E402


class MediaTypeTest(unittest.TestCase):
    def test_base_labels_and_order(self):
        labels = [name for _key, name in mediatype.BASE_TYPES]
        self.assertEqual(labels, ['Plain', 'Thick', 'Glossy', 'Photo', 'Labels'])

    def test_matching_driver_names(self):
        cases = {
            'Plain Paper': 'plain',
            'ورق عادي': 'plain',
            'Premium Glossy Photo Paper': 'glossy',
            'Epson Photo Quality Ink Jet Paper': 'photo',
            'Thick Paper': 'thick',
            'Envelope': 'thick',
            'Label Paper': 'labels',
            'ملصقات': 'labels',
            '': '',
            'Matte Paper': '',
        }
        for name, expected in cases.items():
            self.assertEqual(mediatype._base_key(name), expected, name)

    def test_available_keeps_five_base_options_first(self):
        options = mediatype.available('Any Printer')
        self.assertEqual([key for key, _name in options][:5],
                         ['plain', 'thick', 'glossy', 'photo', 'labels'])

    @unittest.skipIf(sys.platform == 'win32', 'ويندوز: القيم تجي من تعريف الطابعة')
    def test_no_value_without_windows(self):
        self.assertIsNone(mediatype.value_for('Any Printer', 'glossy'))

    @unittest.skipIf(sys.platform == 'win32', 'ويندوز: القيم تجي من تعريف الطابعة')
    def test_applied_is_noop_without_windows(self):
        with mediatype.applied('Any Printer', 'glossy'):
            self.assertTrue(True)


if __name__ == '__main__':
    unittest.main()
