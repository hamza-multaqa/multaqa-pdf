# -*- coding: utf-8 -*-
"""مساحة عرض الصفحات: تمرير متصل، تقريب، ملء العرض، وتظليل نتائج البحث."""
import time
from collections import OrderedDict

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QAbstractScrollArea, QFrame

from .. import theme

GAP = theme.PAGE_MARGIN      # الفراغ بين الصفحات
MARGIN = theme.PAGE_MARGIN   # هامش حول الصفحة
CACHE_PAGES = 6   # كم صفحة مرسومة نحتفظ بيها


class PageView(QAbstractScrollArea):
    """عرض عمودي متصل للصفحات، يرسم الصفحات الظاهرة فقط."""

    page_changed = Signal(int)
    resized = Signal()
    zoom_changed = Signal(float)
    request_page = Signal(str, int, float)   # (مفتاح, صفحة, scale)
    request_thumbs = Signal(list, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('PageArea')
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.document = None
        self.zoom = 1.0
        self.fit_mode = 'page'       # width | page | none
        self.current = 0
        self._cache = OrderedDict()  # صفحة -> (zoom, QImage)
        self._pending = {}           # مفتاح الطلب -> وقت الإرسال
        self._highlights = {}        # صفحة -> [(rect بالنقاط), ...]
        self._active_hit = None      # (صفحة, ترتيب) النتيجة الحالية
        self._space = False
        self._drag = None
        self._device_ratio = 1.0
        self.viewport().setAutoFillBackground(False)
        self.viewport().setMouseTracking(True)
        self.verticalScrollBar().valueChanged.connect(self._on_scrolled)

    # ------------------------------------------------------------- الأساس
    def set_document(self, document):
        self.document = document
        self._cache.clear()
        self._pending.clear()
        self._highlights.clear()
        self._active_hit = None
        self.current = 0
        if document is not None:
            self.fit_page()
        else:
            self.viewport().update()

    def set_highlights(self, highlights, active=None):
        self._highlights = highlights or {}
        self._active_hit = active
        self.viewport().update()

    def set_active_hit(self, page, order):
        self._active_hit = (page, order) if page is not None else None
        self.viewport().update()

    def invalidate(self):
        """يتجاهل الصور المحفوظة ويعيد رسم الصفحات (بعد تعديل نص مثلاً)."""
        self._cache.clear()
        self.viewport().update()

    def page_image(self, index):
        entry = self._cache.get(index)
        if entry is None:
            return None
        zoom_used, image = entry
        if abs(zoom_used - self.zoom) > 0.001:
            return None
        self._cache.move_to_end(index)
        return image

    def accept_page(self, key, image):
        """الخيط خلّص رسم صفحة: نخزنها إذا كانت لا تزال مطلوبة بنفس التقريب."""
        try:
            index_text, zoom_text = key.split('|')
            index = int(index_text)
            zoom_used = float(zoom_text)
        except ValueError:
            return
        self._pending.pop(key, None)
        if self.document is None or abs(zoom_used - self.zoom) > 0.001:
            return
        self._cache[index] = (zoom_used, image)
        self._cache.move_to_end(index)
        while len(self._cache) > CACHE_PAGES:
            self._cache.popitem(last=False)
        self.viewport().update()

    # -------------------------------------------------------------- المقاسات
    def _page_size(self, index):
        if self.document is None:
            return QSize(595, 842)
        width, height = self.document.size(index)
        return QSize(int(round(width * self.zoom)), int(round(height * self.zoom)))

    def _layout(self):
        """مواضع الصفحات داخل مساحة العرض (y بالبكسل من أعلى المستند)."""
        rects = []
        y = MARGIN
        width = self.viewport().width()
        for index in range(len(self.document.plan.specs) if self.document else 0):
            size = self._page_size(index)
            x = max(MARGIN, int((width - size.width()) / 2))
            rects.append(QRect(x, y, size.width(), size.height()))
            y += size.height() + GAP
        return rects, y

    def _content_height(self):
        if self.document is None:
            return 0
        rects, total = self._layout()
        return total if rects else 0

    def _update_scrollbars(self):
        if self.document is None:
            self.verticalScrollBar().setRange(0, 0)
            self.horizontalScrollBar().setRange(0, 0)
            return
        rects, total = self._layout()
        viewport = self.viewport().size()
        self.verticalScrollBar().setPageStep(viewport.height())
        self.verticalScrollBar().setRange(0, max(0, total - viewport.height() + MARGIN))
        widest = max((rect.width() for rect in rects), default=0) + MARGIN * 2
        self.horizontalScrollBar().setPageStep(viewport.width())
        self.horizontalScrollBar().setRange(0, max(0, widest - viewport.width()))

    # ----------------------------------------------------------------- التقريب
    def fit_width(self):
        if self.document is None:
            return
        width_pt = max(self.document.size(index)[0] for index in range(min(3, len(self.document.plan.specs))))
        available = max(120, self.viewport().width() - MARGIN * 2)
        self._set_zoom(available / max(1.0, width_pt), 'width')

    def fit_page(self):
        if self.document is None:
            return
        width_pt, height_pt = self.document.size(self.current)
        available_w = max(120, self.viewport().width() - MARGIN * 2)
        available_h = max(120, self.viewport().height() - MARGIN * 2)
        self._set_zoom(min(available_w / max(1.0, width_pt), available_h / max(1.0, height_pt)), 'page')

    def actual_size(self):
        self._set_zoom(1.0, 'none')

    def set_zoom(self, zoom):
        self._set_zoom(zoom, 'none')

    def _set_zoom(self, zoom, mode=None):
        zoom = max(0.15, min(6.0, zoom))
        if mode is not None:
            self.fit_mode = mode
        if abs(zoom - self.zoom) < 0.0005 and mode is None:
            return
        self.zoom = zoom
        self._cache.clear()
        self._pending.clear()
        self._update_scrollbars()
        self.zoom_changed.emit(self.zoom)
        self.viewport().update()

    def zoom_at(self, position, factor):
        """تقريب حول مؤشر الماوس: النقطة اللي تحت المؤشر تبقى تحته."""
        if self.document is None:
            return
        rects, _ = self._layout()
        if not rects:
            return
        old_zoom = self.zoom
        anchor_y = self.verticalScrollBar().value() + position.y()
        anchor_x = self.horizontalScrollBar().value() + position.x()
        page_index = self.page_at(position)
        new_zoom = max(0.15, min(6.0, old_zoom * factor))
        if abs(new_zoom - old_zoom) < 0.0005:
            return
        self.zoom = new_zoom
        self.fit_mode = 'none'
        self._cache.clear()
        self._pending.clear()
        self._update_scrollbars()
        rects, _ = self._layout()
        if 0 <= page_index < len(rects):
            page_rect = rects[page_index]
            self.verticalScrollBar().setValue(
                int(page_rect.y() + (anchor_y - rects[page_index].y()) * new_zoom / old_zoom - position.y()))
            self.horizontalScrollBar().setValue(
                int(max(0, page_rect.x() + (anchor_x - page_rect.x()) * new_zoom / old_zoom - position.x())))
        self.zoom_changed.emit(self.zoom)
        self.viewport().update()

    # ---------------------------------------------------------------- التنقل
    def page_at(self, position):
        rects, _ = self._layout()
        if not rects:
            return 0
        offset = self.verticalScrollBar().value() + position.y()
        for index, rect in enumerate(rects):
            if rect.top() <= offset <= rect.bottom():
                return index
        return max(0, min(len(rects) - 1, len(rects) - 1 if offset > rects[-1].bottom() else 0))

    def goto_page(self, index, keep_scroll=False):
        if self.document is None:
            return
        index = max(0, min(len(self.document.plan.specs) - 1, index))
        rects, _ = self._layout()
        if not rects:
            return
        if not keep_scroll:
            self.verticalScrollBar().setValue(max(0, rects[index].y() - MARGIN // 2))
        if index != self.current:
            self.current = index
            self.page_changed.emit(index)
        self.viewport().update()

    def step_page(self, delta):
        self.goto_page(self.current + delta)

    # ---------------------------------------------------------------- الرسم
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resized.emit()
        if self.document is None:
            return
        if self.fit_mode == 'width':
            self.fit_width()
        elif self.fit_mode == 'page':
            self.fit_page()
        else:
            self._update_scrollbars()

    def _on_scrolled(self):
        if self.document is None:
            return
        rects, _ = self._layout()
        offset = self.verticalScrollBar().value() + 60
        for index, rect in enumerate(rects):
            if rect.bottom() >= offset:
                if index != self.current:
                    self.current = index
                    self.page_changed.emit(index)
                break
        self.viewport().update()

    def paintEvent(self, event):
        painter = QPainter(self.viewport())
        painter.fillRect(self.viewport().rect(), QColor(theme.BG))
        if self.document is None:
            return
        rects, _ = self._layout()
        if not rects:
            return
        scroll_y = self.verticalScrollBar().value()
        scroll_x = self.horizontalScrollBar().value()
        visible = self.viewport().rect()
        ratio = self._device_ratio
        for index, rect in enumerate(rects):
            screen = QRect(rect.x() - scroll_x, rect.y() - scroll_y, rect.width(), rect.height())
            if not screen.intersects(visible.adjusted(0, -400, 0, 400)):
                continue
            # ظل خفيف تحت الصفحة
            painter.fillRect(screen.adjusted(3, 4, 3, 6), QColor(0, 0, 0, 90))
            image = self.page_image(index)
            if image is None:
                painter.fillRect(screen, QColor('#F7F4EF'))
                painter.setPen(QColor(theme.DIM))
                painter.drawText(screen, Qt.AlignCenter, '…')
                key = f'{index}|{self.zoom:.4f}'
                sent = self._pending.get(key)
                if sent is None or time.time() - sent > 1.2:
                    self._pending[key] = time.time()
                    self.request_page.emit(key, index, self.zoom * ratio)
            else:
                painter.drawImage(screen, image)
            painter.setPen(QPen(QColor(0, 0, 0, 70)))
            painter.drawRect(screen)
            # تظليل نتائج البحث
            hits = self._highlights.get(index)
            if hits:
                self._paint_hits(painter, screen, index, hits)
        # رقم الصفحة الحالية كعلامة صغيرة
        painter.setPen(QColor(theme.DIM))
        font = QFont(theme.FONT_NUM)
        font.setPointSizeF(9)
        painter.setFont(font)
        painter.drawText(QRect(visible.width() - 70, 6, 60, 18),
                         Qt.AlignRight | Qt.AlignVCenter, f'{self.current + 1}')

    def _paint_hits(self, painter, screen, index, hits):
        width_pt, height_pt = self.document.size(index)
        scale_x = screen.width() / max(1.0, width_pt)
        scale_y = screen.height() / max(1.0, height_pt)
        for order, hit in enumerate(hits):
            active = self._active_hit == (index, order)
            for box in hit:
                placed = self.document.display_box(index, box)
                if placed is None:
                    continue
                rect = QRectF(screen.x() + placed.x() * scale_x, screen.y() + placed.y() * scale_y,
                              max(2.0, placed.width() * scale_x), max(2.0, placed.height() * scale_y))
                color = QColor(243, 193, 94, 190 if active else 80)
                painter.fillRect(rect, color)
                if active:
                    painter.setPen(QPen(QColor(theme.ACCENT_HOT), 1.6))
                    painter.drawRect(rect)

    # ---------------------------------------------------------------- الأحداث
    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            delta = event.angleDelta().y()
            self.zoom_at(event.position().toPoint(), 1.0015 ** delta)
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space:
            self._space = True
            self.viewport().setCursor(Qt.OpenHandCursor)
        elif event.key() in (Qt.Key_PageDown, Qt.Key_Right, Qt.Key_Down):
            self.step_page(1)
        elif event.key() in (Qt.Key_PageUp, Qt.Key_Left, Qt.Key_Up):
            self.step_page(-1)
        elif event.key() == Qt.Key_Home:
            self.goto_page(0)
        elif event.key() == Qt.Key_End:
            self.goto_page(len(self.document.plan.specs) - 1 if self.document else 0)
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Space:
            self._space = False
            self.viewport().setCursor(Qt.ArrowCursor)
        super().keyReleaseEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MiddleButton or (self._space and event.button() == Qt.LeftButton):
            self._drag = (event.position().toPoint(),
                          self.horizontalScrollBar().value(), self.verticalScrollBar().value())
            self.viewport().setCursor(Qt.ClosedHandCursor)
            return
        self.goto_page(self.page_at(event.position().toPoint()), keep_scroll=True)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag is not None:
            start, start_x, start_y = self._drag
            now = event.position().toPoint()
            self.horizontalScrollBar().setValue(start_x - (now.x() - start.x()))
            self.verticalScrollBar().setValue(start_y - (now.y() - start.y()))
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._drag is not None:
            self._drag = None
            self.viewport().setCursor(Qt.OpenHandCursor if self._space else Qt.ArrowCursor)
            return
        super().mouseReleaseEvent(event)
