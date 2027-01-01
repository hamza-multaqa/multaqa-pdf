# -*- coding: utf-8 -*-
"""شريط الصفحات المصغّرة: صورة كل صفحة ورقمها، وتفتح الصفحة بالضغط."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont, QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QLabel, QListWidget, QListWidgetItem,
                               QVBoxLayout, QWidget)

from .. import theme

THUMB_WIDTH = 104
THUMB_HEIGHT = 140


class ThumbPanel(QWidget):
    page_picked = Signal(int)
    menu_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Panel')
        self.setFixedWidth(168)
        self.count = 0
        box = QVBoxLayout(self)
        box.setContentsMargins(theme.SPACE_MD, theme.SPACE_MD,
                               theme.SPACE_MD, theme.SPACE_MD)
        box.setSpacing(theme.SPACE_SM)

        head = QLabel('الصفحات')
        head.setObjectName('Section')
        box.addWidget(head, 0, Qt.AlignRight)
        self.counter = QLabel('—')
        self.counter.setObjectName('Meta')
        box.addWidget(self.counter, 0, Qt.AlignRight)

        self.list = QListWidget()
        self.list.setObjectName('Thumbs')
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setFlow(QListWidget.TopToBottom)
        self.list.setWrapping(False)
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setMovement(QListWidget.Static)
        self.list.setSpacing(theme.SPACE_XS)
        self.list.setStyleSheet('QListWidget#Thumbs { padding-left: 6px; }')
        self.list.setIconSize(QSize(THUMB_WIDTH, THUMB_HEIGHT))
        self.list.setUniformItemSizes(True)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.currentRowChanged.connect(self._picked)
        self.list.customContextMenuRequested.connect(self._menu)
        self.list.verticalScrollBar().valueChanged.connect(self._emit_visible)
        box.addWidget(self.list, 1)

        font = QFont(theme.FONT_NUM)
        font.setPointSizeF(8.5)
        self.list.setFont(font)
        self._visible = []

    # ------------------------------------------------------------------ عام
    def set_document(self, count):
        self.count = count
        self.list.clear()
        for index in range(count):
            item = QListWidgetItem(str(index + 1))
            item.setTextAlignment(Qt.AlignHCenter | Qt.AlignBottom)
            item.setSizeHint(QSize(THUMB_WIDTH + 18, THUMB_HEIGHT + 26))
            self.list.addItem(item)
        self.counter.setText(f'1 / {count}' if count else '—')
        self._emit_visible()

    def set_counter(self, index, count=None):
        total = count if count is not None else self.count
        self.counter.setText(f'{index + 1} / {total}' if total else '—')

    def accept_thumb(self, index, image):
        if not (0 <= index < self.list.count()):
            return
        item = self.list.item(index)
        pixmap = QPixmap.fromImage(image)
        if pixmap.isNull():
            return
        scaled = pixmap.scaled(THUMB_WIDTH, THUMB_HEIGHT, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        item.setIcon(QIcon(scaled))

    def select(self, index, notify=False):
        if not (0 <= index < self.list.count()):
            return
        self.list.blockSignals(not notify)
        self.list.setCurrentRow(index)
        self.list.blockSignals(False)
        self.list.scrollToItem(self.list.item(index), QAbstractItemView.EnsureVisible)

    # --------------------------------------------------------------- داخلي
    def _picked(self, row):
        if row >= 0:
            self.page_picked.emit(row)

    def _menu(self, position):
        item = self.list.itemAt(position)
        if item is not None:
            self.menu_requested.emit(self.list.row(item))

    def _emit_visible(self):
        """يطلب مصغّرات الصفحات الظاهرة فقط."""
        if not self.count:
            return
        rect = self.list.viewport().rect()
        wanted = []
        for index in range(self.count):
            item = self.list.item(index)
            item_rect = self.list.visualItemRect(item)
            if item_rect.bottom() < rect.top() - 200:
                continue
            if item_rect.top() > rect.bottom() + 400:
                break
            wanted.append(index)
        if wanted and wanted != self._visible:
            self._visible = wanted
            self.request_thumbs(wanted)

    def request_thumbs(self, indices):
        pass  # تستبدلها النافذة الرئيسية

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._emit_visible()
