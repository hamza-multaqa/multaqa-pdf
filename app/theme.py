# -*- coding: utf-8 -*-
"""اللوحة والخطوط وورقة QSS لقارئ الملتقى.

هوية واحدة مع تطبيق المكتبة: عنابي غامق، ذهب للمال فقط، وورق كريمي للنص.
"""
from PySide6.QtGui import QColor

# اللوحة، مأخوذة من تصميم الواجهة المعتمد
BG = '#0D0A0B'          # خلفية مساحة الصفحة، أغمق شي
PANEL = '#171314'       # الألواح (شريط الصفحات، صندوق البحث)
PANEL_2 = '#1E1819'     # لوح داخل لوح (بطاقة، حقل)
HEADER = '#1A1517'      # الشريط العلوي
EDGE = '#33262A'        # الحدود
EDGE_SOFT = '#261C1F'
TEXT = '#F1E1C8'        # الكريمي
MUTED = '#A08E93'
DIM = '#6E5F64'
ACCENT = '#801435'      # العنابي: أزرار واختيار
ACCENT_HOT = '#A81545'
ACCENT_DEEP = '#5A0E25'
GOLD = '#F3C15E'        # الذهب: الأسعار والأرقام
GOLD_DIM = '#C79A45'
GREEN = '#4FBF7A'       # نقطة الجاهزية
PAPER = '#FFFFFF'

FONT = 'Tajawal'
FONT_DISPLAY = 'Tajawal'
FONT_NUM = 'Cairo'

# مقياس الحجم: 11 تسمية حقل · 12 بيانات · 13 نص · 15 عنوان بطاقة · 17 عنوان قسم
#            20 عنوان صفحة · 22 سعر · 30 الإجمالي · 36 الرقم الكبير
RADIUS_PANEL = 16
RADIUS_INSET = 12
RADIUS_CONTROL = 10

# مقياس المسافات الواحد: 6 داخل العنصر، 8 بين عنصرين متلاصقين، 12 بين المجموعات،
# 16 حول اللوحات، 20 حول الصفحة داخل مساحة العرض.
SPACE_XS = 6
SPACE_SM = 8
SPACE_MD = 12
SPACE_LG = 16
PAGE_MARGIN = 20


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


