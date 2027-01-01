# -*- coding: utf-8 -*-
"""اللوحة والخطوط وورقة QSS لقارئ الملتقى.

هوية واحدة مع تطبيق المكتبة: عنابي غامق، ذهب للمال فقط، وورق كريمي للنص.
الأرقام هنا مأخوذة من التصميم المعتمد (اتجاه أ) — 1440×900.
"""
from PySide6.QtGui import QColor

# ------------------------------------------------------------------ الألوان
BG = '#0E0A0B'          # خلفية مساحة الصفحة، أغمق شي
HEADER = '#150E10'      # الشريط العلوي وشريط الأدوات وشريط الحالة
PANEL = '#1B1214'       # الألواح (شريط الصفحات، لوحة الأدوات، بطاقات الشاشات)
PANEL_2 = '#221619'     # لوح داخل لوح (بطاقة، حقل)
INSET = '#1A1113'       # صندوق غائر داخل لوح
EDGE = '#33262A'        # الحدود الظاهرة
EDGE_SOFT = '#2B1E22'   # الحدود الهادية
EDGE_GOLD = 'rgba(199, 154, 69, 0.28)'   # حدّ ذهبي خفيف حول البطاقات
TEXT = '#F3E3CB'        # الكريمي
MUTED = '#C3B0AA'       # نص ثانوي — أفتح حتى ينقري على الخلفية الداكنة
DIM = '#93807F'         # أهدى شي، بس بعده مقروء
ACCENT = '#8E1236'      # العنابي: أزرار واختيار
ACCENT_HOT = '#A61642'
ACCENT_DEEP = '#6E0C29'
GOLD = '#E9B949'        # الذهب: الأسعار والأرقام
GOLD_DIM = '#C79A45'
GREEN = '#4FBF7A'       # نقطة الجاهزية
PAPER = '#FFFFFF'

# تدرّجات جاهزة (نفس اللي بالتصميم)
GRAD_ACCENT = ('qlineargradient(x1:0, y1:0, x2:0, y2:1,'
               f' stop:0 {ACCENT_HOT}, stop:1 {ACCENT_DEEP})')
GRAD_TILE = ('qlineargradient(x1:0, y1:0, x2:0, y2:1,'
             ' stop:0 #3A2A2F, stop:0.38 #2A1D21, stop:1 #1D1417)')
GRAD_BADGE = ('qlineargradient(x1:0, y1:0, x2:0, y2:1,'
              ' stop:0 #A3153F, stop:1 #7A0F2E)')

FONT = 'Tajawal'
FONT_DISPLAY = 'Tajawal'
FONT_NUM = 'Cairo'

# تفضيلات المستخدم (تُقرأ من الإعدادات عند التشغيل): مقياس الخط ولون الأيقونات
FONT_SCALE = 1.0
ICON = GOLD            # لون أيقونات الأزرار والأدوات

# مقياس الواجهة الأساسي: يكبر كل الخطوط والمساحات المحسوبة بـfs().
# 1.14 = درجة إلى درجة ونص أكبر من التصميم الأول (كان صغير على 1920×1080).
BASE_SCALE = 1.14


def fs(size):
    """حجم خط بالبكسل بعد مقياس المستخدم والمقياس الأساسي (رقم صحيح دايماً)."""
    return max(1, int(round(float(size) * FONT_SCALE * BASE_SCALE)))

# مقياس الحجم: 11 تسمية حقل · 12 بيانات · 13 نص · 15 عنوان بطاقة · 17 عنوان قسم
#            19 عنوان شاشة · 22 سعر · 30 الإجمالي · 36 الرقم الكبير
RADIUS_PANEL = 18
RADIUS_INSET = 14
RADIUS_CONTROL = 12
RADIUS_TILE = 18
RADIUS_BADGE = 14

# مقياس المسافات الواحد: 6 داخل العنصر، 8 بين عنصرين متلاصقين، 12 بين المجموعات،
# 16 حول اللوحات، 20 حول الصفحة داخل مساحة العرض.
SPACE_XS = 6
SPACE_SM = 8
SPACE_MD = 12
SPACE_LG = 16
SPACE_XL = 20
PAGE_MARGIN = 20

# أبعاد الهيكل من التصميم
HEADER_H = 48
TOOLBAR_H = 56
TABS_H = 40
STATUS_H = 32
WINDOW_MARGIN = 12
TOOLS_WIDTH = 300
THUMBS_WIDTH = 268


