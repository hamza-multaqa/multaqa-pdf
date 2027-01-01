# -*- coding: utf-8 -*-
"""تنظيم الصفحات: كل صفحات الملف مربعات على الشاشة، تنتقل بالسحب، تدوّر،
تحذف، تضيف صفحة فارغة، وترجع عن آخر عملية — والتغيير ينزل على الملف بتبويبه.

الشغل كله على نسخة من خطة الصفحات: «تطبيق» ينزّلها على الملف، و«إلغاء»
يرجّع كل شي مثل ما كان.
"""
from PySide6.QtCore import QMimeData, QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QDrag, QFont, QPixmap
from PySide6.QtWidgets import (QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from .. import icons, theme
from ..doc import PageSpec
from .widgets import label

CELL_WIDTH = 150
CELL_HEIGHT = 196
MIME = 'application/x-multaqa-page'


class PageCell(QFrame):
    """مربع صفحة واحدة: صورة الصفحة ورقمها، ويتسحب لموقع ثاني."""

    clicked = Signal(int)
    dropped = Signal(int, int)

    def __init__(self, index, spec, pixmap=None, parent=None):
        super().__init__(parent)
        self.index = index
        self.setObjectName('PageCell')
        self.setFixedSize(CELL_WIDTH + 16, CELL_HEIGHT + 34)
        self.setCursor(Qt.OpenHandCursor)
        self.setAcceptDrops(True)
        self._press = QPoint()
        self._dragging = False

        box = QVBoxLayout(self)
        box.setContentsMargins(8, 8, 8, 6)
        box.setSpacing(4)
        self.picture = QLabel()
        self.picture.setFixedSize(CELL_WIDTH, CELL_HEIGHT)
        self.picture.setAlignment(Qt.AlignCenter)
        self.picture.setStyleSheet(
            f'background: {theme.PAPER}; border: 1px solid #D9D2C7; border-radius: 6px;')
        if pixmap is not None:
            self.picture.setPixmap(pixmap)
        box.addWidget(self.picture, 0, Qt.AlignHCenter)
        self.number = QLabel(str(index + 1))
        self.number.setAlignment(Qt.AlignCenter)
        font = QFont(theme.FONT_NUM)
        font.setPointSizeF(9.0)
        self.number.setFont(font)
        box.addWidget(self.number)
        self.set_selected(False)
        self.rotation = spec.rotation

    def set_thumb(self, pixmap):
        if pixmap is not None and not pixmap.isNull():
            self.picture.setPixmap(pixmap)

    def set_selected(self, flag):
        self.setProperty('selected', bool(flag))
        if flag:
            self.setStyleSheet(
                f'QFrame#PageCell {{ background: rgba(142,18,54,0.20);'
                f' border: 2px solid {theme.ACCENT_HOT}; border-radius: 12px; }}'
                f'QLabel {{ border: none; }}')
        else:
            self.setStyleSheet(
                'QFrame#PageCell { background: transparent; border: 2px solid transparent;'
                ' border-radius: 12px; }')

    # ------------------------------------------------------------- السحب
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press = event.position().toPoint()
            self._dragging = False
            self.clicked.emit(self.index)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not (event.buttons() & Qt.LeftButton):
            return
        if (event.position().toPoint() - self._press).manhattanLength() < 12:
            return
        self._dragging = True
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(MIME, str(self.index).encode('utf-8'))
        drag.setMimeData(mime)
        pixmap = self.grab()
        drag.setPixmap(pixmap.scaled(QSize(CELL_WIDTH // 2, CELL_HEIGHT // 2),
                                     Qt.KeepAspectRatio, Qt.SmoothTransformation))
        drag.setHotSpot(QPoint(pixmap.width() // 4, pixmap.height() // 4))
        drag.exec(Qt.MoveAction)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(MIME):
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(MIME):
            event.acceptProposedAction()

    def dropEvent(self, event):
        if not event.mimeData().hasFormat(MIME):
            return
        try:
            source = int(bytes(event.mimeData().data(MIME)).decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            return
        event.acceptProposedAction()
        if source != self.index:
            self.dropped.emit(source, self.index)


class OrganizeDialog(QDialog):
    """شاشة تنظيم الصفحات كاملة."""

    applied = Signal()

    def __init__(self, document, parent=None):
        super().__init__(parent)
        self.document = document
        self.setWindowTitle('تنظيم الصفحات')
        self.setStyleSheet(theme.sheet() + f'QDialog {{ background: {theme.BG}; }}')
        self.setLayoutDirection(Qt.RightToLeft)

        self.original = [spec.copy() for spec in document.plan.specs]
        self.working = [spec.copy() for spec in document.plan.specs]
        # الخطة الحيّة تشير للنسخة اللي نشتغل عليها، حتى تُرسم الصفحات منها
        document.plan.specs = self.working
        self.history = []
        self.selected = 0
        self.cells = []
        self._cache = {}
        self._queue = []
        self._columns = 0
        self._timer = QTimer(self)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self._render_next)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(theme.WINDOW_MARGIN + 6, theme.WINDOW_MARGIN,
                                 theme.WINDOW_MARGIN + 6, theme.WINDOW_MARGIN)
        outer.setSpacing(theme.SPACE_MD)
        outer.addLayout(self._header())
        outer.addLayout(self._actions())

        self.scroller = QScrollArea()
        self.scroller.setWidgetResizable(True)
        self.scroller.setFrameShape(QFrame.NoFrame)
        self.scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.host = QWidget()
        self.grid = QGridLayout(self.host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(10)
        self.scroller.setWidget(self.host)
        outer.addWidget(self.scroller, 1)

        self.footer = label('اسحب أي صفحة لموقع ثاني. اضغط صفحة واختر تدوير أو حذف '
                            'أو إضافة صفحة فارغة بعدها.', 'Meta')
        outer.addWidget(self.footer)
        outer.addLayout(self._footer_buttons())

        self._build_grid()
        self._update_actions()

    # ------------------------------------------------------------- البناء
    def _header(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        badge = QLabel()
        badge.setFixedSize(44, 44)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(icons.pixmap('thumbs', 22, theme.ICON))
        badge.setStyleSheet(f'background: {theme.GRAD_BADGE}; border: 1px solid'
                            f' rgba(233,185,73,0.42); border-radius: 14px;')
        row.addWidget(badge)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label('تنظيم الصفحات', 'ScreenTitle'))
        self.subtitle = label('', 'Meta')
        titles.addWidget(self.subtitle)
        row.addLayout(titles)
        row.addStretch(1)
        close = QPushButton('إغلاق')
        close.setObjectName('Outline')
        close.setMinimumHeight(38)
        close.clicked.connect(self.reject)
        row.addWidget(close)
        return row

    def _actions(self):
        row = QHBoxLayout()
        row.setSpacing(theme.SPACE_SM)
        self.rotate_right = QPushButton('تدوير ٩٠°')
        self.rotate_left = QPushButton('تدوير ‎-٩٠°')
        self.delete_button = QPushButton('حذف الصفحة')
        self.add_blank = QPushButton('إضافة صفحة فارغة')
        self.undo_button = QPushButton('تراجع')
        for button in (self.rotate_right, self.rotate_left, self.delete_button,
                       self.add_blank, self.undo_button):
            button.setObjectName('Ghost')
            button.setMinimumHeight(36)
            row.addWidget(button)
        row.addStretch(1)
        self.counter = label('', 'Meta')
        row.addWidget(self.counter)
        self.rotate_right.clicked.connect(lambda: self._rotate(90))
        self.rotate_left.clicked.connect(lambda: self._rotate(-90))
        self.delete_button.clicked.connect(self._delete)
        self.add_blank.clicked.connect(self._insert_blank)
        self.undo_button.clicked.connect(self._undo)
        return row

    def _footer_buttons(self):
        row = QHBoxLayout()
        row.setSpacing(theme.SPACE_SM)
        row.addStretch(1)
        cancel = QPushButton('إلغاء')
        cancel.setObjectName('Ghost')
        cancel.setMinimumHeight(40)
        cancel.clicked.connect(self.reject)
        apply_button = QPushButton('تطبيق على الملف')
        apply_button.setObjectName('Primary')
        apply_button.setMinimumHeight(40)
        apply_button.clicked.connect(self._apply)
        row.addWidget(cancel)
        row.addWidget(apply_button)
        return row

    # ------------------------------------------------------- الشبكة والصور
    def _columns_for_width(self):
        width = max(320, self.scroller.viewport().width())
        return max(2, min(8, width // (CELL_WIDTH + 34)))

    def _build_grid(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.cells = []
        columns = self._columns_for_width()
        self._columns = columns
        for index, spec in enumerate(self.working):
            cell = PageCell(index, spec, self._cached(spec))
            cell.clicked.connect(self._select)
            cell.dropped.connect(self._move)
            row, column = divmod(index, columns)
            # من اليمين لليسار: العمود الأول على اليمين
            self.grid.addWidget(cell, row, column)
            self.cells.append(cell)
        self._queue = [index for index, spec in enumerate(self.working)
                       if self._cached(spec) is None]
        if self._queue:
            self._timer.start()
        self._update_counter()
        self._mark_selection()

    def _cached(self, spec):
        return self._cache.get((spec.source, spec.rotation))

    def _thumb(self, index):
        spec = self.working[index]
        key = (spec.source, spec.rotation)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        try:
            width, height = self.document.size(index)
        except Exception:
            width, height = 595.0, 842.0
        scale = max(0.05, min(CELL_WIDTH / max(1.0, width),
                                 CELL_HEIGHT / max(1.0, height)))
        try:
            image = self.document.render(index, scale=scale)
        except Exception:
            return None
        pixmap = QPixmap.fromImage(image).scaled(CELL_WIDTH, CELL_HEIGHT,
                                                 Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._cache[key] = pixmap
        return pixmap

    def _render_next(self):
        if not self._queue:
            self._timer.stop()
            return
        index = self._queue.pop(0)
        if index < len(self.working) and index < len(self.cells):
            pixmap = self._thumb(index)
            if pixmap is not None:
                self.cells[index].set_thumb(pixmap)
        if not self._queue:
            self._timer.stop()

    # ------------------------------------------------------------- العمليات
    def _remember(self):
        self.history.append([spec.copy() for spec in self.working])
        self.history = self.history[-40:]

    def _select(self, index):
        self.selected = max(0, min(index, len(self.working) - 1))
        self._mark_selection()
        self._update_actions()

    def _mark_selection(self):
        for position, cell in enumerate(self.cells):
            cell.set_selected(position == self.selected)

    def _rotate(self, degrees):
        if not self.working:
            return
        self._remember()
        spec = self.working[self.selected]
        spec.rotation = (spec.rotation + degrees) % 360
        self._rebuild_keep_scroll()

    def _delete(self):
        if len(self.working) <= 1:
            self.footer.setText('ما ينحذف آخر صفحة بالملف.')
            return
        self._remember()
        del self.working[self.selected]
        self.selected = min(self.selected, len(self.working) - 1)
        self._rebuild_keep_scroll()

    def _insert_blank(self):
        if not self.working:
            return
        self._remember()
        width, height = self.document.size(self.selected)
        self.working.insert(self.selected + 1, PageSpec(None, 0, (width, height)))
        self.selected = min(self.selected + 1, len(self.working) - 1)
        self._rebuild_keep_scroll()

    def _move(self, source, target):
        if not (0 <= source < len(self.working)) or not (0 <= target < len(self.working)):
            return
        self._remember()
        spec = self.working.pop(source)
        self.working.insert(target, spec)
        self.selected = target
        self._rebuild_keep_scroll()

    def _undo(self):
        if not self.history:
            return
        self.working = self.history.pop()
        self.document.plan.specs = self.working
        self.selected = min(self.selected, len(self.working) - 1)
        self._rebuild_keep_scroll()

    def _rebuild_keep_scroll(self):
        position = self.scroller.verticalScrollBar().value()
        self._build_grid()
        self.scroller.verticalScrollBar().setValue(position)
        self._update_actions()

    # ------------------------------------------------------------- الحالة
    def _update_counter(self):
        self.counter.setText(f'{len(self.working)} صفحة')
        self.subtitle.setText(f'الملف: {self.document.title()}')

    def _update_actions(self):
        self.undo_button.setEnabled(bool(self.history))
        self.delete_button.setEnabled(len(self.working) > 1)
        for button in (self.rotate_right, self.rotate_left, self.add_blank):
            button.setEnabled(bool(self.working))

    def _apply(self):
        plan = self.document.plan
        plan.specs = self.original        # الحالة اللي قبل التعديل
        plan.snapshot('تنظيم الصفحات')
        plan.specs = self.working
        self.applied.emit()
        self.accept()

    def reject(self):
        # إلغاء: نرجّع الخطة مثل ما كانت
        self.document.plan.specs = self.original
        super().reject()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._columns_for_width() != self._columns:
            self._build_grid()
