# -*- coding: utf-8 -*-
"""الإعدادات: سعر الورقة، شكل البرنامج (الخط وحجمه ولون الأيقونات)،
خدمات المكتبة، المبيعات، ونسخة البرنامج مع فحص التحديث."""
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QSpinBox, QVBoxLayout)

from .. import icons, prefs, theme, updater
from ..paths import APP_VERSION, REPO_URL
from .widgets import Divider, Segmented, label

FONT_SIZES = prefs.FONT_SIZES
ICON_COLOURS = prefs.ICON_COLOURS


class UpdateCheck(QThread):
    """يفحص التحديث وينزّله إذا فيه جديد، ويرجّع نص الحالة."""

    done = Signal(str)

    def __init__(self, current, url='', parent=None):
        super().__init__(parent)
        self.current = current
        self.url = url

    def run(self):
        try:
            release = updater.fetch(self.url or None)
            if not updater.is_newer(release['version'], self.current):
                self.done.emit(f'عندك آخر نسخة ({self.current}).')
                return
            updater.stage(release)
            updater.prune(keep=2)
            self.done.emit(f"نزلت النسخة {release['version']} — تشتغل عند إغلاق البرنامج.")
        except Exception:
            self.done.emit('ما وصلنا لملف التحديث — تأكد من الإنترنت وجرّب مرة ثانية.')


