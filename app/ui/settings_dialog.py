# -*- coding: utf-8 -*-
"""إعدادات بسيطة: سعر الورقة، جودة الطباعة، وعن البرنامج."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QFormLayout, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSpinBox, QVBoxLayout)

from .. import icons, theme
from ..paths import APP_VERSION, REPO_URL
from .widgets import Divider, label


class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle('الإعدادات')
        self.setMinimumWidth(460)
        self.setStyleSheet(theme.sheet() + f'QDialog {{ background: {theme.PANEL}; }}')
        self.setLayoutDirection(Qt.RightToLeft)
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(12)
        box.addWidget(label('الإعدادات', 'H1'))

        form = QFormLayout()
        form.setSpacing(10)
        self.rate = QSpinBox()
        self.rate.setRange(0, 100000)
        self.rate.setSuffix(' د.ع')
        self.rate.setValue(int(settings.get('price_per_sheet') or 40))
        form.addRow(label('سعر الورقة الافتراضي', 'FieldLabel'), self.rate)
        box.addLayout(form)
        box.addWidget(label('هذا السعر يفتح بيه صندوق الطباعة، وتقدر تغيّره من هناك '
                            'لأي طلب.', 'Meta'))
        box.addWidget(Divider())

        # خدمات المكتبة: الاسم والسعر والتفعيل، تنحفظ بالإعدادات
        box.addWidget(label('خدمات المكتبة', 'Section'))
        box.addWidget(label('هذي الخدمات تطلع في شاشة الطباعة وفي المبيعات. '
                            'تقدر تغيّر اسمها أو سعرها أو تطفّيها.', 'Meta'))
        self.service_rows = []
        for item in settings.services():
            box.addWidget(self._service_row(item))
        box.addWidget(Divider())

        box.addWidget(label('عن البرنامج', 'Section'))
        box.addWidget(label(f'Multaqa PDF — النسخة {APP_VERSION}', 'Body'))
        box.addWidget(label(REPO_URL, 'Meta'))
        box.addWidget(label('المحرك: PDFium (pypdfium2) — رخصة BSD، تصلح للاستخدام التجاري.',
                            'Meta'))
        box.addStretch(1)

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
        box.addLayout(row)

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

    def _save(self):
        self.settings.set('price_per_sheet', self.rate.value())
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
