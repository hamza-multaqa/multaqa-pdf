# -*- coding: utf-8 -*-
"""لوحة الأدوات على اليسار: شبكة أدوات بأيقونات ملوّنة، مثل لوحة أكروبات.

الأداة اللي تشتغل بهذي النسخة تنضغط وتنفّذ؛ واللي بعده ما انبنى تطلع باهتة
ومكتوب عليها «قريباً»، وما تنضغط.
"""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from .. import icons, theme
from .widgets import Divider, label


class ToolTile(QFrame):
    """بلاطة أداة: أيقونة ملوّنة، الاسم تحتها، وشريط «قريباً» إذا مو جاهزة."""

    clicked = Signal(str)

    def __init__(self, key, title, icon_name, color, ready=True, parent=None):
        super().__init__(parent)
        self.key = key
        self.ready = ready
        self.setObjectName('ToolTile')
        self.setCursor(Qt.PointingHandCursor if ready else Qt.ArrowCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumHeight(124)
        self.setStyleSheet(
            f"QFrame#ToolTile {{ background: {theme.PANEL_2}; border: 1px solid {theme.EDGE_SOFT};"
            f" border-radius: 14px; }}"
            f"QFrame#ToolTile:hover {{ background: #241D1F; border: 1px solid {color}; }}")

        box = QVBoxLayout(self)
        box.setContentsMargins(8, 16, 8, 12)
        box.setSpacing(8)

        badge = QLabel()
        badge.setFixedSize(48, 48)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet(
            f'background: rgba({self._rgb(color)}, 0.16); border-radius: 14px;')
        badge.setPixmap(icons.pixmap(icon_name, 26, color))
        box.addWidget(badge, 0, Qt.AlignHCenter)

        name = QLabel(title)
        name.setAlignment(Qt.AlignCenter)
        name.setWordWrap(True)
        name.setStyleSheet(f'font-size: 12px; font-weight: bold; color: {theme.TEXT};')
        box.addWidget(name)
        box.addStretch(1)

        # شارة صغيرة بالزاوية للأدوات اللي توصل بالنسخة الجاية
        self.soon = QLabel('قريباً', self) if not ready else None
        if self.soon is not None:
            self.soon.setAlignment(Qt.AlignCenter)
            self.soon.setStyleSheet(
                f'background: rgba(243,193,94,0.14); color: {theme.GOLD};'
                f'border: 1px solid rgba(243,193,94,0.30); border-radius: 8px;'
                f'font-size: 9.5px; padding: 1px 6px;')
            self.soon.adjustSize()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.soon is not None:
            self.soon.adjustSize()
            self.soon.move(self.width() - self.soon.width() - 8, 8)

    @staticmethod
    def _rgb(color):
        parsed = QColor(color)
        return f'{parsed.red()}, {parsed.green()}, {parsed.blue()}'

    def mousePressEvent(self, event):
        if self.ready and event.button() == Qt.LeftButton:
            self.clicked.emit(self.key)
        super().mousePressEvent(event)


TOOLS = [
    ('merge', 'دمج ملفات', 'merge', '#7C6CF0', True),
    ('organize', 'تنظيم الصفحات', 'thumbs', '#4FBF7A', True),
    ('blank', 'صفحة فارغة', 'blank', '#3FB6C8', True),
    ('export_images', 'تصدير صور', 'image', '#E0A93C', True),
    ('images_to_pdf', 'صور إلى PDF', 'doc_add', '#5B8DEF', True),
    ('word_to_pdf', 'وورد إلى PDF', 'word', '#9B6BD8', True),
    ('edit_text', 'تعديل النص', 'edit', '#E0629A', True),
    ('protect', 'حماية / حجب', 'shield', '#D8574F', True),
]


class ToolsPanel(QWidget):
    tool = Signal(str)
    print_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Panel')
        self.setFixedWidth(212)
        box = QVBoxLayout(self)
        box.setContentsMargins(theme.SPACE_MD, theme.SPACE_MD,
                               theme.SPACE_MD, theme.SPACE_MD)
        box.setSpacing(theme.SPACE_SM)
        head = label('الأدوات', 'Section')
        head.setContentsMargins(4, 0, 4, 0)
        box.addWidget(head)
        box.addWidget(Divider())

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        self.tiles = {}
        for index, (key, title, icon_name, color, ready) in enumerate(TOOLS):
            tile = ToolTile(key, title, icon_name, color, ready)
            tile.clicked.connect(self.tool.emit)
            self.tiles[key] = tile
            grid.addWidget(tile, index // 2, index % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)
        box.addSpacing(theme.SPACE_MD)

        # الطباعة أهم زر بالبرنامج: تحت الشبكة، عريض وواضح
        self.print_button = QPushButton('طباعة')
        self.print_button.setObjectName('Primary')
        self.print_button.setIcon(icons.icon('print', 22, '#FFF3E6'))
        self.print_button.setIconSize(QSize(22, 22))
        self.print_button.setMinimumHeight(54)
        self.print_button.setCursor(Qt.PointingHandCursor)
        self.print_button.setStyleSheet(
            'QPushButton { font-size: 16px; font-weight: bold; border-radius: 14px; padding: 12px; }')
        self.print_button.clicked.connect(self.print_requested)
        box.addWidget(self.print_button)
        box.addStretch(1)
        self.hint = label('', 'Meta')
        self.hint.setWordWrap(True)
        box.addWidget(self.hint)

    def set_enabled_tools(self, enabled):
        """أدوات تحتاج ملف مفتوح تنطفي لما ما فيه ملف."""
        for key in ('organize', 'blank'):
            tile = self.tiles[key]
            tile.ready = enabled
            tile.setCursor(Qt.PointingHandCursor if enabled else Qt.ArrowCursor)
