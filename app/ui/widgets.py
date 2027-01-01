# -*- coding: utf-8 -*-
"""عناصر صغيرة مشتركة: أزرار أيقونات، شرائح، اختيار مقسّم، وشريط عنوان بلا إطار."""
from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from .. import icons, theme


class IconButton(QPushButton):
    """زر أيقونة صغير، بلا إطار، يتلوّن عند المرور."""

    def __init__(self, name, tooltip='', size=34, icon_size=18, color=theme.TEXT, parent=None):
        super().__init__(parent)
        self.setObjectName('Ghost')
        self.icon_name = name
        self.icon_size_px = icon_size
        self.icon_color = color
        self.setIcon(icons.icon(name, icon_size, color))
        self.setIconSize(QSize(icon_size, icon_size))
        self.setFixedSize(size, size)
        self.setCursor(Qt.PointingHandCursor)
        if tooltip:
            self.setToolTip(tooltip)
        self.setStyleSheet(f'QPushButton {{ border-radius: {size // 2}px; }}')


class TextIconButton(QPushButton):
    """زر بنص وأيقونة معاً (طباعة، فتح ملف)."""

    def __init__(self, name, text, primary=False, icon_size=17, parent=None):
        super().__init__(text, parent)
        self.setObjectName('Primary' if primary else 'Ghost')
        self.icon_name = name
        self.icon_size_px = icon_size
        self.icon_color = '#FFF3E6' if primary else theme.TEXT
        self.setIcon(icons.icon(name, icon_size, self.icon_color))
        self.setIconSize(QSize(icon_size, icon_size))
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(44 if primary else 36)
        if primary:
            # الطباعة هي أهم زر بالبرنامج: أعرض وأكبر من الباقي
            self.setStyleSheet(
                'QPushButton { padding: 10px 22px; font-size: {theme.fs(15)}px; border-radius: 12px; }')


def open_full(dialog, parent):
    """تفتح نافذة بمقاس النافذة الأم وبلا إطار: شاشة كاملة داخل البرنامج."""
    dialog.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
    if parent is not None:
        dialog.resize(parent.size())
        dialog.move(parent.mapToGlobal(parent.rect().topLeft()))
    return dialog.exec()


class Chip(QLabel):
    def __init__(self, text='', gold=False, parent=None):
        super().__init__(text, parent)
        self.setObjectName('GoldChip' if gold else 'Chip')
        self.setAlignment(Qt.AlignCenter)