class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None, on_open_sales=None):
        super().__init__(parent)
        self.settings = settings
        self.on_open_sales = on_open_sales
        self.update_worker = None
        self.setWindowTitle('الإعدادات')
        self.setMinimumSize(560, 640)
        self.setStyleSheet(theme.sheet() + f'QDialog {{ background: {theme.PANEL}; }}')
        self.setLayoutDirection(Qt.RightToLeft)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 18)
        outer.setSpacing(10)
        outer.addWidget(label('الإعدادات', 'H1'))

        scroller = QScrollArea()
        scroller.setWidgetResizable(True)
        scroller.setFrameShape(QFrame.NoFrame)
        scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        host = QFrame()
        box = QVBoxLayout(host)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)

        # ١) الطباعة
        box.addWidget(label('الطباعة', 'Section'))
        rate_row = QHBoxLayout()
        rate_row.setSpacing(8)
        self.rate = QSpinBox()
        self.rate.setRange(0, 100000)
        self.rate.setSuffix(' د.ع')
        self.rate.setMinimumHeight(36)
        self.rate.setFixedWidth(160)
        self.rate.setValue(int(settings.get('price_per_sheet') or 40))
        rate_row.addWidget(self.rate)
        rate_row.addWidget(label('سعر الورقة', 'FieldLabel'))
        rate_row.addStretch(1)
        box.addLayout(rate_row)
        box.addWidget(label('سعر الورقة الواحدة، والطباعة ملونة دائماً بنفس السعر.', 'Meta'))
        box.addWidget(Divider())

        # ٢) شكل البرنامج: الخط وحجمه ولون الأيقونات
        box.addWidget(label('شكل البرنامج', 'Section'))
        box.addWidget(label('حجم الخط', 'FieldLabel'))
        self.font_size = Segmented(FONT_SIZES, settings.get('font_size') or 'normal')
        self.font_size.set_compact()
        self.font_size.setMinimumHeight(36)
        box.addWidget(self.font_size)
        box.addWidget(label('الخط', 'FieldLabel'))
        self.font_family = Segmented([('Tajawal', 'تجوال'), ('Cairo', 'القاهرة')],
                                     settings.get('font_family') or 'Tajawal')
        self.font_family.set_compact()
        self.font_family.setMinimumHeight(36)
        box.addWidget(self.font_family)
        box.addWidget(label('لون الأيقونات', 'FieldLabel'))
        self.icon_colour = Segmented(ICON_COLOURS, settings.get('icon_colour') or 'gold')
        self.icon_colour.set_compact()
        self.icon_colour.setMinimumHeight(36)
        box.addWidget(self.icon_colour)
        box.addWidget(Divider())

        # ٣) خدمات المكتبة
        box.addWidget(label('خدمات المكتبة', 'Section'))
        box.addWidget(label('هذي الخدمات تطلع في شاشة الطباعة وفي المبيعات. '
                            'تقدر تغيّر اسمها أو سعرها أو تطفّيها.', 'Meta'))
        self.service_rows = []
        for item in settings.services():
            box.addWidget(self._service_row(item))
        box.addWidget(Divider())

        # ٤) المبيعات
        box.addWidget(label('المبيعات', 'Section'))
        sales_row = QHBoxLayout()
        sales_row.setSpacing(8)
        open_sales = QPushButton('افتح سجل المبيعات')
        open_sales.setObjectName('Outline')
        open_sales.setMinimumHeight(38)
        open_sales.setIcon(icons.icon('cart', 17, theme.ICON))
        open_sales.clicked.connect(self._open_sales)
        sales_row.addWidget(open_sales)
        sales_row.addWidget(label('سجل الطلبات وإجمالي اليوم والأسبوع والشهر.', 'Meta'))
        sales_row.addStretch(1)
        box.addLayout(sales_row)
        box.addWidget(Divider())

        # ٥) عن البرنامج والتحديث
        box.addWidget(label('عن البرنامج', 'Section'))
        version_row = QHBoxLayout()
        version_row.setSpacing(8)
        self.update_button = QPushButton('تحقق من التحديث')
        self.update_button.setObjectName('Outline')
        self.update_button.setMinimumHeight(38)
        self.update_button.clicked.connect(self._check_update)
        version_row.addWidget(self.update_button)
        version_row.addWidget(label(f'النسخة الحالية {APP_VERSION}', 'Body'))
        version_row.addStretch(1)
        box.addLayout(version_row)
        self.update_note = label('', 'Meta')
        box.addWidget(self.update_note)
        box.addWidget(label(REPO_URL, 'Meta'))
        box.addWidget(label('المحرك: PDFium (pypdfium2) — رخصة BSD، تصلح للاستخدام التجاري.',
                            'Meta'))
        box.addStretch(1)

        scroller.setWidget(host)
        outer.addWidget(scroller, 1)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton('إلغاء')
        cancel.setObjectName('Ghost')
        cancel.clicked.connect(self.reject)
        save = QPushButton('حفظ')
        save.setObjectName('Primary')
        save.clicked.connect(self._save)
        row.addWidget(cancel)
        row.addWidget(save)
        outer.addLayout(row)

    # ------------------------------------------------------------ الأجزاء
    def _service_row(self, item):
        card = QFrame()
        card.setObjectName('Inset')
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(8)
        name = QLineEdit(str(item.get('name') or ''))
        name.setMinimumHeight(34)
        name.setPlaceholderText('اسم الخدمة')
        price = QSpinBox()
        price.setRange(0, 1000000)
        price.setSuffix(' د.ع')
        price.setMinimumHeight(34)
        price.setFixedWidth(130)
        price.setValue(int(item.get('price') or 0))
        enabled = QCheckBox('مفعّلة')
        enabled.setChecked(bool(item.get('enabled', True)))
        row.addWidget(name, 1)
        row.addWidget(price)
        row.addWidget(enabled)
        self.service_rows.append((item.get('key'), name, price, enabled))
        return card

    # ------------------------------------------------------------- أحداث
    def _open_sales(self):
        if self.on_open_sales is not None:
            self.accept()
            self.on_open_sales()

    def _check_update(self):
        if self.update_worker is not None and self.update_worker.isRunning():
            return
        self.update_button.setEnabled(False)
        self.update_note.setText('جاري الفحص…')
        worker = UpdateCheck(APP_VERSION, self.settings.get('update_url') or '')
        self.update_worker = worker

        def done(text):
            self.update_note.setText(text)
            self.update_button.setEnabled(True)

        worker.done.connect(done)
        worker.start()

    def _save(self):
        self.settings.set('price_per_sheet', self.rate.value())
        self.settings.set('font_size', self.font_size.value() or 'normal')
        self.settings.set('font_family', self.font_family.value() or 'Tajawal')
        self.settings.set('icon_colour', self.icon_colour.value() or 'gold')
        services = []
        for key, name, price, enabled in self.service_rows:
            text = (name.text() or '').strip()
            if not text:
                continue
            services.append({'key': key, 'name': text,
                             'price': price.value(), 'enabled': enabled.isChecked()})
        if services:
            self.settings.set('services', services)
        self.accept()

    def reject(self):
        if self.update_worker is not None and self.update_worker.isRunning():
            self.update_worker.wait(1500)
        super().reject()
