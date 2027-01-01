# -*- coding: utf-8 -*-
"""أيقونات مرسومة بالـQPainter، فالبرنامج ما يشيل ملفات صور للأزرار."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _pen(color, width=1.7):
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _doc(p, r):
    p.drawRoundedRect(QRectF(r.x() + 4, r.y() + 1.5, r.width() - 8, r.height() - 3), 2, 2)
    for i in range(3):
        y = r.y() + 6 + i * 4
        p.drawLine(QPointF(r.x() + 7, y), QPointF(r.right() - 7, y))


def _print(p, r):
    p.drawRoundedRect(QRectF(r.x() + 2.5, r.y() + 6.5, r.width() - 5, r.height() - 11), 2, 2)
    p.drawRect(QRectF(r.x() + 6, r.y() + 2.5, r.width() - 12, 4.5))
    p.drawRect(QRectF(r.x() + 6, r.bottom() - 6, r.width() - 12, 4))


def _search(p, r):
    p.drawEllipse(QRectF(r.x() + 2.5, r.y() + 2.5, r.width() - 9, r.height() - 9))
    p.drawLine(QPointF(r.center().x() + 3.4, r.center().y() + 3.4),
               QPointF(r.right() - 2.5, r.bottom() - 2.5))


def _plus(p, r):
    p.drawLine(QPointF(r.center().x(), r.y() + 3), QPointF(r.center().x(), r.bottom() - 3))
    p.drawLine(QPointF(r.x() + 3, r.center().y()), QPointF(r.right() - 3, r.center().y()))


def _minus(p, r):
    p.drawLine(QPointF(r.x() + 3, r.center().y()), QPointF(r.right() - 3, r.center().y()))


def _thumbs(p, r):
    p.drawRect(QRectF(r.x() + 2, r.y() + 2, r.width() * 0.30, r.height() * 0.34))
    p.drawRect(QRectF(r.right() - 2 - r.width() * 0.30, r.y() + 2, r.width() * 0.30, r.height() * 0.34))
    p.drawRect(QRectF(r.x() + 2, r.bottom() - 2 - r.height() * 0.34, r.width() * 0.30, r.height() * 0.34))
    p.drawRect(QRectF(r.right() - 2 - r.width() * 0.30, r.bottom() - 2 - r.height() * 0.34,
                      r.width() * 0.30, r.height() * 0.34))


def _fit(p, r):
    for x1, y1, x2, y2 in (
            (r.x() + 2, r.y() + 7, r.x() + 2, r.y() + 2), (r.x() + 2, r.y() + 2, r.x() + 7, r.y() + 2),
            (r.right() - 7, r.y() + 2, r.right() - 2, r.y() + 2), (r.right() - 2, r.y() + 2, r.right() - 2, r.y() + 7),
            (r.x() + 2, r.bottom() - 7, r.x() + 2, r.bottom() - 2), (r.x() + 2, r.bottom() - 2, r.x() + 7, r.bottom() - 2),
            (r.right() - 7, r.bottom() - 2, r.right() - 2, r.bottom() - 2), (r.right() - 2, r.bottom() - 2, r.right() - 2, r.bottom() - 7)):
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _open(p, r):
    p.drawPolyline([QPointF(r.x() + 2, r.bottom() - 3), QPointF(r.x() + 2, r.y() + 5),
                    QPointF(r.x() + 7, r.y() + 5), QPointF(r.x() + 9, r.y() + 8),
                    QPointF(r.right() - 3, r.y() + 8)])
    p.drawPolyline([QPointF(r.x() + 3, r.bottom() - 3), QPointF(r.x() + 6, r.center().y() + 1),
                    QPointF(r.right() - 2, r.center().y() + 1), QPointF(r.right() - 5, r.bottom() - 3)])


def _merge(p, r):
    p.drawLine(QPointF(r.x() + 3, r.y() + 3), QPointF(r.center().x(), r.center().y()))
    p.drawLine(QPointF(r.x() + 3, r.bottom() - 3), QPointF(r.center().x(), r.center().y()))
    p.drawLine(QPointF(r.center().x(), r.center().y()), QPointF(r.right() - 3, r.center().y()))
    p.drawLine(QPointF(r.right() - 7, r.center().y() - 3.5), QPointF(r.right() - 3, r.center().y()))
    p.drawLine(QPointF(r.right() - 7, r.center().y() + 3.5), QPointF(r.right() - 3, r.center().y()))


def _gear(p, r):
    p.drawEllipse(QRectF(r.center().x() - 3.2, r.center().y() - 3.2, 6.4, 6.4))
    for i in range(8):
        import math
        angle = i * math.pi / 4
        x1 = r.center().x() + 6 * math.cos(angle)
        y1 = r.center().y() + 6 * math.sin(angle)
        x2 = r.center().x() + 8.2 * math.cos(angle)
        y2 = r.center().y() + 8.2 * math.sin(angle)
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _chevron(p, r, flip=False):
    sign = 1 if not flip else -1
    p.drawPolyline([QPointF(r.center().x() - 2.5 * sign, r.y() + 4),
                    QPointF(r.center().x() + 2.5 * sign, r.center().y()),
                    QPointF(r.center().x() - 2.5 * sign, r.bottom() - 4)])


def _edit(p, r):
    p.drawLine(QPointF(r.x() + 4, r.bottom() - 4), QPointF(r.x() + 4.5, r.bottom() - 7.5))
    p.drawLine(QPointF(r.x() + 4.5, r.bottom() - 7.5), QPointF(r.right() - 5, r.y() + 5))
    p.drawLine(QPointF(r.right() - 5, r.y() + 5), QPointF(r.right() - 2.5, r.y() + 7.5))
    p.drawLine(QPointF(r.right() - 2.5, r.y() + 7.5), QPointF(r.x() + 7, r.bottom() - 5))


def _rotate(p, r):
    path = QPainterPath()
    path.arcMoveTo(QRectF(r.x() + 3, r.y() + 3, r.width() - 6, r.height() - 6), 40)
    path.arcTo(QRectF(r.x() + 3, r.y() + 3, r.width() - 6, r.height() - 6), 40, 280)
    p.drawPath(path)
    p.drawLine(QPointF(r.x() + 3.6, r.y() + 8), QPointF(r.x() + 3.6, r.y() + 4))
    p.drawLine(QPointF(r.x() + 3.6, r.y() + 4), QPointF(r.x() + 7.6, r.y() + 4))


def _trash(p, r):
    p.drawLine(QPointF(r.x() + 4, r.y() + 5), QPointF(r.right() - 4, r.y() + 5))
    p.drawLine(QPointF(r.center().x() - 2, r.y() + 2.5), QPointF(r.center().x() + 2, r.y() + 2.5))
    p.drawPolyline([QPointF(r.x() + 5, r.y() + 5), QPointF(r.x() + 6, r.bottom() - 2),
                    QPointF(r.right() - 6, r.bottom() - 2), QPointF(r.right() - 5, r.y() + 5)])


def _blank(p, r):
    p.drawRect(QRectF(r.x() + 4, r.y() + 2, r.width() - 8, r.height() - 4))
    p.drawLine(QPointF(r.center().x(), r.center().y() - 2.5), QPointF(r.center().x(), r.center().y() + 2.5))
    p.drawLine(QPointF(r.center().x() - 2.5, r.center().y()), QPointF(r.center().x() + 2.5, r.center().y()))


def _save(p, r):
    p.drawPolyline([QPointF(r.x() + 3, r.y() + 3), QPointF(r.right() - 5, r.y() + 3),
                    QPointF(r.right() - 3, r.y() + 6), QPointF(r.right() - 3, r.bottom() - 3),
                    QPointF(r.x() + 3, r.bottom() - 3), QPointF(r.x() + 3, r.y() + 3)])
    p.drawRect(QRectF(r.x() + 6, r.y() + 3, r.width() - 13, 4.5))


def _back(p, r):
    p.drawLine(QPointF(r.right() - 4, r.y() + 3), QPointF(r.right() - 4, r.bottom() - 3))
    p.drawPolyline([QPointF(r.x() + 9, r.y() + 5), QPointF(r.x() + 5, r.center().y()),
                    QPointF(r.x() + 9, r.bottom() - 5)])


def _image(p, r):
    p.drawRoundedRect(QRectF(r.x() + 2.5, r.y() + 3.5, r.width() - 5, r.height() - 7), 2, 2)
    p.drawEllipse(QRectF(r.x() + 6, r.y() + 6.5, 3, 3))
    p.drawPolyline([QPointF(r.x() + 4, r.bottom() - 5), QPointF(r.center().x() + 1, r.center().y() + 1),
                    QPointF(r.right() - 4, r.bottom() - 5)])


def _doc_add(p, r):
    p.drawRoundedRect(QRectF(r.x() + 3, r.y() + 2, r.width() - 9, r.height() - 4), 2, 2)
    p.drawLine(QPointF(r.right() - 7, r.bottom() - 4), QPointF(r.right() - 1, r.bottom() - 4))
    p.drawLine(QPointF(r.right() - 4, r.bottom() - 7), QPointF(r.right() - 4, r.bottom() - 1))


def _cart(p, r):
    p.drawPolyline([QPointF(r.x() + 2.5, r.y() + 3.5), QPointF(r.x() + 5.5, r.y() + 3.5),
                    QPointF(r.x() + 7.5, r.bottom() - 6), QPointF(r.right() - 4, r.bottom() - 6)])
    p.drawLine(QPointF(r.x() + 6.2, r.y() + 7.5), QPointF(r.right() - 3, r.y() + 7.5))
    p.drawEllipse(QPointF(r.right() - 7.5, r.bottom() - 3.5), 1.5, 1.5)
    p.drawEllipse(QPointF(r.right() - 3.5, r.bottom() - 3.5), 1.5, 1.5)


def _clock(p, r):
    p.drawEllipse(QRectF(r.x() + 2, r.y() + 2, r.width() - 4, r.height() - 4))
    p.drawLine(QPointF(r.center().x(), r.center().y()),
               QPointF(r.center().x(), r.y() + 6))
    p.drawLine(QPointF(r.center().x(), r.center().y()),
               QPointF(r.right() - 6, r.center().y()))


def _doc_image(p, r):
    """صفحة PDF وفيها صورة صغيرة: «صور إلى PDF»."""
    p.drawRoundedRect(QRectF(r.x() + 2.5, r.y() + 2, r.width() - 5, r.height() - 4), 2, 2)
    inner = QRectF(r.x() + 6, r.center().y() - 2, r.width() - 12, r.height() * 0.30)
    p.drawRect(inner)
    p.drawEllipse(QRectF(inner.x() + 2, inner.y() + 2, 2.6, 2.6))
    p.drawPolyline([QPointF(inner.x() + 1, inner.bottom() - 1.5),
                    QPointF(inner.center().x(), inner.center().y() + 1),
                    QPointF(inner.right() - 1, inner.bottom() - 1.5)])


def _word(p, r):
    p.drawRoundedRect(QRectF(r.x() + 2.5, r.y() + 2, r.width() - 5, r.height() - 4), 2, 2)
    mid = r.center().y()
    p.drawLine(QPointF(r.x() + 6, mid - 3), QPointF(r.x() + 8, mid + 4))
    p.drawLine(QPointF(r.x() + 8, mid + 4), QPointF(r.center().x(), mid - 3))
    p.drawLine(QPointF(r.center().x(), mid - 3), QPointF(r.center().x() + 2, mid + 4))
    p.drawLine(QPointF(r.center().x() + 2, mid + 4), QPointF(r.right() - 6, mid - 3))


def _shield(p, r):
    path = QPainterPath()
    path.moveTo(r.center().x(), r.y() + 2)
    path.lineTo(r.right() - 3, r.y() + 5)
    path.lineTo(r.right() - 3, r.center().y() + 3)
    path.cubicTo(r.right() - 3, r.bottom() - 3, r.center().x(), r.bottom() - 1,
                 r.center().x(), r.bottom() - 1)
    path.cubicTo(r.center().x(), r.bottom() - 1, r.x() + 3, r.bottom() - 3,
                 r.x() + 3, r.center().y() + 3)
    path.lineTo(r.x() + 3, r.y() + 5)
    path.closeSubpath()
    p.drawPath(path)


def _cross(p, r):
    p.drawLine(QPointF(r.x() + 3.5, r.y() + 3.5), QPointF(r.right() - 3.5, r.bottom() - 3.5))
    p.drawLine(QPointF(r.right() - 3.5, r.y() + 3.5), QPointF(r.x() + 3.5, r.bottom() - 3.5))


DRAWERS = {
    'close': _cross,
    'image': _image, 'doc_add': _doc_add, 'word': _word, 'shield': _shield,
    'doc_image': _doc_image, 'cart': _cart, 'clock': _clock,
    'doc': _doc, 'print': _print, 'search': _search, 'plus': _plus, 'minus': _minus,
    'thumbs': _thumbs, 'fit': _fit, 'open': _open, 'merge': _merge, 'gear': _gear,
    'next': lambda p, r: _chevron(p, r), 'prev': lambda p, r: _chevron(p, r, True),
    'edit': _edit, 'rotate': _rotate, 'trash': _trash, 'blank': _blank, 'save': _save,
    'back': _back,
}


def _screen_ratio():
    """نسبة بكسلات الشاشة: نرسم الأيقونة بدقة أعلى من المطلوب حتى تبقى حادة."""
    try:
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        screen = app.primaryScreen() if app is not None else None
        if screen is not None:
            return max(2.0, float(screen.devicePixelRatio()))
    except Exception:
        pass
    return 2.0


def pixmap(name, size=20, color='#F1E1C8', ratio=None):
    drawer = DRAWERS.get(name)
    if drawer is None:
        return QPixmap()
    ratio = _screen_ratio() if ratio is None else ratio
    box = int(size * ratio)
    canvas = QPixmap(box, box)
    canvas.setDevicePixelRatio(ratio)
    canvas.fill(Qt.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(_pen(color))
    drawer(painter, QRectF(0, 0, size, size))
    painter.end()
    return canvas


def icon(name, size=20, color='#F1E1C8', ratio=None):
    return QIcon(pixmap(name, size, color, ratio))
