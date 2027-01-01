# -*- coding: utf-8 -*-
"""شريط الصفحات المصغّرة: صورة كل صفحة ورقمها، وتفتح الصفحة بالضغط.

كروت مرسومة بدل قائمة Qt: الصفحة المختارة تطلع بإطار عنابي والرقم ذهبي،
بلا تلوين أزرق من ستايل النظام.
"""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget)

from .. import theme

THUMB_WIDTH = 138
THUMB_HEIGHT = 178
CARD_WIDTH = THUMB_WIDTH + 18
CARD_HEIGHT = THUMB_HEIGHT + 34


class ThumbCard(QFrame):
    """صفحة واحدة: صورة بيضاء ورقمها تحتها."""

    clicked = Signal(int)
    menu = Signal(int)

    def __init__(self, index, parent=None):
        super().__init__(parent)
        self.index = index
        self.setObjectName('ThumbCard')
        self.setProperty('current', False)
        self.setFixedSize(CARD_WIDTH, CARD_HEIGHT)
        self.setCursor(Qt.PointingHandCursor)
        box = QVBoxLayout(self)
        box.setContentsMargins(8, 8, 8, 4)
        box.setSpacing(4)
        self.picture = QLabel()
        self.picture.setFixedSize(THUMB_WIDTH, THUMB_HEIGHT)
        self.picture.setAlignment(Qt.AlignCenter)
        self.picture.setStyleSheet(
            f'background: {theme.PAPER}; border: 1px solid #D9D2C7; border-radius: 6px;')
        box.addWidget(self.picture, 0, Qt.AlignHCenter)
        self.number = QLabel(str(index + 1))
        self.number.setAlignment(Qt.AlignCenter)
        font = QFont(theme.FONT_NUM)
        font.setPointSizeF(9.0)
        self.number.setFont(font)
        box.addWidget(self.number)
        self._apply_style()

    def set_thumb(self, pixmap):
        if pixmap is None or pixmap.isNull():
            return
        self.picture.setPixmap(pixmap.scaled(THUMB_WIDTH - 2, THUMB_HEIGHT - 2,
                                             Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def set_current(self, flag):
        flag = bool(flag)
        if flag == bool(self.property('current')):
            return
        self.setProperty('current', flag)
        self._apply_style()

    def _apply_style(self):
        current = bool(self.property('current'))
        if current:
            self.setStyleSheet(
                f'QFrame#ThumbCard {{ background: rgba(142,18,54,0.20);'
                f' border: 2px solid {theme.ACCENT_HOT}; border-radius: 12px; }}')
            self.number.setStyleSheet(f'color: {theme.GOLD}; font-size: {theme.fs(11)}px;')
        else:
            self.setStyleSheet(
                'QFrame#ThumbCard { background: transparent; border: 2px solid transparent;'
                ' border-radius: 12px; }')
            self.number.setStyleSheet(f'color: {theme.MUTED}; font-size: {theme.fs(11)}px;')

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.index)
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        self.menu.emit(self.index)
        event.accept()


class ThumbPanel(QWidget):
    page_picked = Signal(int)
    menu_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Panel')
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(theme.THUMBS_WIDTH)
        self.count = 0
        self.cards = []
        self._visible = []

        box = QVBoxLayout(self)
        box.setContentsMargins(theme.SPACE_MD, theme.SPACE_MD,
                               theme.SPACE_MD, theme.SPACE_MD)
        box.setSpacing(theme.SPACE_SM)

        # نفس صف التصميم: العدد على اليسار، والعنوان على اليمين
        head = QHBoxLayout()
        head.setSpacing(6)
        self.counter = QLabel('—')
        self.counter.setObjectName('Meta')
        head.addWidget(self.counter)
        head.addStretch(1)
        title = QLabel('الصفحات')
        title.setObjectName('Section')
        head.addWidget(title)
        box.addLayout(head)

        self.scroller = QScrollArea()
        self.scroller.setWidgetResizable(True)
        self.scroller.setFrameShape(QFrame.NoFrame)
        self.scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.host = QWidget()
        self.column = QVBoxLayout(self.host)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(4)
        self.column.addStretch(1)
        self.scroller.setWidget(self.host)
        self.scroller.verticalScrollBar().valueChanged.connect(self._emit_visible)
        box.addWidget(self.scroller, 1)

    # ------------------------------------------------------------------ عام
    def set_document(self, count):
        self.count = count
        while self.column.count() > 1:
            item = self.column.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.cards = []
        for index in range(count):
            card = ThumbCard(index)
            card.clicked.connect(self.page_picked.emit)
            card.menu.connect(self.menu_requested.emit)
            self.column.insertWidget(index, card)
            self.cards.append(card)
        self.counter.setText(f'1 / {count}' if count else '—')
        self.scroller.verticalScrollBar().setValue(0)
        self._visible = []
        self._emit_visible()

    def set_counter(self, index, count=None):
        total = count if count is not None else self.count
        self.counter.setText(f'{index + 1} / {total}' if total else '—')

    def accept_thumb(self, index, image):
        if not (0 <= index < len(self.cards)):
            return
        pixmap = QPixmap.fromImage(image)
        self.cards[index].set_thumb(pixmap)

    def select(self, index, notify=False):
        if not (0 <= index < len(self.cards)):
            return
        for position, card in enumerate(self.cards):
            card.set_current(position == index)
        self.scroller.ensureWidgetVisible(self.cards[index], 0, 0)
        if notify:
            self.page_picked.emit(index)

    # --------------------------------------------------------------- داخلي
    def _emit_visible(self, *_):
        """يطلب مصغّرات الصفحات الظاهرة فقط."""
        if not self.count:
            return
        top = self.scroller.verticalScrollBar().value()
        height = self.scroller.viewport().height()
        first = max(0, int(top // CARD_HEIGHT) - 1)
        last = min(self.count - 1, int((top + height) // CARD_HEIGHT) + 1)
        wanted = list(range(first, last + 1))
        if wanted and wanted != self._visible:
            self._visible = wanted
            self.request_thumbs(wanted)

    def request_thumbs(self, indices):
        pass  # تستبدلها النافذة الرئيسية

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._emit_visible()