def sheet(scale=1.0):
    """ورقة الأنماط كلها. scale يكبر الخطوط معه إذا احتاج شاشة أكبر."""
    def px(size):
        return int(round(size * scale))

    return f"""
    QWidget {{
        background: transparent;
        color: {TEXT};
        font-family: '{FONT}', 'Segoe UI';
        font-size: {px(13)}px;
    }}
    QWidget#Root {{ background: {BG}; }}
    QWidget#Header {{ background: {HEADER}; border-bottom: 1px solid {EDGE}; }}
    QWidget#PageArea {{ background: {BG}; }}
    QWidget#Panel, QFrame#Panel {{
        background: {PANEL};
        border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_PANEL}px;
    }}
    QFrame#Inset {{
        background: {PANEL_2};
        border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_INSET}px;
    }}
    QLabel#AppName {{ font-size: {px(15)}px; font-weight: bold; color: {TEXT}; }}
    QLabel#DocName {{ font-size: {px(14)}px; font-weight: bold; color: {TEXT}; }}
    QLabel#DocMeta {{ font-size: {px(11)}px; color: {MUTED}; }}
    QLabel#FieldLabel {{ font-size: {px(11)}px; color: {MUTED}; }}
    QLabel#Meta {{ font-size: {px(12)}px; color: {MUTED}; }}
    QLabel#Body {{ font-size: {px(13)}px; color: {TEXT}; }}
    QLabel#Section {{ font-size: {px(13)}px; font-weight: bold; color: {TEXT}; }}
    QLabel#H1 {{ font-size: {px(22)}px; font-weight: bold; color: {TEXT}; }}
    QLabel#Price {{ font-size: {px(22)}px; font-weight: bold; color: {GOLD}; }}
    QLabel#BigPrice {{ font-size: {px(30)}px; font-weight: bold; color: {GOLD}; }}
    QLabel#Figure {{ font-family: '{FONT_NUM}', '{FONT}', 'Segoe UI'; }}
    QLabel#Num {{ font-family: '{FONT_NUM}', '{FONT}', 'Segoe UI'; font-size: {px(13)}px; color: {TEXT}; }}
    QFrame#ServiceCard {{
        background: #1B1416; border: 1px solid rgba(199,154,69,0.45); border-radius: 12px;
    }}
    QFrame#ServiceCard[chosen="true"] {{
        background: #241A1C; border: 1px solid {GOLD};
    }}
    QFrame#ServiceCard QLabel#ServiceName {{ color: {MUTED}; font-size: {px(12)}px; }}
    QFrame#ServiceCard[chosen="true"] QLabel#ServiceName {{ color: {TEXT}; font-weight: bold; }}
    QFrame#ServiceCard QLabel#ServicePrice {{
        color: {GOLD_DIM}; font-family: '{FONT_NUM}', '{FONT}', 'Segoe UI'; font-size: {px(13)}px;
    }}
    QFrame#ServiceCard[chosen="true"] QLabel#ServicePrice {{ color: {GOLD}; }}
    QCheckBox#ServiceCheck::indicator {{
        width: 16px; height: 16px; border-radius: 4px;
        border: 1px solid {GOLD_DIM}; background: transparent;
    }}
    QCheckBox#ServiceCheck::indicator:checked {{ background: {GOLD}; border: 1px solid {GOLD}; }}
    QLabel#Chip {{
        background: {PANEL_2}; color: {MUTED}; border: 1px solid {EDGE_SOFT};
        border-radius: 9px; padding: 2px 8px; font-size: {px(11)}px;
    }}
    QLabel#GoldChip {{
        background: rgba(243,193,94,0.12); color: {GOLD}; border: 1px solid rgba(243,193,94,0.35);
        border-radius: 9px; padding: 2px 8px; font-size: {px(11)}px;
    }}

    QPushButton {{
        background: {PANEL_2};
        border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_CONTROL}px;
        padding: 7px 12px;
        font-size: {px(13)}px;
        color: {TEXT};
    }}
    QPushButton:hover {{ background: #2A2224; border-color: {EDGE}; }}
    QPushButton:pressed {{ background: #221B1D; }}
    QPushButton:disabled {{ color: {DIM}; background: #1A1517; border-color: #221B1D; }}
    QPushButton#Primary {{
        background: {ACCENT};
        border: 1px solid {ACCENT_HOT};
        color: #FFF3E6;
        font-weight: bold;
        padding: 10px 16px;
        font-size: {px(14)}px;
    }}
    QPushButton#Primary:hover {{ background: {ACCENT_HOT}; }}
    QPushButton#Primary:disabled {{ background: #3A1520; border-color: #4A1B29; color: #8B7078; }}
    QPushButton#Ghost {{ background: transparent; border: 1px solid {EDGE}; }}
    QPushButton#Ghost:hover {{ background: {PANEL_2}; }}
    QPushButton#Seg {{
        background: {PANEL_2}; border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_CONTROL}px; padding: 9px 6px; font-size: {px(12)}px;
    }}
    QPushButton#Seg:checked {{
        background: rgba(128,20,53,0.55); border: 1px solid {ACCENT_HOT}; color: #FFF3E6;
        font-weight: bold;
    }}
    QPushButton#Card {{
        background: {PANEL_2}; border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_INSET}px; padding: 10px 12px;
        font-size: {px(13)}px; font-weight: bold; text-align: right;
    }}
    QPushButton#Card:hover {{ background: #241D1F; border-color: {ACCENT_HOT}; }}

    QLineEdit, QSpinBox, QComboBox {{
        background: {PANEL_2};
        border: 1px solid {EDGE_SOFT};
        border-radius: {RADIUS_CONTROL}px;
        padding: 6px 10px;
        selection-background-color: {ACCENT};
        font-size: {px(13)}px;
        min-height: {px(22)}px;
    }}
    QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT_HOT}; }}
    QLineEdit#Search {{ background: transparent; border: none; font-size: {px(13)}px; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{
        background: {PANEL_2}; border: 1px solid {EDGE}; selection-background-color: {ACCENT};
        outline: none; padding: 4px;
    }}
    QSpinBox::up-button, QSpinBox::down-button {{ width: 18px; background: transparent; border: none; }}

    QCheckBox {{ font-size: {px(13)}px; spacing: 8px; }}
    QCheckBox::indicator {{
        width: {px(16)}px; height: {px(16)}px; border-radius: 4px;
        border: 1px solid {EDGE}; background: {PANEL_2};
    }}
    QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT_HOT}; }}

    QListWidget {{ background: transparent; border: none; outline: none; }}
    QListWidget::item {{ border-radius: {RADIUS_INSET}px; margin: 4px; }}
    QListWidget::item:selected {{ background: rgba(128,20,53,0.35); }}
    QListWidget#Thumbs::item {{
        border: 1px solid transparent; border-radius: 10px; padding: 4px;
        color: {MUTED};
    }}
    QListWidget#Thumbs::item:selected {{
        background: rgba(128,20,53,0.18); border: 1px solid {ACCENT_HOT}; color: {GOLD};
    }}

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
    QDialog {{ background: {PANEL}; }}
    """
