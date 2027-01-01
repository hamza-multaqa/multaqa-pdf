# -*- coding: utf-8 -*-
"""إعدادات الطباعة ترجع للاستندر كل تشغيل — وتغيير الجلسة يظل للجلسة بس."""
import json
import tempfile
import unittest
from pathlib import Path

from app.settings import DEFAULTS, PRINT_RESET_KEYS, Settings


class PrintDefaultsTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / 'settings.json'

    def tearDown(self):
        self.folder.cleanup()

    def test_defaults_are_the_agreed_values(self):
        settings = Settings(self.path)
        self.assertEqual(settings.get('paper'), 'A4')
        self.assertEqual(settings.get('pages_per_sheet'), 1)
        self.assertEqual(settings.get('quality_dpi'), 300)
        self.assertEqual(settings.get('scale_mode'), 'default')
        self.assertEqual(settings.get('sides'), 'duplex_long')
        self.assertEqual(settings.get('media_type'), 'plain')

    def test_startup_reset_clears_last_run(self):
        self.path.write_text(json.dumps({
            'paper': 'A5', 'pages_per_sheet': 2, 'sides': 'duplex_short',
            'quality_dpi': 150, 'scale_mode': 'custom', 'scale_percent': 80,
            'media_type': 'glossy', 'printer': 'Epson ET-8550', 'price_per_sheet': 55,
        }), encoding='utf-8')
        settings = Settings(self.path)
        self.assertTrue(settings.reset_print_defaults())
        for key in PRINT_RESET_KEYS:
            self.assertEqual(settings.get(key), DEFAULTS[key], key)
        # الطابعة والسعر ما ينلمسون
        self.assertEqual(settings.get('printer'), 'Epson ET-8550')
        self.assertEqual(settings.get('price_per_sheet'), 55)
        saved = json.loads(self.path.read_text(encoding='utf-8'))
        self.assertEqual(saved['paper'], 'A4')
        self.assertEqual(saved['pages_per_sheet'], 1)
        self.assertEqual(saved['printer'], 'Epson ET-8550')

    def test_reset_when_already_default_writes_nothing(self):
        settings = Settings(self.path)
        self.assertFalse(settings.reset_print_defaults())
        self.assertFalse(self.path.exists())

    def test_change_lasts_for_the_session_only(self):
        settings = Settings(self.path)
        settings.set('paper', 'A5')
        self.assertEqual(Settings(self.path).get('paper'), 'A5')   # نفس التشغيل
        settings.reset_print_defaults()                            # تشغيل جديد
        self.assertEqual(Settings(self.path).get('paper'), 'A4')
