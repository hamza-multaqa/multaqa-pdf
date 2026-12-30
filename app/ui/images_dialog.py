# -*- coding: utf-8 -*-
"""نافذة الصور: اتجاهين بمكان واحد — PDF ← صور، وصور ← PDF.

نفس ترتيب نافذة الطباعة: الخيارات على اليسار، والملخص وزر التنفيذ على اليمين.
"""
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QProgressDialog, QPushButton, QStackedWidget,
                               QVBoxLayout)

from .. import export_images, icons, images_to_pdf, printjob, theme
from ..printjob import RangeError
from .widgets import Divider, Segmented, label

class ElidedField(QLabel):
    """حقل يعرض المسار الطويل مختصراً في الوسط، والكامل في التلميح.

    QLineEdit يقصّ النص عند الحافة ويرمي الباقي خارجها؛ هنا نقتطع بأنفسنا
    فيبقى الاسم وامتداد .pdf ظاهرين مهما طال المسار.
    """

    textChanged = Signal()

    def __init__(self, text='', parent=None):
        super().__init__(parent)
        self._full = ''
        self.setObjectName('ElidedField')
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(
            f'QLabel#ElidedField {{ background: {theme.PANEL_2};'
            f' border: 1px solid {theme.EDGE_SOFT}; border-radius: 8px;'
            f' padding: 7px 10px; color: {theme.TEXT}; }}')
        self.setText(text)

    def text(self):
        return self._full

    def setText(self, text):
        self._full = text or ''
        self.setToolTip(self._full)
        self._shorten()
        self.textChanged.emit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._shorten()

    def _shorten(self):
        width = max(20, self.width() - 24)
        QLabel.setText(self, self.fontMetrics().elidedText(self._full, Qt.ElideMiddle, width))


RANGE_OPTIONS = [('all', 'كل الصفحات'), ('current', 'الصفحة الحالية'), ('range', 'نطاق مخصص')]
MODES = [('export', 'تصدير صور'), ('build', 'صور إلى PDF')]


