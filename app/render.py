# -*- coding: utf-8 -*-
"""خيط رسم الصفحات والمصغّرات: الواجهة ما تتجمّد أثناء التمرير أو التقريب.

كل خيط يفتح نسخته من الملف، فما بينهم قفل مشترك. الطلبات القديمة تنلغى إذا
وصل طلب أحدث — هذا اللي يخلي التمرير السريع ما يكوّم شغل ورا المستخدم.
"""
import threading
from collections import deque

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from .doc import PdfDocument


class RenderService(QThread):
    page_ready = Signal(str, QImage)     # (مفتاح الطلب, الصورة)
    thumb_ready = Signal(int, QImage)    # (رقم الصفحة, الصورة)
    failed = Signal(str)

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path
        self._lock = threading.Condition()
        self._pages = {}                 # رقم الصفحة -> (مفتاح, scale)
        self._thumbs = deque()           # [(رقم الصفحة, العرض)]
        self._thumb_wanted = set()
        self._specs = []
        self._stopping = False
        self._reopen = True
        self._document = None

    # ------------------------------------------------------------ الواجهة
    def set_plan(self, specs):
        """الخطة تغيّرت (ترتيب/دوران/حذف): الخيط يفتحها من جديد."""
        with self._lock:
            self._specs = [spec.copy() for spec in specs]
            self._pages.clear()
            self._thumbs.clear()
            self._thumb_wanted.clear()
            self._reopen = True
            self._lock.notify_all()

    def request_page(self, key, index, scale):
        with self._lock:
            self._pages[index] = (key, max(0.05, min(4.0, scale)))
            # ما نكوّم أكثر من 12 صفحة: الأبعد عن الشاشة ما يستاهل نرسمه
            while len(self._pages) > 12:
                self._pages.pop(next(iter(self._pages)))
            self._lock.notify_all()

    def request_thumbs(self, indices, width):
        with self._lock:
            wanted = set(indices)
            if wanted == self._thumb_wanted:
                return
            self._thumb_wanted = wanted
            self._thumbs = deque((index, width) for index in sorted(wanted))
            self._lock.notify_all()

    def stop(self):
        with self._lock:
            self._stopping = True
            self._lock.notify_all()
        self.wait(3000)

    # -------------------------------------------------------------- التشغيل
    def _open(self):
        if self._document is not None:
            self._document.close()
        self._document = PdfDocument(self.path)
        if self._specs:
            self._document.plan.specs = [spec.copy() for spec in self._specs]

    def run(self):
        while True:
            with self._lock:
                while not self._stopping and not self._pages and not self._thumbs:
                    self._lock.wait(0.5)
                if self._stopping:
                    break
                reopen = self._reopen
                self._reopen = False
                page_request = None
                if self._pages:
                    index = next(iter(self._pages))
                    key, scale = self._pages.pop(index)
                    page_request = (key, index, scale)
                thumb = None
                if page_request is None and self._thumbs:
                    thumb = self._thumbs.popleft()
                specs = [spec.copy() for spec in self._specs]
            try:
                if reopen or self._document is None:
                    self._open()
                elif specs:
                    self._document.plan.specs = specs
            except Exception as error:
                self.failed.emit(f'ما قدرنا نفتح الملف للرسم: {error}')
                return
            if page_request is not None:
                key, index, scale = page_request
                if 0 <= index < len(self._document.plan.specs):
                    try:
                        image = self._document.render(index, scale=scale)
                    except Exception:
                        continue
                    self.page_ready.emit(key, image)
            elif thumb is not None:
                index, width = thumb
                with self._lock:
                    still_wanted = index in self._thumb_wanted
                if not still_wanted:
                    continue
                if 0 <= index < len(self._document.plan.specs):
                    try:
                        width_pt = self._document.size(index)[0]
                        image = self._document.render(index, scale=width / max(1.0, width_pt))
                    except Exception:
                        continue
                    self.thumb_ready.emit(index, image)
        if self._document is not None:
            self._document.close()
            self._document = None
