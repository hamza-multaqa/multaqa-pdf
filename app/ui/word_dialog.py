# -*- coding: utf-8 -*-
"""نافذة وورد ← PDF: اختيار المستند، مكان الحفظ، والتحويل بالمحرّك المتاح."""
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtWidgets import (QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
                               QMessageBox, QProgressDialog, QPushButton, QVBoxLayout)

from .. import icons, theme, word_to_pdf
from .images_dialog import ElidedField
from .widgets import Divider, label


class ConvertWorker(QThread):
    """التحويل في الخلفية حتى لا تتجمّد النافذة."""

    step = Signal(str)
    failed = Signal(str)
    done = Signal(str, str)          # (الملف الناتج, المحرّك)

    def __init__(self, source, target, parent=None):
        super().__init__(parent)
        self.source = source
        self.target = target

    def run(self):
        try:
            engine = word_to_pdf.convert(self.source, self.target, progress=self.step.emit)
        except word_to_pdf.WordToPdfError as error:
            self.failed.emit(str(error))
        except Exception as error:
            self.failed.emit(f'ما قدرنا نحوّل الملف: {error}')
        else:
            self.done.emit(self.target, engine)


class WordDialog(QDialog):
    """مستند وورد يدخل، ملف PDF يطلع — ويُفتح في القارئ بعدها."""

    converted = Signal(str)

    def __init__(self, source='', last_folder='', parent=None):
        super().__init__(parent)
        self.worker = None
        self.last_folder = last_folder or ''
        self.setWindowTitle('وورد إلى PDF')
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumSize(880, 460)
        self.setStyleSheet(theme.sheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)
        root.addLayout(self._header())

        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self._form_panel(), 1)
        row.addWidget(self._summary_panel())
        root.addLayout(row, 1)

        if source:
            self.source.setText(str(source))
            self.target.setText(str(Path(source).with_suffix('.pdf')))
        self._refresh()

    # ---------------------------------------------------------------- الهيكل
    def _header(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        badge = label('', 'Num')
        badge.setFixedSize(34, 34)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(icons.pixmap('word', 18, theme.GOLD))
        badge.setStyleSheet(f'background: {theme.ACCENT}; border-radius: 11px;')
        row.addWidget(badge)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label('وورد إلى PDF', 'H1'))
        self.subtitle = label('اختر مستند وورد وحوّله إلى PDF جاهز للطباعة', 'Meta')
        titles.addWidget(self.subtitle)
        row.addLayout(titles)
        row.addStretch(1)

        close = QPushButton('إغلاق')
        close.setObjectName('Ghost')
        close.clicked.connect(self.reject)
        row.addWidget(close)
        return row

    def _form_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(8)

        box.addWidget(label('ملف الوورد', 'FieldLabel'))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.source = ElidedField('')
        self.source.setMinimumHeight(34)
        row.addWidget(self.source, 1)
        pick = QPushButton('اختيار…')
        pick.setObjectName('Ghost')
        pick.clicked.connect(self._pick_source)
        row.addWidget(pick)
        box.addLayout(row)

        box.addWidget(label('ملف الحفظ', 'FieldLabel'))
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.target = ElidedField('')
        self.target.setMinimumHeight(34)
        row2.addWidget(self.target, 1)
        pick2 = QPushButton('اختيار…')
        pick2.setObjectName('Ghost')
        pick2.clicked.connect(self._pick_target)
        row2.addWidget(pick2)
        box.addLayout(row2)

        box.addSpacing(6)
        box.addWidget(Divider())
        box.addSpacing(6)
        self.engine_note = label('', 'Meta', wrap=True)
        box.addWidget(self.engine_note)
        box.addStretch(1)
        return panel

    def _summary_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        panel.setFixedWidth(320)
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(10)
        box.addWidget(label('ملخص التحويل', 'Section'))

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(7)
        self.rows = {}
        for row, (key, title) in enumerate([('source', 'المستند'), ('target', 'الحفظ'),
                                            ('engine', 'المحرّك')]):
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

        self.action_button = QPushButton('تحويل')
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

    # --------------------------------------------------------------- الخيارات
    def _pick_source(self):
        start = str(Path(self.source.text()).parent) if self.source.text() else (
            self.last_folder or str(Path.home()))
        chosen, _ = QFileDialog.getOpenFileName(self, 'اختر ملف وورد', start,
                                                word_to_pdf.WORD_FILTER)
        if not chosen:
            return
        self.source.setText(chosen)
        self.last_folder = str(Path(chosen).parent)
        self.target.setText(str(Path(chosen).with_suffix('.pdf')))
        self._refresh()

    def _pick_target(self):
        start = self.target.text() or str(Path.home() / 'مستند.pdf')
        chosen, _ = QFileDialog.getSaveFileName(self, 'احفظ ملف PDF', start, 'PDF (*.pdf)')
        if chosen:
            if not chosen.lower().endswith('.pdf'):
                chosen += '.pdf'
            self.target.setText(chosen)
            self._refresh()

    def _refresh(self):
        source = self.source.text().strip()
        target = self.target.text().strip()
        engine = word_to_pdf.best_engine()
        self.rows['source'][1].setText(Path(source).name if source else '—')
        self.rows['target'][1].setText(Path(target).name if target else '—')
        self.rows['engine'][1].setText(word_to_pdf.ENGINE_NAMES.get(engine, '—'))

        if engine == 'builtin':
            note = ('المحوّل الداخلي: يحفظ النص والعناوين والجداول والصور باتجاه عربي صحيح. '
                    'التنسيق المعقّد (أعمدة، رؤوس وتذييلات) ما ينطبق تماماً مثل وورد.')
        else:
            note = (f'التحويل يتم عبر {word_to_pdf.ENGINE_NAMES[engine]} المثبّت على الجهاز، '
                    'فالتنسيق يطلع مطابقاً للأصل.')
        self.engine_note.setText(note)
        self.subtitle.setText(Path(source).name if source else 'اختر مستند وورد وحوّله إلى PDF جاهز للطباعة')
        self.action_button.setEnabled(bool(source) and bool(target) and source != target)

    # --------------------------------------------------------------- التحويل
    def _run(self):
        source = self.source.text().strip()
        target = self.target.text().strip()
        if not source or not target:
            return
        if Path(source) == Path(target):
            QMessageBox.warning(self, 'وورد إلى PDF', 'ملف الحفظ ما يكون نفس ملف الوورد.')
            return
        progress = QProgressDialog('جاري التحويل…', '', 0, 0, self)
        progress.setWindowTitle('وورد إلى PDF')
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)
        progress.setCancelButton(None)
        progress.setStyleSheet(theme.sheet())
        progress.setLayoutDirection(Qt.RightToLeft)

        worker = ConvertWorker(source, target, self)
        self.worker = worker
        worker.step.connect(progress.setLabelText)
        worker.failed.connect(lambda message: (progress.close(), self._fail(message)))
        worker.done.connect(lambda made, engine: (progress.close(), self._finish(made, engine)))
        worker.start()

    def _fail(self, message):
        QMessageBox.warning(self, 'وورد إلى PDF', message)

    def _finish(self, target, engine):
        self.converted.emit(target)
        QMessageBox.information(
            self, 'تم التحويل',
            f'انحفظ الملف:\n{target}\n\nالمحرّك: {word_to_pdf.ENGINE_NAMES.get(engine, engine)}')
        self.accept()
