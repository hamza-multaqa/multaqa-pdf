# -*- coding: utf-8 -*-
"""لوحة خصائص على اليسار: معلومات الملف والصفحة اللي انت بيها."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from .. import theme
from .widgets import Divider, label


class PropertiesPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Panel')
        self.setFixedWidth(196)
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(8)
        box.addWidget(label('الخصائص', 'Section'))
        box.addWidget(Divider())

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        self.rows = {}
        for row, (key, title) in enumerate([
                ('file', 'الملف'), ('pages', 'الصفحات'), ('size', 'مقاس الصفحة'),
                ('current', 'الصفحة الحالية'), ('zoom', 'التقريب')]):
            grid.addWidget(label(title, 'FieldLabel'), row, 0)
            value = label('—', 'Num')
            value.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            value.setWordWrap(True)
            grid.addWidget(value, row, 1)
            self.rows[key] = value
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)
        box.addStretch(1)

    def clear(self):
        for value in self.rows.values():
            value.setText('—')

    def update_info(self, name='', pages=None, width_pt=None, height_pt=None,
                    current=None, zoom=None):
        if name:
            short = name if len(name) <= 26 else name[:24] + '…'
            self.rows['file'].setText(short)
            self.rows['file'].setToolTip(name)
        if pages is not None:
            self.rows['pages'].setText(str(pages))
        if width_pt and height_pt:
            mm = lambda pt: round(pt * 25.4 / 72)
            self.rows['size'].setText(f'{mm(width_pt)}×{mm(height_pt)} ملم')
        if current is not None:
            self.rows['current'].setText(f'{current}' + (f' من {pages}' if pages else ''))
        if zoom is not None:
            self.rows['zoom'].setText(f'{int(round(zoom * 100))}%')
