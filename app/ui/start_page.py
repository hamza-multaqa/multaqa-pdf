# -*- coding: utf-8 -*-
"""شاشة البداية: آخر الملفات وأربعة أزرار كبيرة — هي الشاشة اللي يستخدمها الموظف."""
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from .. import icons, theme
from .widgets import label


class RecentCard(QPushButton):
    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path
        self.setObjectName('Card')
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(74)
        self.setMaximumWidth(420)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setLayoutDirection(Qt.RightToLeft)
        name = Path(path).name
        try:
            size_mb = Path(path).stat().st_size / (1024 * 1024)
            size_text = f'{size_mb:.1f} MB'
        except OSError:
            size_text = ''
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 10, 14, 10)
        box.setSpacing(2)
        title = QLabel(name)
        title.setStyleSheet(f'font-size: {theme.fs(13)}px; font-weight: bold; color: {theme.TEXT};')
        title.setWordWrap(False)
        meta = QLabel(f'{Path(path).parent.name} · {size_text}')
        meta.setStyleSheet(f'font-size: {theme.fs(11)}px; color: {theme.MUTED};')
        box.addWidget(title)
        box.addWidget(meta)
        box.addStretch(1)
        self.setToolTip(path)


class StartPage(QWidget):
    open_requested = Signal(str)      # مسار، أو '' لفتح نافذة اختيار
    merge_requested = Signal()
    print_requested = Signal()
    settings_requested = Signal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setObjectName('PageArea')
        box = QVBoxLayout(self)
        box.setContentsMargins(60, 40, 60, 40)
        box.setSpacing(18)
        box.addStretch(1)

        brand = QHBoxLayout()
        brand.setSpacing(12)
        mark = QLabel()
        mark.setPixmap(icons.pixmap('doc', 26, theme.ICON, ratio=2.0))
        mark.setFixedSize(48, 48)
        mark.setAlignment(Qt.AlignCenter)
        mark.setStyleSheet(f'background: {theme.ACCENT}; border-radius: 16px;')
        brand.addWidget(mark)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        name = label('Multaqa PDF', 'H1')
        font = QFont(theme.FONT_DISPLAY)
        font.setPointSizeF(21)
        font.setBold(True)
        name.setFont(font)
        titles.addWidget(name)
        titles.addWidget(label('قارئ وطابع كتب المكتبة — يشتغل بلا إنترنت', 'Meta'))
        brand.addLayout(titles)
        brand.addStretch(1)
        box.addLayout(brand)

        self.recent_grid = QGridLayout()
        self.recent_grid.setHorizontalSpacing(12)
        self.recent_grid.setVerticalSpacing(10)
        self.recent_grid.setColumnStretch(2, 1)
        box.addLayout(self.recent_grid)

        self.empty_note = label('ما فيه ملفات مفتوحة بعد — ابدأ بفتح ملف PDF.', 'Meta')
        box.addWidget(self.empty_note)

        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        for key, text, icon_name in (
                ('open', 'فتح ملف', 'open'), ('merge', 'دمج ملفات', 'merge'),
                ('print', 'طباعة', 'print'), ('settings', 'الإعدادات', 'gear')):
            button = QPushButton(text)
            button.setObjectName('Card')
            button.setIcon(icons.icon(icon_name, 20, theme.TEXT))
            button.setIconSize(QSize(20, 20))
            button.setMinimumHeight(96)
            button.setCursor(Qt.PointingHandCursor)
            button.setLayoutDirection(Qt.RightToLeft)
            button.clicked.connect(getattr(self, f'_emit_{key}'))
            buttons.addWidget(button, 1)
        box.addLayout(buttons)
        box.addStretch(2)
        self.refresh()

    def _emit_open(self):
        self.open_requested.emit('')

    def _emit_merge(self):
        self.merge_requested.emit()

    def _emit_print(self):
        self.print_requested.emit()

    def _emit_settings(self):
        self.settings_requested.emit()

    def refresh(self):
        while self.recent_grid.count():
            item = self.recent_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        recent = self.settings.recent()[:4]
        self.empty_note.setVisible(not recent)
        for index, path in enumerate(recent):
            card = RecentCard(path)
            card.clicked.connect(lambda _=False, p=path: self.open_requested.emit(p))
            self.recent_grid.addWidget(card, index // 2, index % 2)