class ImagesDialog(QDialog):
    """اتجاهين: تصدير صفحات الملف صوراً، أو تجميع صور في PDF."""

    exported = Signal(int, str)
    built = Signal(str)

    def __init__(self, document=None, mode='export', current_page=0, last_folder='', parent=None):
        super().__init__(parent)
        self.document = document
        self.current_page = current_page
        self.last_folder = last_folder
        self.worker = None
        self.images = []            # [(مسار, دوران)]
        self.setWindowTitle('الصور')
        self.setObjectName('Root')
        self.setMinimumSize(1000, 660)
        self.setStyleSheet(theme.sheet() + f'QDialog {{ background: {theme.BG}; }}')
        self.setLayoutDirection(Qt.RightToLeft)
        self._build()
        self.mode.set_value(mode if (mode == 'build' or document is not None) else 'export')
        self._mode_changed(self.mode.value())
        self._refresh()

    # ------------------------------------------------------------------ بناء
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 14, 18, 16)
        outer.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(10)
        badge = QLabel()
        badge.setPixmap(icons.pixmap('image', 20, '#0D0A0B'))
        badge.setFixedSize(34, 34)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet('background: #E0A93C; border-radius: 12px;')
        head.addWidget(badge)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label('الصور', 'H1'))
        self.subtitle = label('', 'Meta')
        titles.addWidget(self.subtitle)
        head.addLayout(titles)
        head.addStretch(1)
        close = QPushButton('إغلاق')
        close.setObjectName('Ghost')
        close.clicked.connect(self.reject)
        head.addWidget(close)
        outer.addLayout(head)

        self.mode = Segmented(MODES, 'export')
        self.mode.changed.connect(self._mode_changed)
        outer.addWidget(self.mode)

        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self._summary_panel())
        self.stack = QStackedWidget()
        self.stack.addWidget(self._export_panel())
        self.stack.addWidget(self._build_panel())
        body.addWidget(self.stack, 1)
        outer.addLayout(body, 1)

    # ------------------------------------------------------------ PDF ← صور
    def _export_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(10)

        box.addWidget(label('الصيغة', 'FieldLabel'))
        self.format = Segmented([('PNG', 'PNG'), ('JPG', 'JPG')], 'PNG')
        box.addWidget(self.format)

        box.addWidget(label('الدقة', 'FieldLabel'))
        self.dpi = QComboBox()
        for value, title in export_images.DPIS:
            self.dpi.addItem(title, value)
        self.dpi.setCurrentIndex(2)
        box.addWidget(self.dpi)

        box.addWidget(Divider())
        box.addWidget(label('نطاق الصفحات', 'FieldLabel'))
        self.range_mode = Segmented(RANGE_OPTIONS, 'all')
        box.addWidget(self.range_mode)
        self.range_edit = QLineEdit()
        self.range_edit.setPlaceholderText('مثال: 1-5, 8, 11-')
        self.range_edit.setEnabled(False)
        box.addWidget(self.range_edit)

        box.addWidget(Divider())
        box.addWidget(label('مجلد الحفظ', 'FieldLabel'))
        row = QHBoxLayout()
        row.setSpacing(8)
        default_folder = (str(export_images.target_folder(self.document.path, self.last_folder))
                          if self.document is not None else self.last_folder)
        self.folder = QLineEdit(default_folder)
        row.addWidget(self.folder, 1)
        pick = QPushButton('اختيار…')
        pick.setObjectName('Ghost')
        pick.clicked.connect(self._pick_folder)
        row.addWidget(pick)
        box.addLayout(row)
        box.addWidget(label('أسماء الملفات: اسم الملف - صفحة 001.png', 'Meta'))
        box.addStretch(1)

        self.range_mode.changed.connect(self._range_changed)
        self.range_edit.textChanged.connect(self._refresh)
        self.dpi.currentIndexChanged.connect(self._refresh)
        self.format.changed.connect(self._refresh)
        return panel

    # ------------------------------------------------------------ صور ← PDF
    def _build_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(6)
        for text, slot in (('إضافة صور…', self._add_images), ('حذف', self._remove_images),
                           ('▲ فوق', lambda: self._move(-1)), ('▼ تحت', lambda: self._move(1)),
                           ('تدوير 90°', self._rotate_images)):
            button = QPushButton(text)
            button.setObjectName('Ghost')
            button.clicked.connect(slot)
            row.addWidget(button)
        row.addStretch(1)
        box.addLayout(row)

        self.image_list = QListWidget()
        self.image_list.setObjectName('Images')
        self.image_list.setIconSize(QSize(58, 74))
        self.image_list.setSelectionMode(QListWidget.ExtendedSelection)
        self.image_list.setStyleSheet(
            f'QListWidget#Images {{ background: {theme.PANEL_2}; border: 1px solid {theme.EDGE_SOFT};'
            f' border-radius: 12px; padding: 6px; }}'
            f'QListWidget#Images::item {{ padding: 6px; border-radius: 8px; }}'
            f'QListWidget#Images::item:selected {{ background: rgba(128,20,53,0.35); }}')
        box.addWidget(self.image_list, 1)

        box.addWidget(label('مقاس الصفحة', 'FieldLabel'))
        self.page_mode = QComboBox()
        for key, title in images_to_pdf.PAGE_MODES:
            self.page_mode.addItem(title, key)
        box.addWidget(self.page_mode)

        box.addWidget(label('ملف الحفظ', 'FieldLabel'))
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.target = ElidedField(self._default_target())
        self.target.setMinimumHeight(34)
        row2.addWidget(self.target, 1)
        pick = QPushButton('اختيار…')
        pick.setObjectName('Ghost')
        pick.clicked.connect(self._pick_target)
        row2.addWidget(pick)
        box.addLayout(row2)

        self.page_mode.currentIndexChanged.connect(self._refresh)
        self.target.textChanged.connect(self._refresh)
        return panel

    def _default_target(self):
        if self.document is not None:
            return str(Path(self.document.path).with_name(Path(self.document.path).stem + ' — صور.pdf'))
        folder = self.last_folder or str(Path.home())
        return str(Path(folder) / 'صور.pdf')

    # ---------------------------------------------------------------- الملخص
    def _summary_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        panel.setFixedWidth(320)
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(10)
        self.summary_title = label('ملخص التصدير', 'Section')
        box.addWidget(self.summary_title)

        self.preview = QLabel()
        self.preview.setFixedSize(150, 200)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet(
            f'background: {theme.PANEL_2}; border: 1px solid {theme.EDGE_SOFT}; border-radius: 10px;')
        box.addWidget(self.preview, 0, Qt.AlignHCenter)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(7)
        self.rows = {}
        for row, (key, title) in enumerate([('format', 'الصيغة'), ('dpi', 'الدقة'),
                                            ('pages', 'الصفحات'), ('size', 'الحجم'),
                                            ('page_mode', 'مقاس الصفحة'), ('target', 'ملف الحفظ')]):
            name = label(title, 'FieldLabel')
            value = label('—', 'Num')
            value.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            value.setWordWrap(True)
            grid.addWidget(name, row, 0)
            grid.addWidget(value, row, 1)
            self.rows[key] = (name, value)
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)
        box.addStretch(1)

        self.action_button = QPushButton('تصدير')
        self.action_button.setObjectName('Primary')
        self.action_button.setIcon(icons.icon('save', 18, '#FFF3E6'))
        self.action_button.setIconSize(QSize(18, 18))
        self.action_button.setMinimumHeight(46)
        self.action_button.clicked.connect(self._run)
        box.addWidget(self.action_button)

        cancel = QPushButton('إلغاء')
        cancel.setObjectName('Ghost')
        cancel.setMinimumHeight(38)
        cancel.clicked.connect(self.reject)
        box.addWidget(cancel)
        return panel

    # ------------------------------------------------------------- التبديل
    def _mode_changed(self, mode):
        building = mode == 'build'
        self.stack.setCurrentIndex(1 if building else 0)
        self.summary_title.setText('ملخص التجميع' if building else 'ملخص التصدير')
        self.action_button.setText('إنشاء PDF' if building else 'تصدير')
        for key in ('format', 'dpi', 'pages', 'size'):
            self.rows[key][0].setVisible(not building)
            self.rows[key][1].setVisible(not building)
        for key in ('page_mode', 'target'):
            self.rows[key][0].setVisible(building)
            self.rows[key][1].setVisible(building)
        self.preview.setVisible(not building)
        if self.document is not None:
            self.subtitle.setText(f'{self.document.title()} · {self.document.page_count()} صفحة')
        else:
            self.subtitle.setText('اجمع صورك في ملف PDF')
        self._refresh()

    # ------------------------------------------------------------ الحسابات
    def _range_changed(self, mode):
        self.range_edit.setEnabled(mode == 'range')
        if mode == 'range' and not self.range_edit.text() and self.document is not None:
            self.range_edit.setText(f'1-{min(10, self.document.page_count())}')
            self.range_edit.setFocus()
        self._refresh()

    def _selected_pages(self):
        if self.document is None:
            return []
        try:
            return printjob.select_pages(self.document.page_count(),
                                         self.range_mode.value() or 'all',
                                         self.range_edit.text(), 'all', False, self.current_page)
        except RangeError:
            return []

    def _refresh(self):
        if self.mode.value() == 'build':
            self._refresh_build()
        else:
            self._refresh_export()

    def _refresh_export(self):
        if self.document is None:
            self.action_button.setEnabled(False)
            return
        pages = self._selected_pages()
        dpi = self.dpi.currentData() or 300
        self.rows['format'][1].setText((self.format.value() or 'PNG').upper())
        self.rows['dpi'][1].setText(f'{dpi} نقطة/إنش')
        self.rows['pages'][1].setText(f'{len(pages)} من {self.document.page_count()}')
        if pages:
            width_pt, height_pt = self.document.size(pages[0])
            width_px = round(width_pt * dpi / 72)
            height_px = round(height_pt * dpi / 72)
            self.rows['size'][1].setText(f'\u200e{width_px}×{height_px}\u200e بكسل')
            QTimer.singleShot(0, lambda: self._draw_preview(pages[0]))
        else:
            self.rows['size'][1].setText('—')
            self.preview.clear()
        self.action_button.setEnabled(bool(pages) and bool(self.folder.text().strip()))

    def _refresh_build(self):
        mode_key = self.page_mode.currentData() or 'image'
        self.rows['page_mode'][1].setText(dict(images_to_pdf.PAGE_MODES).get(mode_key, '—'))
        self.rows['target'][1].setText(Path(self.target.text()).name if self.target.text() else '—')
        self.action_button.setEnabled(bool(self.images) and bool(self.target.text().strip()))

    def _draw_preview(self, index):
        try:
            image = self.document.render(index, scale=0.35)
        except Exception:
            return
        if image.isNull():
            return
        self.preview.setPixmap(QPixmap.fromImage(image).scaled(
            146, 196, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    # ------------------------------------------------------- صور ← PDF أدوات
    def _add_images(self):
        start = self.last_folder or str(Path.home())
        paths, _ = QFileDialog.getOpenFileNames(self, 'اختر الصور', start,
                                                images_to_pdf.IMAGE_FILTER)
        for path in paths:
            self.images.append([path, 0])
        self._reload_list()
        self._refresh()

    def _reload_list(self):
        self.image_list.clear()
        for position, (path, rotation) in enumerate(self.images):
            item = QListWidgetItem(f'{position + 1}. {Path(path).name}'
                                   + (f'   ({rotation}°)' if rotation else ''))
            pixmap = QPixmap(path)
            if not pixmap.isNull():
                if rotation:
                    from PySide6.QtGui import QTransform
                    pixmap = pixmap.transformed(QTransform().rotate(rotation))
                item.setIcon(QIcon(pixmap.scaled(58, 74, Qt.KeepAspectRatio,
                                                 Qt.SmoothTransformation)))
            self.image_list.addItem(item)
        if self.images:
            self.image_list.setCurrentRow(0)

    def _selected_rows(self):
        return sorted(index.row() for index in self.image_list.selectedIndexes())

    def _remove_images(self):
        for row in reversed(self._selected_rows()):
            if 0 <= row < len(self.images):
                self.images.pop(row)
        self._reload_list()
        self._refresh()

    def _move(self, delta):
        rows = self._selected_rows()
        if len(rows) != 1:
            return
        row = rows[0]
        target = row + delta
        if not (0 <= target < len(self.images)):
            return
        self.images[row], self.images[target] = self.images[target], self.images[row]
        self._reload_list()
        self.image_list.setCurrentRow(target)
        self._refresh()

    def _rotate_images(self):
        for row in self._selected_rows():
            if 0 <= row < len(self.images):
                self.images[row][1] = (self.images[row][1] + 90) % 360
        self._reload_list()
        self._refresh()

    def _pick_target(self):
        chosen, _ = QFileDialog.getSaveFileName(self, 'احفظ ملف PDF', self.target.text(),
                                                'PDF (*.pdf)')
        if chosen:
            if not chosen.lower().endswith('.pdf'):
                chosen += '.pdf'
            self.target.setText(chosen)
            self._refresh()

    def _pick_folder(self):
        chosen = QFileDialog.getExistingDirectory(self, 'اختر مجلد الحفظ', self.folder.text())
        if chosen:
            self.folder.setText(chosen)
            self._refresh()

    # --------------------------------------------------------------- التنفيذ
    def _run(self):
        if self.mode.value() == 'build':
            self._build_pdf()
        else:
            self._export_images()

    def _export_images(self):
        pages = self._selected_pages()
        if not pages:
            QMessageBox.warning(self, 'تصدير صور', 'النطاق ما فيه صفحات.')
            return
        folder = self.folder.text().strip()
        extension = (self.format.value() or 'PNG').lower()
        dpi = self.dpi.currentData() or 300
        stem = Path(self.document.path).stem
        progress = QProgressDialog('جاري التصدير…', 'إلغاء', 0, len(pages), self)
        progress.setWindowTitle('تصدير صور')
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)
        progress.setStyleSheet(theme.sheet())
        progress.setLayoutDirection(Qt.RightToLeft)
        worker = export_images.ExportWorker(self.document, pages, folder, stem, extension, dpi)
        self.worker = worker
        worker.progress.connect(lambda done, total: (progress.setMaximum(total),
                                                     progress.setValue(done)))
        worker.failed.connect(lambda message: (progress.close(), self._fail(message)))
        worker.done.connect(lambda count, where: (progress.close(), self._finish_export(count, where)))
        progress.canceled.connect(worker.cancel)
        worker.start()

    def _finish_export(self, count, folder):
        if not count:
            return
        answer = QMessageBox.question(
            self, 'تم التصدير',
            f'انحفظت {count} صورة في:\n{folder}\n\nتفتح المجلد؟',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if answer == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        self.exported.emit(count, folder)
        self.accept()

    def _build_pdf(self):
        if not self.images:
            QMessageBox.warning(self, 'صور إلى PDF', 'أضف صور أول.')
            return
        rotations = {position: rotation for position, (_, rotation) in enumerate(self.images)}
        paths = [path for path, _ in self.images]
        progress = QProgressDialog('جاري تجميع الصور…', 'إلغاء', 0, len(paths), self)
        progress.setWindowTitle('صور إلى PDF')
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)
        progress.setStyleSheet(theme.sheet())
        progress.setLayoutDirection(Qt.RightToLeft)
        try:
            images_to_pdf.build_pdf(paths, rotations, self.target.text().strip(),
                                    self.page_mode.currentData() or 'image', 150,
                                    progress=lambda done, total: (progress.setMaximum(total),
                                                                  progress.setValue(done)))
        except Exception as error:
            progress.close()
            self._fail(str(error))
            return
        progress.close()
        target = self.target.text().strip()
        answer = QMessageBox.question(
            self, 'تم',
            f'انكتب الملف:\n{target}\n\nتفتحه بالبرنامج؟',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        self.built.emit(target)
        self.accept()
        if answer == QMessageBox.Yes:
            self._open_later = target

    def _fail(self, message):
        QMessageBox.critical(self, 'ما كمّل', message)
