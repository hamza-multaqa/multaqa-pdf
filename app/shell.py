# -*- coding: utf-8 -*-
"""تسجيل البرنامج كمشغّل PDF في ويندوز، حتى يطلع في «فتح باستخدام» ويصير افتراضي.

التسجيل كله في HKEY_CURRENT_USER (ما يحتاج صلاحيات مدير):
- Applications\\MultaqaPDF.exe — عشان يظهر بالبرامج المثبتة في «فتح باستخدام».
- ProgID باسم MultaqaPDF.pdf — عشان نقدر نربطه بصيغة .pdf.
- Capabilities + RegisteredApplications — عشان يظهر في «التطبيقات الافتراضية».
بعد الكتابة نبلّغ الويندوز إن الربط تغيّر، فيتحدّث «فتح باستخدام» بلا إعادة تشغيل.
"""
import os
import sys

PROGID = 'MultaqaPDF.pdf'
APP_KEY = 'Multaqa PDF'


def _exe_path():
    """مسار ملف التشغيل: نفس الملف إذا كان مبني، أو بايثون + main.py وقت التطوير."""
    if getattr(sys, 'frozen', False):
        return os.path.abspath(sys.executable)
    return ''


def _command(exe):
    return f'"{exe}" "%1"'


def register_pdf_handler(settings=None):
    """يسجّل البرنامج كمشغّل PDF. يرجع True إذا انكتب شي، أو False إذا ما نقدر.

    يُنفّذ مرة واحدة لكل نسخة (محفوظ بالإعدادات) — الكتابة بالريجستري مو شي
    يتكرر كل تشغيل.
    """
    if not sys.platform.startswith('win'):
        return False
    exe = _exe_path()
    if not exe:
        return False
    if settings is not None:
        try:
            from .paths import APP_VERSION
            if settings.get('assoc_version') == APP_VERSION:
                return False
        except Exception:
            pass
    try:
        import winreg
    except Exception:
        return False

    command = _command(exe)
    icon = f'{exe},0'

    def set_value(root, path, name, value):
        with winreg.CreateKeyEx(root, path, 0, winreg.KEY_WRITE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)

    try:
        base = r'Software\Classes'
        # ١) التطبيق نفسه: يظهر في «فتح باستخدام» لملفات PDF
        app_key = base + r'\Applications\MultaqaPDF.exe'
        set_value(winreg.HKEY_CURRENT_USER, app_key, 'FriendlyAppName', APP_KEY)
        set_value(winreg.HKEY_CURRENT_USER, app_key + r'\shell\open', 'FriendlyAppName', APP_KEY)
        set_value(winreg.HKEY_CURRENT_USER, app_key + r'\shell\open\command', '', command)
        set_value(winreg.HKEY_CURRENT_USER, app_key + r'\SupportedTypes', '.pdf', '')

        # ٢) ProgID: اسم الصيغة اللي ينربط فيه البرنامج
        prog = base + '\\' + PROGID
        set_value(winreg.HKEY_CURRENT_USER, prog, '', 'ملف PDF — Multaqa PDF')
        set_value(winreg.HKEY_CURRENT_USER, prog + r'\DefaultIcon', '', icon)
        set_value(winreg.HKEY_CURRENT_USER, prog + r'\shell\open\command', '', command)

        # ٣) صيغة .pdf تعرف البرنامج كخيار
        pdf = base + r'\.pdf'
        set_value(winreg.HKEY_CURRENT_USER, pdf, 'Content Type', 'application/pdf')
        set_value(winreg.HKEY_CURRENT_USER, pdf + r'\OpenWithProgids', PROGID, '')
        set_value(winreg.HKEY_CURRENT_USER, pdf + r'\OpenWithList\MultaqaPDF.exe', '', '')

        # ٤) «التطبيقات الافتراضية» في الإعدادات
        caps = r'Software\\' + APP_KEY + r'\Capabilities'
        set_value(winreg.HKEY_CURRENT_USER, caps, 'ApplicationName', APP_KEY)
        set_value(winreg.HKEY_CURRENT_USER, caps, 'ApplicationDescription',
                  'قارئ وطابعة PDF لمكتبة الملتقى')
        set_value(winreg.HKEY_CURRENT_USER, caps + r'\FileAssociations', '.pdf', PROGID)
        set_value(winreg.HKEY_CURRENT_USER, r'Software\RegisteredApplications', APP_KEY, caps)
    except Exception:
        return False

    # نبلّغ الويندوز بالتغيير حتى يتحدّث «فتح باستخدام» فوراً
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
    except Exception:
        pass

    if settings is not None:
        try:
            from .paths import APP_VERSION
            settings.set('assoc_version', APP_VERSION)
        except Exception:
            pass
    return True


def pdf_argument(argv=None):
    """ملف PDF جاي من «فتح باستخدام» أو من سطر الأوامر."""
    args = list(sys.argv[1:] if argv is None else argv)
    for item in args:
        text = str(item).strip().strip('"')
        if text.lower().endswith('.pdf') and os.path.isfile(text):
            return os.path.abspath(text)
    return ''
