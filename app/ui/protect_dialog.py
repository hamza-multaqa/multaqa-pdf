# -*- coding: utf-8 -*-
"""نافذة الحماية: كلمة سر تفتح الملف، وحجب صفحات معيّنة."""
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
                               QLineEdit, QMessageBox, QPushButton, QVBoxLayout)

from .. import icons, protect, theme
from .widgets import Divider, Segmented, label


class ProtectDialog(QDialog):
    """يحفظ نسخة محمية بكلمة سر، مع إمكانية إزالة صفحات أو تفريغها."""

    saved = Signal(str)

    def __init__(self, document, last_folder='', parent=None):
        super().__init__(parent)
        self.document = document
        self.last_folder = last_folder or ''
        self.setWindowTitle('حماية / حجب')
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumSize(920, 520)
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
        self._refresh()

    # ---------------------------------------------------------------- الهيكل
    def _header(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        badge = label('', 'Num')
        badge.setFixedSize(34, 34)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(icons.pixmap('shield', 18, theme.GOLD))
        badge.setStyleSheet(f'background: {theme.ACCENT}; border-radius: 11px;')
        row.addWidget(badge)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label('حماية / حجب', 'H1'))
        self.subtitle = label(self.document.title(), 'Meta')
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

        box.addWidget(label('كلمة السر', 'FieldLabel'))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText('أربعة أحرف على الأقل — اتركها فاضية إذا ما تريد قفلاً')
        self.password.setMinimumHeight(34)
        self.password.textChanged.connect(self._refresh)
        box.addWidget(self.password)

        box.addWidget(label('تأكيد كلمة السر', 'FieldLabel'))
        self.confirm = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.Password)
        self.confirm.setPlaceholderText('اكتبها مرة ثانية')
        self.confirm.setMinimumHeight(34)
        self.confirm.textChanged.connect(self._refresh)
        box.addWidget(self.confirm)

        box.addSpacing(4)
        box.addWidget(Divider())
        box.addSpacing(4)
        box.addWidget(label('حجب صفحات', 'FieldLabel'))
        hide_row = QHBoxLayout()
        hide_row.setSpacing(8)
        self.hide = QLineEdit()
        self.hide.setPlaceholderText('مثال: 3, 7-9 — اتركها فاضية لحجب ولا صفحة')
        self.hide.setMinimumHeight(34)
        self.hide.textChanged.connect(self._refresh)
        hide_row.addWidget(self.hide, 1)
        self.mode = Segmented(protect.HIDE_MODES, 'remove')
        hide_row.addWidget(self.mode)
        box.addLayout(hide_row)
        self.mode.changed.connect(self._refresh)

        box.addSpacing(4)
        self.note = label('الصفحات المحجوبة تُحذف من النسخة المحفوظة، أو تبقى بيضاء '
                          'إذا اخترت التفريغ — الأصل ما ينلمس.', 'Meta', wrap=True)
        box.addWidget(self.note)
        box.addStretch(1)
        return panel

    def _summary_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        panel.setFixedWidth(320)
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(10)
        box.addWidget(label('ملخص النسخة المحمية', 'Section'))

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(7)
        self.rows = {}
        for row, (key, title) in enumerate([('pages', 'صفحات الملف'),
                                            ('hidden', 'صفحات محجوبة'),
                                            ('result', 'صفحات النسخة'),
                                            ('lock', 'القفل')]):
            name = label(title, 'Meta')
            value = label('—', 'Num')
            value.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            grid.addWidget(name, row, 0)
            grid.addWidget(value, row, 1)
            self.rows[key] = value
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)
        box.addStretch(1)

        self.save_button = QPushButton('حفظ نسخة محمية')
        self.save_button.setObjectName('Primary')
        self.save_button.setIcon(icons.icon('save', 18, '#FFF3E6'))
        self.save_button.setIconSize(QSize(18, 18))
        self.save_button.setMinimumHeight(46)
        self.save_button.clicked.connect(self._save)
        box.addWidget(self.save_button)

        cancel = QPushButton('إلغاء')
        cancel.setObjectName('Ghost')
        cancel.setMinimumHeight(38)
        cancel.clicked.connect(self.reject)
        box.addWidget(cancel)
        return panel

    # ----------------------------------------------------------------- الحساب
    def _hidden_pages(self):
        try:
            return protect._pages_to_hide(self.document.page_count(), self.hide.text())
        except protect.ProtectError:
            return None

    def _refresh(self):
        total = self.document.page_count()
        hidden = self._hidden_pages()
        password = self.password.text()
        removing = (self.mode.value() or 'remove') == 'remove'
        result = total if hidden is None else (total - len(hidden) if removing else total)

        self.rows['pages'].setText(str(total))
        self.rows['hidden'].setText('—' if hidden is None else str(len(hidden)))
        self.rows['result'].setText('—' if hidden is None else str(result))
        if not password:
            self.rows['lock'].setText('بلا كلمة سر')
        elif len(password) < 4:
            self.rows['lock'].setText('قصيرة')
        elif self.confirm.text() and self.confirm.text() != password:
            self.rows['lock'].setText('ما تطابق')
        else:
            self.rows['lock'].setText('مقفول')

        ready = hidden is not None and result > 0
        if password and (len(password) < 4 or self.confirm.text() != password):
            ready = False
        self.save_button.setEnabled(ready)

    # ------------------------------------------------------------------ الحفظ
    def _default_target(self):
        source = Path(self.document.path)
        return str(source.with_name(f'{source.stem} — محمي.pdf'))

    def _save(self):
        if not self.save_button.isEnabled():
            return
        start = self._default_target()
        chosen, _ = QFileDialog.getSaveFileName(self, 'احفظ النسخة المحمية', start, 'PDF (*.pdf)')
        if not chosen:
            return
        if not chosen.lower().endswith('.pdf'):
            chosen += '.pdf'
        try:
            pages, locked = protect.protect(
                self.document.path, chosen,
                password=self.password.text(),
                hide=self.hide.text(),
                mode=self.mode.value() or 'remove')
        except protect.ProtectError as error:
            QMessageBox.warning(self, 'حماية / حجب', str(error))
            return
        except Exception as error:
            QMessageBox.critical(self, 'حماية / حجب', f'ما قدرنا نحفظ النسخة: {error}')
            return
        self.saved.emit(chosen)
        QMessageBox.information(
            self, 'تم الحفظ',
            f'انحفظت النسخة: {chosen}\nعدد الصفحات: {pages}'
            + ('\nالملف مقفول بكلمة سر.' if locked else '\nبلا كلمة سر.'))
        self.accept()
