# -*- coding: utf-8 -*-
"""صور ← PDF: يجمع صوراً في ملف PDF واحد بترتيبها ودورانها.

الصفحة إما بمقاس الصورة نفسها، أو A4 والصورة تتوسّطها.
"""
from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, QSizeF, Qt
from PySide6.QtGui import QImage, QPageLayout, QPageSize, QPainter, QPdfWriter, QTransform

IMAGE_FILTER = 'الصور (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp)'

PAGE_MODES = [('image', 'بمقاس الصورة'), ('a4', 'A4 مع هوامش')]


class ImagesToPdfError(Exception):
    """رسالة عربية للمستخدم."""


def load_image(path):
    image = QImage(str(path))
    if image.isNull():
        raise ImagesToPdfError(f'ما قدرنا نقرأ الصورة: {Path(path).name}')
    return image


def build_pdf(paths, rotations, target, page_mode='image', dpi=150, progress=None):
    """يكتب الصور في PDF. rotations قاموس {index: 90/180/270}."""
    if not paths:
        raise ImagesToPdfError('ما فيه صور.')
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(target))
    writer.setResolution(max(72, int(dpi)))
    painter = None
    try:
        for position, path in enumerate(paths):
            image = load_image(path)
            rotation = int(rotations.get(position, 0) or 0) % 360
            if rotation:
                image = image.transformed(QTransform().rotate(rotation))
            if page_mode == 'a4':
                size = QPageSize(QPageSize.PageSizeId.A4)
                writer.setPageSize(size)
                writer.setPageOrientation(
                    QPageLayout.Orientation.Landscape if image.width() > image.height()
                    else QPageLayout.Orientation.Portrait)
                writer.setPageMargins(QMarginsF(10, 10, 10, 10), QPageLayout.Millimeter)
            else:
                points = QSizeF(image.width() * 72.0 / dpi, image.height() * 72.0 / dpi)
                writer.setPageSize(QPageSize(points, QPageSize.Unit.Point))
                writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
            if painter is None:
                painter = QPainter(writer)
                if not painter.isActive():
                    raise ImagesToPdfError('ما قدرنا نبدأ كتابة ملف PDF.')
            elif position:
                writer.newPage()
            area = writer.pageLayout().paintRectPixels(writer.resolution())
            scale = min(area.width() / image.width(), area.height() / image.height())
            width = image.width() * scale
            height = image.height() * scale
            painter.drawImage(QRectF(area.x() + (area.width() - width) / 2,
                                     area.y() + (area.height() - height) / 2,
                                     width, height), image)
            if progress is not None:
                progress(position + 1, len(paths))
    finally:
        if painter is not None:
            painter.end()
    return target
