# -*- coding: utf-8 -*-
"""إعدادات البرنامج في ملف JSON واحد، كتابة آمنة (ملف مؤقت ثم تبديل)."""
import json
import os
from pathlib import Path

from .paths import app_home

DEFAULTS = {
    'price_per_sheet': 40,      # دينار عن كل ورقة (كل وجه مطبوع)
    'paper': 'A4',
    'pages_per_sheet': 1,
    'sides': 'duplex_long',     # single | duplex_long | duplex_short | manual
    'quality_dpi': 300,
    'scale_mode': 'default',
    'scale_percent': 100,
    'media_type': 'plain',      # plain | thick | glossy | photo | labels
    'printer': '',
    'recent': [],               # آخر الملفات المفتوحة، الأحدث أولاً
    'last_dir': '',
    'window': [1400, 900],
    'update_url': '',
    # خدمات المكتبة الإضافية: الاسم والسعر يتعدلان من الإعدادات بلا تحديث برنامج
    'services': [
        {'key': 'spiral', 'name': 'سبايرول', 'price': 1000, 'enabled': True},
        {'key': 'press', 'name': 'كبس', 'price': 500, 'enabled': True},
    ],
    'colour_rate': 100,
}


# إعدادات الطباعة اللي ترجع للاستندر كل مرة يفتح البرنامج (قرار حمزة):
# أي تغيير يسويه المستخدم يظل للجلسة الحالية بس، وما يتذكر بين التشغيلات.
PRINT_RESET_KEYS = ('paper', 'pages_per_sheet', 'sides', 'quality_dpi',
                    'scale_mode', 'scale_percent', 'media_type')


class Settings:
    def __init__(self, path=None):
        self.path = Path(path) if path else app_home() / 'settings.json'
        self.data = dict(DEFAULTS)
        self.load()

    def load(self):
        try:
            raw = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raw = {}
        if isinstance(raw, dict):
            for key, value in raw.items():
                if key in DEFAULTS:
                    self.data[key] = value
        return self.data

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix('.tmp')
            temp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding='utf-8')
            os.replace(temp, self.path)
        except OSError:
            pass

    def get(self, key, fallback=None):
        return self.data.get(key, DEFAULTS.get(key, fallback))

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def reset_print_defaults(self):
        """يرجّع إعدادات الطباعة للاستندر. ينفّذ مرة عند تشغيل البرنامج.

        الطابعة والسعر والخدمات ما تنلمس — الثابت هو خيارات الورق والطباعة بس.
        """
        changed = False
        for key in PRINT_RESET_KEYS:
            if self.data.get(key) != DEFAULTS[key]:
                self.data[key] = DEFAULTS[key]
                changed = True
        if changed:
            self.save()
        return changed

    # ------------------------------------------------------------- الخدمات
    def services(self):
        """خدمات المكتبة كما هي محفوظة: قائمة فيها المفتاح والاسم والسعر والتفعيل."""
        items = self.data.get('services')
        if not isinstance(items, list) or not items:
            return [dict(item) for item in DEFAULTS['services']]
        out = []
        for item in items:
            if not isinstance(item, dict) or not item.get('key'):
                continue
            try:
                price = int(item.get('price') or 0)
            except (TypeError, ValueError):
                price = 0
            out.append({'key': str(item.get('key')),
                        'name': str(item.get('name') or '').strip(),
                        'price': price,
                        'enabled': bool(item.get('enabled', True))})
        return out or [dict(item) for item in DEFAULTS['services']]

    def service(self, key):
        for item in self.services():
            if item['key'] == key:
                return item
        return {'key': key, 'name': '', 'price': 0, 'enabled': False}

    # ---------------------------------------------------------- recent files
    def recent(self):
        out = []
        for item in self.data.get('recent', []):
            path = Path(item)
            if path.is_file():
                out.append(str(path))
        return out

    def remember(self, path, limit=8):
        path = str(Path(path).resolve())
        items = [p for p in self.data.get('recent', []) if str(p) != path]
        items.insert(0, path)
        self.data['recent'] = items[:limit]
        self.data['last_dir'] = str(Path(path).parent)
        self.save()

    def forget(self, path):
        path = str(Path(path).resolve())
        self.data['recent'] = [p for p in self.data.get('recent', []) if str(p) != path]
        self.save()