def qcolor(name, alpha=None):
    color = QColor(name)
    if alpha is not None:
        color.setAlpha(alpha)
    return color


def money(value):
    """رقم بفواصل الآلاف: 4,800."""
    try:
        return f'{int(value):,}'
    except (TypeError, ValueError):
        return str(value)


def apply_prefs(font_family=None, font_scale=None, icon_colour=None):
    """يغيّر الخط وحجمه ولون الأيقونات — يُنادى عند التشغيل وبعد الحفظ."""
    global FONT, FONT_DISPLAY, FONT_NUM, FONT_SCALE, ICON
    if font_family:
        FONT = font_family
        FONT_DISPLAY = font_family
        FONT_NUM = 'Cairo' if font_family != 'Cairo' else font_family
    if font_scale:
        try:
            FONT_SCALE = float(font_scale)
        except (TypeError, ValueError):
            FONT_SCALE = 1.0
    if icon_colour:
        ICON = str(icon_colour)


def _arrow_path():
    """مسار سهم القوائم المنسدلة (يُرسم مرة وحدة داخل assets)."""
    try:
        from .paths import assets_dir
        path = assets_dir() / 'chevron-down.png'
        return path.as_posix() if path.is_file() else ''
    except Exception:
        return ''


def sheet(scale=None):
    """ورقة الأنماط كلها. scale يكبر الخطوط معه إذا احتاج شاشة أكبر."""
    scale = FONT_SCALE if scale is None else scale
    ARROW = _arrow_path()

    def px(size):
        return max(1, int(round(float(size) * scale * BASE_SCALE)))

    return f"""
    QWidget {{
        background: transparent;
        color: {TEXT};
        font-family: '{FONT}', 'Segoe UI';
        font-size: {px(13)}px;
    }}
    QWidget#Root {{ background: {BG}; }}
    QWidget#Header {{ background: {HEADER}; border-bottom: 1px solid {EDGE_SOFT}; }}
    QWidget#PageArea {{ background: {BG}; }}
    QWidget#StatusBar {{ background: {HEADER}; border-top: 1px solid {EDGE_SOFT}; }}
    QWidget#Panel, QFrame#Panel {{
        background: {PANEL};
        border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_PANEL}px;
    }}
    QFrame#Card {{
        background: {PANEL};
        border: 1px solid {EDGE_GOLD};
        border-radius: {RADIUS_PANEL}px;
    }}
    QFrame#Inset, QLabel#Inset {{
        background: {INSET};
        border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_INSET}px;
    }}
    QLabel#AppName {{ font-size: {px(14)}px; font-weight: bold; color: {TEXT}; }}
    QLabel#DocName {{ font-size: {px(13)}px; color: {TEXT}; }}
    QLabel#DocMeta {{ font-size: {px(11)}px; color: {MUTED}; }}
    QLabel#FieldLabel {{ font-size: {px(11)}px; color: {MUTED}; }}
    QLabel#Meta {{ font-size: {px(11)}px; color: {MUTED}; }}
    QLabel#Body {{ font-size: {px(13)}px; color: {TEXT}; }}
    QLabel#Section {{ font-size: {px(15)}px; font-weight: bold; color: {TEXT}; }}
    QLabel#ScreenTitle {{ font-size: {px(19)}px; font-weight: bold; color: {TEXT}; }}
    QLabel#H1 {{ font-size: {px(19)}px; font-weight: bold; color: {TEXT}; }}
    QLabel#Price {{ font-size: {px(22)}px; font-weight: bold; color: {GOLD}; }}
    QLabel#BigPrice {{
        font-size: {px(34)}px; font-weight: bold; color: {GOLD};
        font-family: '{FONT_NUM}', '{FONT}', 'Segoe UI';
    }}
    QLabel#KpiValue {{
        font-size: {px(26)}px; font-weight: bold; color: {GOLD};
        font-family: '{FONT_NUM}', '{FONT}', 'Segoe UI';
    }}
    QLabel#Figure {{ font-family: '{FONT_NUM}', '{FONT}', 'Segoe UI'; }}
    QLabel#Num {{ font-family: '{FONT_NUM}', '{FONT}', 'Segoe UI'; font-size: {px(13)}px; color: {TEXT}; }}
    QLabel#Money {{ font-family: '{FONT_NUM}', '{FONT}', 'Segoe UI'; font-size: {px(13)}px;
                    font-weight: bold; color: {GOLD}; }}

    QFrame#ToolTile {{
        background: {GRAD_TILE};
        border: 1px solid {EDGE_GOLD};
        border-radius: {RADIUS_TILE}px;
    }}
    QFrame#ToolTile:hover {{ border: 1px solid rgba(233, 185, 73, 0.62); }}
    QLabel#ToolBadge {{
        background: {GRAD_BADGE};
        border: 1px solid rgba(233, 185, 73, 0.42);
        border-radius: {RADIUS_BADGE}px;
    }}
    QLabel#ToolName {{ font-size: {px(13)}px; color: {TEXT}; }}

    QFrame#ServiceCard {{
        background: {PANEL_2}; border: 1px solid {EDGE_GOLD}; border-radius: {RADIUS_INSET}px;
    }}
    QFrame#ServiceCard[chosen="true"] {{
        background: #2B1A1E; border: 1px solid {GOLD};
    }}
    QFrame#ServiceCard QLabel#ServiceName {{ color: {TEXT}; font-size: {px(13)}px; }}
    QFrame#ServiceCard QLabel#ServicePrice {{
        color: {GOLD}; font-family: '{FONT_NUM}', '{FONT}', 'Segoe UI'; font-size: {px(12)}px;
    }}
    QCheckBox#ServiceCheck::indicator {{
        width: 18px; height: 18px; border-radius: 5px;
        border: 1px solid {GOLD_DIM}; background: transparent;
    }}
    QCheckBox#ServiceCheck::indicator:checked {{ background: {GOLD}; border: 1px solid {GOLD}; }}

    QLabel#Chip {{
        background: {PANEL_2}; color: {MUTED}; border: 1px solid {EDGE_SOFT};
        border-radius: 9px; padding: 2px 8px; font-size: {px(11)}px;
    }}
    QLabel#GoldChip {{
        background: {GOLD}; color: #2A1A08; border: 1px solid {GOLD};
        border-radius: 8px; padding: 1px 8px; font-size: {px(11)}px; font-weight: bold;
    }}
    QLabel#Pill {{
        background: #26171A; color: {TEXT}; border: 1px solid #45222A;
        border-radius: 15px; padding: 5px 16px; font-size: {px(13)}px;
    }}
    QLabel#ServiceTag {{
        background: #3A1B25; color: {TEXT}; border: 1px solid #572633;
        border-radius: 8px; padding: 3px 12px; font-size: {px(11)}px;
    }}
    QLabel#ServiceTagOff {{
        background: transparent; color: {DIM}; border: 1px solid transparent;
        border-radius: 8px; padding: 3px 12px; font-size: {px(11)}px;
    }}

    QPushButton {{
        background: {PANEL_2};
        border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_CONTROL}px;
        padding: 7px 14px;
        font-size: {px(13)}px;
        color: {TEXT};
    }}
    QPushButton:hover {{ background: #2C2024; border-color: {EDGE}; }}
    QPushButton:pressed {{ background: #221B1D; }}
    QPushButton:disabled {{ color: {DIM}; background: #1A1517; border-color: #221B1D; }}
    QPushButton#Primary {{
        background: {GRAD_ACCENT};
        border: 1px solid rgba(233, 185, 73, 0.45);
        color: #FFF3E6;
        font-weight: bold;
        padding: 11px 18px;
        font-size: {px(15)}px;
        border-radius: 14px;
    }}
    QPushButton#Primary:hover {{ background: {ACCENT_HOT}; }}
    QPushButton#Primary:disabled {{ background: #3A1520; border-color: #4A1B29; color: #8B7078; }}
    QPushButton#Ghost {{ background: {PANEL_2}; border: 1px solid {EDGE_SOFT}; }}
    QPushButton#Ghost:hover {{ background: #2C2024; border-color: {EDGE}; }}
    QPushButton#Outline {{
        background: #2A1A1E; border: 1px solid {GOLD_DIM}; color: {TEXT};
        border-radius: {RADIUS_CONTROL}px; padding: 8px 16px;
    }}
    QPushButton#Outline:hover {{ border-color: {GOLD}; }}
    QPushButton#Seg {{
        background: {PANEL_2}; border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_CONTROL}px; padding: 9px 6px; font-size: {px(12)}px;
    }}
    QPushButton#Seg:hover {{ background: #2C2024; }}
    QPushButton#Seg:checked {{
        background: {GRAD_ACCENT}; border: 1px solid rgba(233, 185, 73, 0.55);
        color: #FFF3E6; font-weight: bold;
    }}
    QPushButton#Card {{
        background: {PANEL_2}; border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_INSET}px; padding: 10px 12px;
        font-size: {px(13)}px; font-weight: bold; text-align: right;
    }}
    QPushButton#Card:hover {{ background: #241D1F; border-color: {ACCENT_HOT}; }}

    QLineEdit, QSpinBox, QComboBox, QTextEdit, QPlainTextEdit {{
        background: {PANEL_2};
        border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_CONTROL}px;
        padding: 7px 12px;
        selection-background-color: {ACCENT};
        font-size: {px(13)}px;
        min-height: {px(22)}px;
    }}
    QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QTextEdit:focus {{
        border-color: {ACCENT_HOT};
    }}
    QLineEdit#Search {{ background: transparent; border: none; font-size: {px(13)}px; }}
    QLineEdit#EditText {{ background: {INSET}; border: 1px solid {ACCENT_HOT};
                          border-radius: {RADIUS_INSET}px; padding: 10px 14px; font-size: {px(15)}px; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox#Combo {{
        background: #2C1D21; border: 1px solid {EDGE}; border-radius: {RADIUS_CONTROL}px;
        padding: 6px 12px; color: {TEXT}; font-size: {px(12)}px; min-height: {px(22)}px;
    }}
    QComboBox#Combo:hover {{ border-color: {ACCENT_HOT}; }}
    QComboBox#Combo::down-arrow {{
        image: url({ARROW}); width: 10px; height: 6px; margin-right: 10px;
    }}

    QComboBox QAbstractItemView {{
        background: {PANEL_2}; border: 1px solid {EDGE}; selection-background-color: {ACCENT};
        outline: none; padding: 4px;
    }}
    QSpinBox::up-button, QSpinBox::down-button {{ width: 18px; background: transparent; border: none; }}

    QCheckBox {{ font-size: {px(13)}px; spacing: 8px; color: {TEXT}; }}
    QCheckBox::indicator {{
        width: {px(17)}px; height: {px(17)}px; border-radius: 5px;
        border: 1px solid {GOLD_DIM}; background: transparent;
    }}
    QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT_HOT}; }}

    QListWidget {{ background: transparent; border: none; outline: none; }}
    QListWidget::item {{ border-radius: {RADIUS_INSET}px; margin: 4px; }}
    QListWidget::item:selected {{ background: rgba(128,20,53,0.35); }}
    QListWidget#Thumbs {{ background: transparent; }}
    QListWidget#Thumbs::item {{
        border: 1px solid transparent; border-radius: 12px; padding: 4px;
        color: {MUTED};
    }}
    QListWidget#Thumbs::item:selected {{
        background: rgba(142,18,54,0.30); border: 1px solid {ACCENT_HOT}; color: {GOLD};
    }}

    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: #3A2E31; border-radius: 5px; min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: #4B3B3F; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: #3A2E31; border-radius: 5px; min-width: 30px; }}

    QToolTip {{
        background: {PANEL_2}; color: {TEXT}; border: 1px solid {EDGE};
        padding: 5px 8px; border-radius: 6px; font-size: {px(12)}px;
    }}
    QMenu {{
        background: {PANEL_2}; border: 1px solid {EDGE}; border-radius: 10px; padding: 6px;
        font-size: {px(13)}px;
    }}
    QMenu::item {{ padding: 7px 14px; border-radius: 7px; }}
    QMenu::item:selected {{ background: {ACCENT}; }}
    QMenu::separator {{ height: 1px; background: {EDGE_SOFT}; margin: 5px 8px; }}
    QProgressBar {{
        background: {PANEL_2}; border: 1px solid {EDGE_SOFT}; border-radius: 7px;
        text-align: center; height: 14px; font-size: {px(11)}px; color: {TEXT};
    }}
    QProgressBar::chunk {{ background: {ACCENT}; border-radius: 6px; }}
    QDialog {{ background: {BG}; }}
    """
