# -*- coding: utf-8 -*-
"""أسماء البرنامج ومساراته: نسخة واحدة تقرأ منها كل الوحدات."""
import os
import sys
from pathlib import Path

APP_NAME = 'MultaqaPdf'
APP_TITLE = 'قارئ الملتقى'
APP_VERSION = '1.21.0'
EXE_NAME = 'MultaqaPdf.exe'

REPO_URL = 'https://github.com/hamza-multaqa/multaqa-pdf'
MANIFEST_URL = REPO_URL + '/releases/latest/download/update.json'


def app_home():
    """%APPDATA%/MultaqaPdf على ويندوز، ومجلد مخفي على أي نظام آخر للاختبار."""
    base = os.environ.get('APPDATA') or os.environ.get('XDG_CONFIG_HOME')
    if not base:
        base = str(Path.home() / '.config')
    folder = Path(base) / APP_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def bundle_dir():
    """مجلد الملفات المرفقة: مع PyInstaller يفك نفسه في sys._MEIPASS."""
    if getattr(sys, 'frozen', False):
        return Path(getattr(sys, '_MEIPASS', Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def assets_dir():
    return bundle_dir() / 'assets'


def running_exe():
    """مسار الـexe الشغال الآن، أو None إذا كنا نشتغل من الكود."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable)
    return None
