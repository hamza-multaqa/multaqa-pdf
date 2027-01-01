# -*- coding: utf-8 -*-
"""لوحة الأدوات على اليمين: شبكة أدوات بأيقونات ذهبية على شارة عنابية.

الأداة اللي تشتغل بهذي النسخة تنضغط وتنفّذ؛ واللي بعده ما انبنى تطلع باهتة
ومكتوب عليها «قريباً»، وما تنضغط.
"""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from .. import icons, theme
from .widgets import label


class ToolTile(QFrame):
    """بلاطة أداة: شارة عنابية بأيقونة ذهبية، والاسم تحتها."""

    clicked = Signal(str)

    def __init__(self, key, title, icon_name, ready=True, parent=None):
        super().__init__(parent)
        self.key = key
        self.ready = ready
        self.setObjectName('ToolTile')
        self.setCursor(Qt.PointingHandCursor if ready else Qt.ArrowCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumHeight(116)

        box = QVBoxLayout(self)
        box.setContentsMargins(6, 16, 6, 12)
        box.setSpacing(10)

        badge = QLabel()
        badge.setObjectName('ToolBadge')
        self.icon_name = icon_name
        self.badge = badge
        badge.setFixedSize(48, 48)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(icons.pixmap(icon_name, 24, theme.ICON))
        box.addWidget(badge, 0, Qt.AlignHCenter)

        name = QLabel(title)
        name.setObjectName('ToolName')
        name.setAlignment(Qt.AlignCenter)
        name.setWordWrap(True)
        box.addWidget(name)
        box.addStretch(1)

        self.soon = QLabel('قريباً', self) if not ready else None
        if self.soon is not None:
            self.soon.setAlignment(Qt.AlignCenter)
            self.soon.setStyleSheet(
                f'background: rgba(233,185,73,0.14); color: {theme.GOLD};'
                f'border: 1px solid rgba(233,185,73,0.30); border-radius: 8px;'
                f'font-size: {theme.fs(9.5)}px; padding: 1px 6px;')
            self.soon.adjustSize()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.soon is not None:
            self.soon.adjustSize()
            self.soon.move(self.width() - self.soon.width() - 8, 8)

    def mousePressEvent(self, event):
        if self.ready and event.button() == Qt.LeftButton:
            self.clicked.emit(self.key)
        super().mousePressEvent(event)


# ترتيب الشبكة من اليمين لليسار، صفّاً صفّاً — مثل التصميم المعتمد
TOOLS = [
    ('merge', 'دمج ملفات', 'merge', True),
    ('organize', 'تنظيم الصفحات', 'thumbs', True),
    ('blank', 'إضافة صفحة', 'doc_add', True),
    ('export_images', 'تصدير صور', 'image', True),
    ('word_to_pdf', 'وورد إلى PDF', 'word', True),
    ('images_to_pdf', 'صور إلى PDF', 'doc_image', True),
    ('edit_text', 'تعديل النص', 'edit', True),
    ('protect', 'حجب المحتوى', 'shield', True),
]


class ToolsPanel(QWidget):
    tool = Signal(str)
    print_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Panel')
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(theme.TOOLS_WIDTH)
        box = QVBoxLayout(self)
        box.setContentsMargins(theme.SPACE_MD, theme.SPACE_MD,
                               theme.SPACE_MD, theme.SPACE_MD)
        box.setSpacing(theme.SPACE_SM)

        head = QHBoxLayout()
        head.setSpacing(6)
        self.collapse_button = QPushButton()
        self.collapse_button.setObjectName('Ghost')
        self.collapse_button.setFixedSize(28, 28)
        self.collapse_button.setIcon(icons.icon('next', 14, theme.MUTED))
        self.collapse_button.setCursor(Qt.PointingHandCursor)
        self.collapse_button.setToolTip('اطوِ الأدوات')
        self.collapse_button.clicked.connect(self._toggle_collapsed)
        title = label('الأدوات', 'Section')
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self.collapse_button)
        box.addLayout(head)
        box.addSpacing(2)

        self.body = QWidget()
        body_box = QVBoxLayout(self.body)
        body_box.setContentsMargins(0, 0, 0, 0)
        body_box.setSpacing(theme.SPACE_SM)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        self.tiles = {}
        for index, (key, title_text, icon_name, ready) in enumerate(TOOLS):
            tile = ToolTile(key, title_text, icon_name, ready)
            tile.clicked.connect(self.tool.emit)
            self.tiles[key] = tile
            grid.addWidget(tile, index // 2, index % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        body_box.addLayout(grid)
        body_box.addStretch(1)

        # الطباعة أهم زر بالبرنامج: تحت الشبكة، عريض وواضح
        self.print_button = QPushButton('طباعة')
        self.print_button.setObjectName('Primary')
        self.print_button.setIcon(icons.icon('print', 22, '#FFF3E6'))
        self.print_button.setIconSize(QSize(22, 22))
        self.print_button.setMinimumHeight(56)
        self.print_button.setCursor(Qt.PointingHandCursor)
        self.print_button.setStyleSheet(
            'QPushButton { font-size: {theme.fs(17)}px; font-weight: bold; border-radius: 16px; padding: 12px; }')
        self.print_button.clicked.connect(self.print_requested)
        body_box.addWidget(self.print_button)

        self.hint = label('Alt + P', 'Meta')
        self.hint.setAlignment(Qt.AlignCenter)
        body_box.addWidget(self.hint)
        box.addWidget(self.body, 1)

    def _toggle_collapsed(self):
        shown = self.body.isVisible()
        self.body.setVisible(not shown)
        self.collapse_button.setIcon(icons.icon('prev' if shown else 'next', 14, theme.MUTED))
        self.collapse_button.setToolTip('افتح الأدوات' if shown else 'اطوِ الأدوات')

    def refresh_icons(self):
        """يعيد رسم أيقونات الأدوات بلون الأيقونات الحالي."""
        for tile in self.tiles.values():
            tile.badge.setPixmap(icons.pixmap(tile.icon_name, 24, theme.ICON))

    def set_enabled_tools(self, enabled):
        """أدوات تحتاج ملف مفتوح تنطفي لما ما فيه ملف."""
        for key in ('organize', 'blank'):
            tile = self.tiles[key]
            tile.ready = enabled
            tile.setCursor(Qt.PointingHandCursor if enabled else Qt.ArrowCursor)
