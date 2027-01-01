# -*- coding: utf-8 -*-
"""نقطة البداية: تحديث معلّق، ثم الخطوط، ثم النافذة."""
import sys

from PySide6.QtCore import Qt, qVersion
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication

from app import prefs, shell, theme, updater
from app.paths import APP_NAME, APP_TITLE, APP_VERSION, assets_dir
from app.sales import SalesLog
from app.settings import Settings
from app.ui.main_window import MainWindow


def app_icon():
    icon_path = assets_dir() / 'icon.ico'
    if icon_path.is_file():
        return QIcon(str(icon_path))
    return QIcon()


def load_fonts():
    """كل خط بـassets/fonts يتحمّل، وكل دور ياخذ وجهه مع بديل آمن."""
    folder = assets_dir() / 'fonts'
    families = []
    if folder.is_dir():
        for path in sorted(folder.glob('*.ttf')):
            font_id = QFontDatabase.addApplicationFont(str(path))
            if font_id >= 0:
                families.extend(QFontDatabase.applicationFontFamilies(font_id))

    def pick(*wanted):
        for name in wanted:
            if name in families:
                return name
        return None

    theme.FONT = pick('Tajawal', 'Tajawal Medium', 'Cairo') or 'Segoe UI'
    theme.FONT_DISPLAY = pick('Tajawal', 'Cairo') or 'Segoe UI'
    theme.FONT_NUM = pick('Cairo', 'Tajawal') or theme.FONT
    return families


def main():
    # نسخة أحدث جاهزة على القرص؟ تفتح هي، وهذي تسكّر.
    if updater.launch_staged(APP_VERSION):
        return 0
    if int(qVersion().split('.')[0]) < 6 and hasattr(Qt, 'AA_EnableHighDpiScaling'):
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    # ويندوز: وعي كامل بالتحجيم (per-monitor v2) قبل ما يشتغل Qt، حتى يرسم
    # البرنامج بدقة الشاشة الأصلية وما تمدّه مايكروسوفت كصورة (وهذا سبب الضبابية
    # على تحجيم ١٢٥٪/١٥٠٪). نفس الشي مكتوب بمانيفست البرنامج.
    try:
        import ctypes
        if not ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    # تحجيم الشاشة يبقى بنسبته الحقيقية (125٪/150٪) بلا تدوير ولا مدّ
    try:
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    except Exception:
        pass
    application = QApplication(sys.argv)
    application.setApplicationName(APP_TITLE)
    application.setOrganizationName(APP_NAME)
    application.setWindowIcon(app_icon())
    load_fonts()
    settings = Settings()
    # إعدادات الطباعة تبدأ من الاستندر كل تشغيل: ما نتذكر آخر تغيير للمستخدم
    settings.reset_print_defaults()
    # شكل البرنامج كما اختاره المستخدم: الخط وحجمه ولون الأيقونات
    prefs.apply(settings)
    font = QFont(theme.FONT)
    font.setPointSizeF(11.0 * theme.FONT_SCALE * theme.BASE_SCALE)
    # خطوط حادة: تلميح كامل (hinting) مع تنعيم، مو خطوط ناعمة/مموّهة
    try:
        font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
        font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    except Exception:
        pass
    application.setFont(font)
    application.setLayoutDirection(Qt.RightToLeft)
    application.setStyleSheet(theme.sheet())
    # تسجيل البرنامج كمشغّل PDF (مرة واحدة لكل نسخة) حتى يطلع في «فتح باستخدام»
    try:
        shell.register_pdf_handler(settings)
    except Exception:
        pass
    sales = SalesLog()
    window = MainWindow(settings, sales)
    screen = QApplication.primaryScreen()
    area = screen.availableGeometry() if screen is not None else None
    if area is not None:
        width = max(1100, min(1500, area.width() - 60))
        height = max(720, min(940, area.height() - 60))
        window.resize(width, height)
        window.move(area.x() + (area.width() - width) // 2,
                    area.y() + (area.height() - height) // 2)
    window.show()
    # ملف جاي من «فتح باستخدام» أو من سطر الأوامر
    opened = shell.pdf_argument()
    if opened:
        window.load_document(opened)
    return application.exec()


if __name__ == '__main__':
    sys.exit(main())
