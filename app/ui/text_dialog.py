# -*- coding: utf-8 -*-
"""نافذة تعديل النص.

وضعان:
- «تعديل مباشر»: تضغط على أي كلمة أو سطر، يتحدد النص اللي تحته، تكتب البديل،
  وينحذف القديم من محتوى الصفحة وينكتب الجديد بنفس الموضع والخط والمقاس واللون.
  يشتغل على الملفات اللي عندها طبقة نص حقيقية.
- «صندوق يدوي»: تسحب مستطيلاً ويُغطّى بلون الصفحة ويُكتب فوقه. هذا للكتب
  الممسوحة اللي ما فيها نص، وللحالات اللي ما نعرف نعدلها بأمان.
"""
from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QSpinBox, QTextEdit, QVBoxLayout,
                               QWidget)

from .. import icons, text_edit, theme
from .widgets import Divider, Segmented, label

MODES = [('line', 'تعديل مباشر'), ('box', 'صندوق يدوي')]


class PageCanvas(QWidget):
    """صفحة معروضة بمقاسها: نقرة تحدد سطراً، أو سحب يرسم مستطيلاً."""

    picked = Signal(object)          # QRectF بالنقاط (من فوق لليسار)
    point_picked = Signal(object)    # QPointF بالنقاط (من فوق لليسار)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(360, 420)
        self.setCursor(Qt.PointingHandCursor)
        self.image = None
        self.width_pt = 595.0
        self.height_pt = 842.0
        self.selection = None
        self.mode = 'line'
        self._start = None
        self._origin = QPoint(0, 0)
        self._size = QSize(1, 1)

    def set_page(self, image, width_pt, height_pt):
        self.image = image
        self.width_pt = max(1.0, float(width_pt))
        self.height_pt = max(1.0, float(height_pt))
        self.selection = None
        self.update()

    def set_mode(self, mode):
        self.mode = mode
        self.selection = None
        self.setCursor(Qt.PointingHandCursor if mode == 'line' else Qt.CrossCursor)
        self.update()

    def _fit(self):
        """مستطيل الصفحة داخل الودجة مع الحفاظ على النسبة."""
        margin = 12
        available_w = max(1, self.width() - margin * 2)
        available_h = max(1, self.height() - margin * 2)
        scale = min(available_w / self.width_pt, available_h / self.height_pt)
        width = int(self.width_pt * scale)
        height = int(self.height_pt * scale)
        left = (self.width() - width) // 2
        top = (self.height() - height) // 2
        return QRect(left, top, width, height)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.BG))
        area = self._fit()
        self._origin = area.topLeft()
        self._size = area.size()
        if self.image is None:
            painter.setPen(QColor(theme.DIM))
            painter.drawText(area, Qt.AlignCenter, '…')
            return
        painter.drawImage(area, self.image)
        painter.setPen(QPen(QColor(0, 0, 0, 90)))
        painter.drawRect(area)
        if self.selection is not None:
            scale = area.width() / self.width_pt
            box = QRectF(area.x() + self.selection.x() * scale,
                         area.y() + self.selection.y() * scale,
                         self.selection.width() * scale,
                         self.selection.height() * scale)
            painter.setPen(QPen(QColor(theme.GOLD), 2, Qt.DashLine if self.mode == 'box' else Qt.SolidLine))
            painter.fillRect(box, QColor(243, 193, 94, 45 if self.mode == 'box' else 60))
            painter.drawRect(box)

    def _to_points(self, position):
        if not self._size.width() or not self._size.height():
            return QPoint(0, 0)
        x = (position.x() - self._origin.x()) * self.width_pt / self._size.width()
        y = (position.y() - self._origin.y()) * self.height_pt / self._size.height()
        return QPoint(int(max(0, min(self.width_pt, x))), int(max(0, min(self.height_pt, y))))

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        point = self._to_points(event.position().toPoint())
        if self.mode == 'line':
            self.point_picked.emit(QPoint(point.x(), point.y()))
            return
        self._start = point
        self.selection = None
        self.update()

    def mouseMoveEvent(self, event):
        if self._start is None:
            return
        now = self._to_points(event.position().toPoint())
        self.selection = QRectF(min(self._start.x(), now.x()), min(self._start.y(), now.y()),
                                abs(now.x() - self._start.x()), abs(now.y() - self._start.y()))
        self.update()

    def mouseReleaseEvent(self, event):
        if self._start is None:
            return
        self._start = None
        if self.selection is not None and self.selection.width() > 6 and self.selection.height() > 5:
            self.picked.emit(self.selection)
        self.update()

    def select_box(self, rect):
        """يعلّم مستطيلاً جاهزاً (سطر مختار) بإحداثيات العرض."""
        self.selection = rect
        self.update()

    def clear_selection(self):
        self.selection = None
        self.update()


