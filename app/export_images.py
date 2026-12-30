# -*- coding: utf-8 -*-
"""تصدير صفحات الملف صوراً: PNG أو JPG، بدقة يختارها، وبنفس نطاق الصفحات."""
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

FORMATS = [('PNG', 'png', 'PNG — أفضل جودة للنص'), ('JPG', 'jpg', 'JPG — أصغر حجماً')]

DPIS = [(150, '150 — سريع وصغير'), (200, '200'), (300, '300 — للطباعة'), (600, '600 — كبير جداً')]


class ExportError(Exception):
    """رسالة عربية للمستخدم."""


def safe_name(text):
    """اسم ملف آمن على ويندوز."""
    cleaned = ''.join('_' if char in '\\/:*?"<>|' else char for char in str(text)).strip()
    return cleaned or 'صفحة'


def target_folder(document_path, chosen=''):
    if chosen:
        return Path(chosen)
    source = Path(document_path)
    return source.with_name(f'{source.stem} — صور')


def page_file(folder, stem, index, extension, width=None):
    number = str(index + 1).rjust(max(3, width or 3), '0')
    return Path(folder) / f'{safe_name(stem)} - صفحة {number}.{extension}'


class ExportWorker(QThread):
    """يرسم الصفحات ويحفظها صوراً في الخلفية."""

    progress = Signal(int, int)          # (خلص, المجموع)
    failed = Signal(str)
    done = Signal(int, str)              # (عدد الصور, المجلد)

    def __init__(self, document, pages, folder, stem, extension, dpi, quality=92, parent=None):
        super().__init__(parent)
        self.document = document
        self.pages = list(pages)
        self.folder = Path(folder)
        self.stem = stem
        self.extension = extension
        self.dpi = max(50, int(dpi))
        self.quality = int(quality)
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    def run(self):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            self.failed.emit(f'ما قدرنا ننشئ المجلد: {error}')
            return
        scale = self.dpi / 72.0
        written = 0
        total = len(self.pages)
        width = len(str(max(self.pages) + 1)) if self.pages else 3
        for position, index in enumerate(self.pages):
            if self.cancelled:
                self.done.emit(written, str(self.folder))
                return
            try:
                image = self.document.render(index, scale=scale)
            except Exception as error:
                self.failed.emit(f'ما قدرنا نرسم الصفحة {index + 1}: {error}')
                return
            path = page_file(self.folder, self.stem, index, self.extension, width)
            saved = image.save(str(path), self.extension.upper(), self.quality)
            if not saved:
                self.failed.emit(f'ما قدرنا نحفظ {path.name}')
                return
            written += 1
            self.progress.emit(position + 1, total)
        self.done.emit(written, str(self.folder))


def export_sync(document, pages, folder, stem, extension, dpi, quality=92):
    """نسخة متزامنة للاختبارات."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    scale = dpi / 72.0
    written = 0
    width = len(str(max(pages) + 1)) if pages else 3
    for index in pages:
        image = document.render(index, scale=scale)
        if image.save(str(page_file(folder, stem, index, extension, width)),
                      extension.upper(), quality):
            written += 1
    return written
