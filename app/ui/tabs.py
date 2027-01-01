# -*- coding: utf-8 -*-
"""تبويبات الملفات المفتوحة: كل ملف تبويب، والضغط ينقلك له، و× يسكّره.

الترتيب من اليمين لليسار مثل باقي الواجهة: أول ملف على اليمين وأحدث ملف
يضاف على اليسار. الشكل من نفس هوية البرنامج: تبويب هادي، والنشط عنابي.
"""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget

from .. import icons, theme


class TabChip(QFrame):
    """تبويب واحد: اسم الملف وزر إغلاق."""

    selected = Signal(int)
    closed = Signal(int)

    def __init__(self, index, title, parent=None):
        super().__init__(parent)
        self.index = index
        self.setObjectName('DocTab')
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.setFixedHeight(34)
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 2, 10, 2)
        row.setSpacing(4)

        self.label = QLabel(title)
        self.label.setObjectName('TabName')
        self.label.setMaximumWidth(220)
        row.addWidget(self.label)

        # زر الإغلاق: دائرة ٢٢ بكسل، × مرسومة، تبان دائماً وتستجيب للمرور
        self.close_button = QPushButton()
        self.close_button.setObjectName('TabClose')
        self.close_button.setFixedSize(22, 22)
        self.close_button.setIconSize(QSize(11, 11))
        self.close_button.setCursor(Qt.PointingHandCursor)
        self.close_button.setToolTip('سكّر الملف')
        self.close_button.setFocusPolicy(Qt.NoFocus)
        self.close_button.clicked.connect(lambda: self.closed.emit(self.index))
        row.addWidget(self.close_button)

        self.set_active(False)

    def set_title(self, title):
        self.label.setText(title)
        self.label.setToolTip(title)

    def set_active(self, active):
        self.setProperty('active', bool(active))
        if active:
            self.setStyleSheet(
                f'QFrame#DocTab {{ background: {theme.ACCENT};'
                f' border: 1px solid {theme.ACCENT_HOT}; border-radius: 10px; }}'
                f'QLabel#TabName {{ color: #FFF3E6; font-size: {theme.fs(12)}px; font-weight: bold; }}'
                f'QPushButton#TabClose {{ background: transparent; border: none;'
                f' border-radius: 11px; }}'
                f'QPushButton#TabClose:hover {{ background: rgba(255,255,255,0.20); }}'
                f'QPushButton#TabClose:pressed {{ background: rgba(0,0,0,0.20); }}')
            self.close_button.setIcon(icons.icon('close', 11, '#FFF3E6'))
        else:
            self.setStyleSheet(
                f'QFrame#DocTab {{ background: {theme.PANEL_2};'
                f' border: 1px solid {theme.EDGE_SOFT}; border-radius: 10px; }}'
                f'QLabel#TabName {{ color: {theme.MUTED}; font-size: {theme.fs(12)}px; }}'
                f'QPushButton#TabClose {{ background: transparent; border: none;'
                f' border-radius: 11px; }}'
                f'QPushButton#TabClose:hover {{ background: rgba(255,255,255,0.10); }}'
                f'QPushButton#TabClose:pressed {{ background: rgba(0,0,0,0.25); }}')
            self.close_button.setIcon(icons.icon('close', 11, theme.MUTED))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.selected.emit(self.index)
        super().mousePressEvent(event)


class DocTabs(QWidget):
    """شريط التبويبات تحت الهيدر."""

    selected = Signal(int)
    closed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('TabsBar')
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(theme.TABS_H)
        self.setStyleSheet(
            f'QWidget#TabsBar {{ background: {theme.HEADER};'
            f' border-bottom: 1px solid {theme.EDGE_SOFT}; }}')
        self.chips = []
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(theme.WINDOW_MARGIN + 4, 0, theme.WINDOW_MARGIN + 4, 0)
        self.row.setSpacing(6)
        self.row.addStretch(1)

    def add(self, title):
        chip = TabChip(len(self.chips), title)
        chip.selected.connect(self._on_selected)
        chip.closed.connect(self.closed.emit)
        self.row.insertWidget(self.row.count() - 1, chip)
        self.chips.append(chip)
        return len(self.chips) - 1

    def remove(self, index):
        if not (0 <= index < len(self.chips)):
            return
        chip = self.chips.pop(index)
        self.row.removeWidget(chip)
        chip.setParent(None)
        chip.deleteLater()
        for position, item in enumerate(self.chips):
            item.index = position

    def set_current(self, index):
        for position, chip in enumerate(self.chips):
            chip.set_active(position == index)

    def count(self):
        return len(self.chips)

    def set_title(self, index, title):
        if 0 <= index < len(self.chips):
            self.chips[index].set_title(title)

    def _on_selected(self, index):
        self.selected.emit(index)