class TextDialog(QDialog):
    """تعديل نص الصفحة: مباشرة في مكانه، أو بصندوق يدوي للملفات الممسوحة."""

    edited = Signal()

    def __init__(self, document, current_page=0, parent=None):
        super().__init__(parent)
        self.document = document
        self.page = max(0, min(document.page_count() - 1, current_page))
        self.selection = None
        self.run = None
        self.setWindowTitle('تعديل النص')
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumSize(1020, 740)
        self.setStyleSheet(theme.sheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)
        root.addLayout(self._header())
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self._side_panel())
        row.addWidget(self._canvas_panel(), 1)
        root.addLayout(row, 1)
        self._render_page()

    # ---------------------------------------------------------------- الهيكل
    def _header(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        badge = QLabel()
        badge.setFixedSize(44, 44)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(icons.pixmap('edit', 22, theme.ICON))
        badge.setStyleSheet(f'background: {theme.GRAD_BADGE}; border: 1px solid'
                            f' rgba(233,185,73,0.42); border-radius: 14px;')
        row.addWidget(badge)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label('تعديل النص', 'ScreenTitle'))
        self.subtitle = label(self.document.title(), 'Meta')
        titles.addWidget(self.subtitle)
        row.addLayout(titles)
        row.addStretch(1)

        self.page_label = label('', 'Num')
        row.addWidget(self.page_label)
        previous = QPushButton('السابقة')
        previous.setObjectName('Outline')
        previous.setMinimumHeight(38)
        previous.clicked.connect(lambda: self._step(-1))
        row.addWidget(previous)
        following = QPushButton('التالية')
        following.setObjectName('Outline')
        following.setMinimumHeight(38)
        following.clicked.connect(lambda: self._step(1))
        row.addWidget(following)
        close = QPushButton('إغلاق')
        close.setObjectName('Outline')
        close.setMinimumHeight(38)
        close.clicked.connect(self.accept)
        row.addWidget(close)
        return row

    def _canvas_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        box = QVBoxLayout(panel)
        box.setContentsMargins(10, 10, 10, 10)
        box.setSpacing(8)
        self.canvas = PageCanvas()
        self.canvas.picked.connect(self._picked)
        self.canvas.point_picked.connect(self._point_picked)
        box.addWidget(self.canvas, 1)
        self.hint = label('اضغط على أي كلمة أو سطر بالصفحة، بعدين اكتب البديل', 'Meta')
        box.addWidget(self.hint)
        return panel

    def _side_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        panel.setFixedWidth(440)
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(10)

        self.mode = Segmented(MODES, 'line')
        self.mode.changed.connect(self._mode_changed)
        box.addWidget(self.mode)
        box.addWidget(Divider())

        box.addWidget(label('النص الجديد', 'FieldLabel'))
        self.text = QTextEdit()
        self.text.setObjectName('EditText')
        self.text.setPlaceholderText('اكتب هنا للاستبدال السطر المحدد…')
        self.text.setFixedHeight(84)
        self.text.setAcceptRichText(False)
        self.text.textChanged.connect(self._refresh)
        box.addWidget(self.text)

        # خيارات الوضع اليدوي
        self.box_options = QWidget()
        manual = QVBoxLayout(self.box_options)
        manual.setContentsMargins(0, 0, 0, 0)
        manual.setSpacing(8)
        manual.addWidget(label('المحاذاة', 'FieldLabel'))
        self.align = Segmented(text_edit.ALIGNMENTS, 'right')
        manual.addWidget(self.align)
        size_row = QHBoxLayout()
        size_row.setSpacing(8)
        size_row.addWidget(label('حجم الخط', 'FieldLabel'))
        self.size = QSpinBox()
        self.size.setRange(5, 200)
        self.size.setValue(12)
        self.size.setSuffix(' نقطة')
        size_row.addWidget(self.size)
        size_row.addStretch(1)
        manual.addLayout(size_row)
        box.addWidget(self.box_options)

        # خيار الوضع المباشر
        self.line_options = QWidget()
        direct = QVBoxLayout(self.line_options)
        direct.setContentsMargins(0, 0, 0, 0)
        direct.setSpacing(8)
        self.fit = QCheckBox('اضغط النص على عرض السطر')
        self.fit.setToolTip('يضغط البديل إذا كان أطول من النص القديم حتى ما يمتد على جاره')
        direct.addWidget(self.fit)
        box.addWidget(self.line_options)

        box.addWidget(Divider())
        self.current_label = label('النص الحالي', 'FieldLabel')
        box.addWidget(self.current_label)
        self.current = QLabel('—')
        self.current.setObjectName('Inset')
        self.current.setWordWrap(True)
        self.current.setMinimumHeight(64)
        self.current.setAlignment(Qt.AlignRight | Qt.AlignTop | Qt.AlignAbsolute)
        self.current.setStyleSheet(
            f'background: {theme.INSET}; border: 1px solid {theme.EDGE_SOFT};'
            f'border-radius: 14px; padding: 12px 14px; color: {theme.TEXT}; font-size: {theme.fs(13)}px;')
        box.addWidget(self.current)

        self.info = label('ما فيه تحديد بعد.', 'Meta', wrap=True)
        self.info.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        box.addWidget(self.info)
        box.addStretch(1)

        self.apply_button = QPushButton('تطبيق على الصفحة')
        self.apply_button.setObjectName('Primary')
        self.apply_button.setIcon(icons.icon('save', 18, '#FFF3E6'))
        self.apply_button.setIconSize(QSize(18, 18))
        self.apply_button.setMinimumHeight(44)
        self.apply_button.setEnabled(False)
        self.apply_button.clicked.connect(self._apply)
        box.addWidget(self.apply_button)

        self.undo_button = QPushButton('تراجع عن آخر تعديل')
        self.undo_button.setObjectName('Ghost')
        self.undo_button.setMinimumHeight(36)
        self.undo_button.clicked.connect(self._undo)
        box.addWidget(self.undo_button)

        done = QPushButton('تم')
        done.setObjectName('Ghost')
        done.setMinimumHeight(36)
        done.clicked.connect(self.accept)
        box.addWidget(done)
        return panel

    # ----------------------------------------------------------------- العمل
    def _text(self):
        return self.text.toPlainText().strip()

    def _edits(self):
        return self.document.plan.specs[self.page].edits

    def _mode_changed(self, mode):
        self.canvas.set_mode(mode)
        self.run = None
        self.selection = None
        self.canvas.clear_selection()
        self.line_options.setVisible(mode == 'line')
        self.box_options.setVisible(mode == 'box')
        self.hint.setText('اضغط على أي كلمة أو سطر بالصفحة، بعدين اكتب البديل'
                          if mode == 'line' else
                          'اسحب مستطيلاً فوق النص القديم، بعدين اكتب البديل')
        self._refresh()

    def _render_page(self):
        width_pt, height_pt = self.document.size(self.page)
        target_width = max(320, self.canvas.width() - 24)
        scale = max(0.4, min(3.0, target_width / max(1.0, width_pt)))
        try:
            image = self.document.render(self.page, scale=scale)
        except Exception:
            image = None
        self.canvas.set_page(image, width_pt, height_pt)
        self.page_label.setText(f'صفحة {self.page + 1} من {self.document.page_count()}')
        self.undo_button.setEnabled(bool(self._edits()) or self.document.can_undo_inplace()
                                    or self.document.plan.can_undo())
        if not self.document.has_text(self.page) and self.mode.value() == 'line':
            self.hint.setText('هذي الصفحة ما فيها طبقة نص (صورة ممسوحة) — استخدم «صندوق يدوي».')
        self._refresh()

    def _step(self, delta):
        target = self.page + delta
        if 0 <= target < self.document.page_count():
            self.page = target
            self.selection = None
            self.run = None
            self.canvas.clear_selection()
            self._render_page()

    def _point_picked(self, point):
        width_pt, height_pt = self.document.size(self.page)
        run = self.document.run_at(self.page, point.x(), height_pt - point.y())
        if not run:
            self.run = None
            self.canvas.clear_selection()
            self.current.setText('—')
            self.info.setText('ما لقينا نص تحت هذي النقطة — جرّب على كلمة ثانية أو استخدم الصندوق اليدوي.')
            self._refresh()
            return
        self.run = run
        left, bottom, right, top = run['box']
        self.canvas.select_box(QRectF(left, height_pt - top, right - left, top - bottom))
        text = (run.get('text') or '').strip()
        self.current.setText(text[:220] + ('…' if len(text) > 220 else ''))
        self.text.setFocus()
        self._refresh()

    def _picked(self, rect):
        self.selection = rect
        self.size.setValue(int(max(6, round(rect.height() * 0.62))))
        self._refresh()

    def _refresh(self):
        direct = self.mode.value() == 'line'
        self.line_options.setVisible(direct)
        self.box_options.setVisible(not direct)
        if direct:
            if self.run is None:
                self.info.setText('ما فيه سطر محدد بعد — اضغط على كلمة بالصفحة.')
            else:
                left, bottom, right, top = self.run['box']
                self.info.setText(f'عرض السطر {round(right - left)} نقطة\n'
                                  f'مقاس الحرف {round(self.run["size"], 1)} خط\n'
                                  f'الخط {self.run["font"] or "غير معروف"}')
        elif self.selection is None:
            self.info.setText('ما فيه تحديد بعد — اسحب مستطيلاً فوق النص القديم.')
        else:
            count = len(self._edits())
            self.info.setText(f'الصندوق: {round(self.selection.width())}×{round(self.selection.height())} نقطة'
                              f' · تعديلات هذي الصفحة: {count}')
        ready = bool(self._text()) and (self.run is not None if direct
                                        else self.selection is not None)
        self.apply_button.setEnabled(ready)

    def _apply(self):
        if not self._text():
            return
        spec = self.document.plan.specs[self.page]
        if spec.rotation % 360:
            QMessageBox.warning(self, 'تعديل النص',
                                'هذي الصفحة مدوّرة — رجّع دورانها أولاً، بعدين عدّل نصها.')
            return
        if self.mode.value() == 'line':
            if self.run is None:
                return
            try:
                info = self.document.inplace_edit(self.page, self.run['box'],
                                                  self._text(),
                                                  fit=self.fit.isChecked())
            except Exception as error:
                QMessageBox.warning(self, 'تعديل مباشر', str(error))
                return
            self.text.clear()
            self.run = None
            self.canvas.clear_selection()
            self.current.setText('—')
            self.edited.emit()
            self._render_page()
            note = 'انكتب بنفس الخط المدمج' if info.get('embedded') else \
                   f'انكتب بخط {info.get("font")} (الخط المدمج ناقص)'
            if info.get('overflow'):
                note += ' — البديل أطول من السطر'
            self.info.setText(note)
            return

        if self.selection is None:
            return
        self.document.plan.snapshot('تعديل نص')
        edit = text_edit.make_edit(self.selection.x(), self.selection.y(),
                                   self.selection.width(), self.selection.height(),
                                   self._text(), size=self.size.value(),
                                   align=self.align.value() or 'right')
        spec.edits.append(edit)
        self.text.clear()
        self.selection = None
        self.canvas.clear_selection()
        self.edited.emit()
        self._render_page()

    def _undo(self):
        if self._edits():
            self.document.plan.snapshot('تراجع عن تعديل نص')
            self._edits().pop()
            self.edited.emit()
            self._render_page()
        elif self.document.can_undo_inplace():
            self.document.undo_inplace()
            self.edited.emit()
            self._render_page()
        elif self.document.plan.undo():
            self.edited.emit()
            self._render_page()