class Segmented(QWidget):
    """اختيار واحد من عدة، بشكل أزرار ملتصقة."""

    changed = Signal(str)

    def __init__(self, options, current=None, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = {}
        for key, label in options:
            button = QPushButton(label)
            button.setObjectName('Seg')
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setProperty('key', key)
            self.group.addButton(button)
            self.buttons[key] = button
            row.addWidget(button, 1)
        self.group.buttonClicked.connect(self._clicked)
        if current and current in self.buttons:
            self.buttons[current].setChecked(True)
        elif self.buttons:
            next(iter(self.buttons.values())).setChecked(True)

    def set_compact(self, on=True):
        """أزرار بعرض المحتوى مصفوفة على اليمين مثل التصميم."""
        if not on:
            return
        for button in self.buttons.values():
            button.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
            button.setMinimumWidth(92)
        self.layout().addStretch(1)

    def _clicked(self, button):
        self.changed.emit(button.property('key'))

    def value(self):
        for key, button in self.buttons.items():
            if button.isChecked():
                return key
        return None

    def set_value(self, key):
        if key in self.buttons:
            self.buttons[key].setChecked(True)


class Combo(QComboBox):
    """قائمة منسدلة بهوية البرنامج، بنفس واجهة Segmented (value/set_value/changed)."""

    changed = Signal(str)

    def __init__(self, options, current=None, parent=None):
        super().__init__(parent)
        self.setObjectName('Combo')
        self.setMinimumHeight(36)
        self.setCursor(Qt.PointingHandCursor)
        self.setLayoutDirection(Qt.RightToLeft)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(12)
        for key, text in options:
            self.addItem(text, key)
        if current is not None:
            self.set_value(current)
        self.currentIndexChanged.connect(
            lambda _index: self.changed.emit(self.value()))

    def value(self):
        return self.currentData()

    def set_value(self, key):
        for index in range(self.count()):
            if self.itemData(index) == key:
                self.blockSignals(True)
                self.setCurrentIndex(index)
                self.blockSignals(False)
                return

    def set_options(self, options, current=None):
        """يعيد بناء العناصر (مقاسات الورق تتغيّر حسب الطابعة)."""
        keep = current if current is not None else self.value()
        self.blockSignals(True)
        self.clear()
        for key, text in options:
            self.addItem(text, key)
        self.blockSignals(False)
        self.set_value(keep)


class Divider(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(1)
        self.setStyleSheet(f'background: {theme.EDGE_SOFT};')


class Toast(QLabel):
    """رسالة قصيرة تطلع فوق الشاشة وتختفي لحالها."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Inset')
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet(
            f'background: {theme.PANEL_2}; border: 1px solid {theme.ACCENT_HOT};'
            f'border-radius: 12px; padding: 10px 18px; font-size: {theme.fs(13)}px; color: {theme.TEXT};')
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text, msec=2600):
        self.setText(text)
        self.adjustSize()
        parent = self.parentWidget()
        if parent is not None:
            self.move(int((parent.width() - self.width()) / 2), parent.height() - self.height() - 40)
        self.raise_()
        self.show()
        self._timer.start(msec)


class WindowButton(QPushButton):
    """زر نافذة (تصغير/تكبير/إغلاق) مرسوم، لأن النافذة بلا إطار."""

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setFixedSize(30, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.setFlat(True)
        hover = '#B3261E' if kind == 'close' else '#2A2224'
        self.setStyleSheet(
            f'QPushButton {{ border: none; border-radius: 7px; background: transparent; }}'
            f'QPushButton:hover {{ background: {hover}; }}')

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        color = QColor(theme.MUTED if self.kind != 'close' else theme.TEXT)
        painter.setPen(color)
        center = self.rect().center()
        if self.kind == 'close':
            painter.drawLine(center.x() - 4, center.y() - 4, center.x() + 4, center.y() + 4)
            painter.drawLine(center.x() - 4, center.y() + 4, center.x() + 4, center.y() - 4)
        elif self.kind == 'min':
            painter.drawLine(center.x() - 5, center.y() + 4, center.x() + 5, center.y() + 4)
        else:
            painter.drawRect(center.x() - 4, center.y() - 4, 8, 8)
        painter.end()


class Header(QWidget):
    """شريط علوي بلا إطار: سحب النافذة، وزرّي التكبير والإغلاق."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.setObjectName('Header')
        self.window_ref = window
        self.setFixedHeight(48)
        self._drag_offset = None
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(8)
        self.left = QHBoxLayout()
        self.left.setSpacing(4)
        row.addLayout(self.left)
        row.addStretch(1)
        self.center = QHBoxLayout()
        self.center.setSpacing(8)
        row.addLayout(self.center)
        row.addStretch(1)
        self.right = QHBoxLayout()
        self.right.setSpacing(8)
        row.addLayout(self.right)
        for kind in ('close', 'max', 'min'):
            button = WindowButton(kind, self)
            if kind == 'min':
                button.clicked.connect(window.showMinimized)
            elif kind == 'max':
                button.clicked.connect(self._toggle_max)
            else:
                button.clicked.connect(window.close)
            # في اتجاه من اليمين لليسار أول مجموعة تنضاف تطلع على اليمين:
            # زر الإغلاق أقصى اليمين مثل كل نوافذ ويندوز
            self.left.addWidget(button)

    def _toggle_max(self):
        if self.window_ref.isMaximized():
            self.window_ref.showNormal()
        else:
            self.window_ref.showMaximized()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.window_ref.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            if self.window_ref.isMaximized():
                self.window_ref.showNormal()
            self.window_ref.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_offset = None

    def mouseDoubleClickEvent(self, event):
        self._toggle_max()


def label(text, name=None, align=None, wrap=False):
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    if align is not None:
        widget.setAlignment(align)
    widget.setWordWrap(wrap)
    return widget


def big_number(value, currency='د.ع'):
    """سعر كبير: الرقم بخط الأرقام والعملة بخط النصوص."""
    widget = QWidget()
    row = QHBoxLayout(widget)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(6)
    number = QLabel(f'{value:,}' if isinstance(value, int) else str(value))
    number.setObjectName('BigPrice')
    currency_label = QLabel(currency)
    currency_label.setStyleSheet(f'color: {theme.GOLD}; font-size: {theme.fs(13)}px; padding-bottom: 6px;')
    row.addWidget(number)
    row.addWidget(currency_label, 0, Qt.AlignBottom)
    row.addStretch(1)
    return widget, number
