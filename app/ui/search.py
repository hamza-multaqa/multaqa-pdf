# -*- coding: utf-8 -*-
"""بحث داخل المستند في الخيط الخلفي، مع إمكانية الإلغاء."""
from PySide6.QtCore import QThread, Signal

from ..doc import PdfDocument


class SearchWorker(QThread):
    progress = Signal(int, int)
    found = Signal(object)      # [(صفحة, [مستطيلات]), ...]
    failed = Signal(str)

    def __init__(self, path, specs, needle, parent=None):
        super().__init__(parent)
        self.path = path
        self.specs = [spec.copy() for spec in specs]
        self.needle = needle
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    def run(self):
        document = None
        try:
            document = PdfDocument(self.path)
            document.plan.specs = [spec.copy() for spec in self.specs]
            results = document.search_all(self.needle,
                                           progress=lambda done, total: self.progress.emit(done, total),
                                           cancelled=lambda: self.cancelled)
            if not self.cancelled:
                self.found.emit(results)
        except Exception as error:
            if not self.cancelled:
                self.failed.emit(f'البحث وقف: {error}')
        finally:
            if document is not None:
                document.close()
