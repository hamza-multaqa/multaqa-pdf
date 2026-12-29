# -*- coding: utf-8 -*-
"""إعدادات البرنامج في ملف JSON واحد، كتابة آمنة (ملف مؤقت ثم تبديل)."""
import json
import os
from pathlib import Path

from .paths import app_home

DEFAULTS = {
    'price_per_sheet': 40,      # دينار عن كل ورقة (كل وجه مطبوع)
    'paper': 'A4',
    'pages_per_sheet': 2,
    'sides': 'duplex_long',     # single | duplex_long | duplex_short | manual
    'quality_dpi': 300,
    'printer': '',
    'recent': [],               # آخر الملفات المفتوحة، الأحدث أولاً
    'last_dir': '',
    'window': [1400, 900],
    'update_url': '',
}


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
