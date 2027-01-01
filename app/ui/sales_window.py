# -*- coding: utf-8 -*-
"""شاشة المبيعات: سجل الطلبات، وإجماليات اليوم والأسبوع والشهر.

الطلبات تُسجل مرة واحدة ولا تُحذف من التطبيق — نفس قاعدة تطبيق المكتبة.
"""
import csv
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from .. import icons, theme
from .widgets import Segmented, TextIconButton, label

PERIODS = [('today', 'اليوم'), ('week', 'الأسبوع'), ('month', 'الشهر')]

MODE_LABELS = {
    'single': 'وجه واحد',
    'duplex_long': 'وجهين',
    'duplex_short': 'وجهين',
    'manual': 'وجهين يدوي',
}

# أعمدة الجدول: العرض الثابت للعمود، وصفر يعني مرن
COLUMNS = [('file', 'الملف والوقت', 0), ('pages', 'الصفحات', 110),
           ('sheets', 'الأوراق', 110), ('services', 'الخدمات', 170),
           ('price', 'السعر', 130)]


def _stamp(at):
    """وقت الطلب بالعربي: «اليوم 09:40» أو «أمس 18:20» أو «31/12 12:10»."""
    try:
        moment = datetime.fromisoformat(at)
    except (TypeError, ValueError):
        return at or ''
    today = datetime.now().date()
    day = moment.date()
    clock = moment.strftime('%H:%M')
    if day == today:
        return f'اليوم {clock}'
    if (today - day).days == 1:
        return f'أمس {clock}'
    return f'{moment.strftime("%d/%m")} {clock}'


class KpiCard(QFrame):
    """بطاقة رقم كبيرة: عنوان فوق، رقم ذهبي، وسطر توضيحي تحته."""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName('Card')
        self.setMinimumHeight(104)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 12, 18, 12)
        box.setSpacing(2)
        head = label(title, 'Meta')
        head.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        box.addWidget(head)
        self.value = label('0', 'KpiValue')
        self.value.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        box.addWidget(self.value)
        self.note = label('', 'Meta')
        self.note.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        box.addWidget(self.note)

    def set(self, value, note=''):
        self.value.setText(value)
        self.note.setText(note)


class SalesWindow(QDialog):
    """شاشة المبيعات كاملة داخل النافذة."""

    def __init__(self, sales, settings, parent=None):
        super().__init__(parent)
        self.sales = sales
        self.settings = settings
        self.period = 'today'
        self.setWindowTitle('المبيعات')
        self.setObjectName('Root')
        self.setLayoutDirection(Qt.RightToLeft)
        self.setStyleSheet(theme.sheet())
        self.setMinimumSize(1000, 700)
        self._build()
        self.refresh()

    # ------------------------------------------------------------------ بناء
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(theme.WINDOW_MARGIN, theme.WINDOW_MARGIN,
                                theme.WINDOW_MARGIN, theme.WINDOW_MARGIN)
        root.setSpacing(theme.SPACE_MD)
        root.addLayout(self._header())

        row = QHBoxLayout()
        row.setSpacing(theme.SPACE_MD)
        self.kpis = {}
        for key, title in (('overall', 'إجمالي كل الأيام'), ('sheets', 'الأوراق المحسوبة'),
                           ('orders', 'عدد الطلبات'), ('today', 'مبيعات اليوم')):
            card = KpiCard(title)
            self.kpis[key] = card
            row.addWidget(card, 1)
        root.addLayout(row)

        tools_row = QHBoxLayout()
        tools_row.setSpacing(theme.SPACE_MD)
        self.period_filter = Segmented(PERIODS, 'today')
        self.period_filter.setFixedWidth(330)
        self.period_filter.setMinimumHeight(38)
        self.period_filter.changed.connect(self._period_changed)
        tools_row.addWidget(self.period_filter)
        self.period_note = label('', 'Meta')
        tools_row.addWidget(self.period_note)
        tools_row.addStretch(1)
        self.export_button = QPushButton('تصدير CSV')
        self.export_button.setObjectName('Outline')
        self.export_button.setIcon(icons.icon('save', 16, theme.ICON))
        self.export_button.setIconSize(QSize(16, 16))
        self.export_button.setMinimumHeight(38)
        self.export_button.clicked.connect(self.export_csv)
        tools_row.addWidget(self.export_button)
        root.addLayout(tools_row)

        root.addWidget(self._table(), 1)

        total = QFrame()
        total.setObjectName('Card')
        total.setFixedHeight(64)
        total_row = QHBoxLayout(total)
        total_row.setContentsMargins(20, 8, 20, 8)
        total_row.setSpacing(10)
        total_row.addWidget(label('إجمالي المعروض', 'Section'))
        total_row.addStretch(1)
        self.total_value = label('0', 'Price')
        total_row.addWidget(self.total_value)
        total_row.addWidget(label('د.ع', 'Meta'), 0, Qt.AlignBottom)
        root.addWidget(total)

        note = QLabel('الطلبات تُسجل مرة واحدة ولا يمكن حذفها من التطبيق\n'
                      'تقارير اليوم تبدأ من منتصف الليل')
        note.setObjectName('Meta')
        note.setAlignment(Qt.AlignCenter)
        root.addWidget(note)

    def _header(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        badge = QLabel()
        badge.setFixedSize(44, 44)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(icons.pixmap('cart', 22, theme.ICON))
        badge.setStyleSheet(f'background: {theme.GRAD_BADGE}; border: 1px solid'
                            f' rgba(233,185,73,0.42); border-radius: 14px;')
        row.addWidget(badge)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label('المبيعات', 'ScreenTitle'))
        titles.addWidget(label('سجل الطلبات وإجمالي المبيعات — كل طلب يكتب مرة واحدة', 'Meta'))
        row.addLayout(titles)
        row.addStretch(1)
        back = TextIconButton('back', 'رجوع للقارئ')
        back.setObjectName('Ghost')
        back.setMinimumHeight(38)
        back.clicked.connect(self.close)
        row.addWidget(back)
        return row

    def _table(self):
        card = QFrame()
        card.setObjectName('Panel')
        box = QVBoxLayout(card)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)

        head = QWidget()
        head.setStyleSheet(f'background: {theme.PANEL_2}; border-top-left-radius: 18px;'
                           f' border-top-right-radius: 18px;')
        head_row = QHBoxLayout(head)
        head_row.setContentsMargins(20, 12, 20, 12)
        head_row.setSpacing(0)
        for key, title, width in COLUMNS:
            cell = label(title, 'Meta')
            cell.setAlignment(Qt.AlignRight | Qt.AlignVCenter | Qt.AlignAbsolute)
            if width:
                cell.setFixedWidth(width)
                head_row.addWidget(cell)
            else:
                head_row.addWidget(cell, 1)
        box.addWidget(head)

        self.scroller = QScrollArea()
        self.scroller.setWidgetResizable(True)
        self.scroller.setFrameShape(QFrame.NoFrame)
        self.scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.rows_host = QWidget()
        self.rows_box = QVBoxLayout(self.rows_host)
        self.rows_box.setContentsMargins(0, 0, 0, 0)
        self.rows_box.setSpacing(0)
        self.rows_box.addStretch(1)
        self.scroller.setWidget(self.rows_host)
        box.addWidget(self.scroller, 1)
        return card

    # ------------------------------------------------------------------ بيانات
    def _period_changed(self, key):
        self.period = key or 'today'
        self.refresh()

    def _service_names(self):
        names = {}
        for item in self.settings.services():
            names[item['key']] = item['name']
        return names

    def refresh(self):
        try:
            overall = self.sales.overall()
            today = self.sales.summary('today')
            period = self.sales.summary(self.period)
            rows = self.sales.rows(self.period)
        except Exception:
            overall = today = period = {'orders': 0, 'total': 0, 'sheets': 0, 'pages': 0}
            rows = []

        self.kpis['overall'].set(theme.money(overall['total']), 'من أول طلب مسجل')
        self.kpis['sheets'].set(theme.money(overall['sheets']), 'ورق مطبوع')
        self.kpis['orders'].set(theme.money(today['orders']), 'اليوم')
        self.kpis['today'].set(theme.money(today['total']), 'مبيعات اليوم')
        self.period_note.setText(f"{period['orders']} طلب في {dict(PERIODS)[self.period]}")
        self.total_value.setText(theme.money(period['total']))
        self._fill_rows(rows)

    def _fill_rows(self, rows):
        while self.rows_box.count() > 1:
            item = self.rows_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if not rows:
            empty = label('ما فيه طلبات بهذي الفترة', 'Meta')
            empty.setAlignment(Qt.AlignCenter)
            empty.setMinimumHeight(120)
            self.rows_box.insertWidget(0, empty)
            return
        names = self._service_names()
        for index, row in enumerate(rows):
            self.rows_box.insertWidget(index, self._row_widget(row, names, index))

    def _row_widget(self, row, names, index):
        frame = QFrame()
        frame.setStyleSheet(
            f'background: {"#211619" if index % 2 == 0 else "transparent"};')
        frame.setMinimumHeight(74)
        line = QHBoxLayout(frame)
        line.setContentsMargins(20, 8, 20, 8)
        line.setSpacing(0)

        # الملف والوقت
        text = QVBoxLayout()
        text.setSpacing(2)
        title = QLabel(Path(str(row.get('file') or '')).name or row.get('title') or '—')
        title.setStyleSheet(f'font-size: {theme.fs(13)}px; font-weight: bold; color: {theme.TEXT};')
        title.setText(row.get('title') or '—')
        sub_bits = [_stamp(row.get('at'))]
        if int(row.get('copies') or 1) > 1:
            sub_bits.append(f"نسخة {row.get('copies')}")
        mode = MODE_LABELS.get(row.get('mode') or '', '')
        if mode:
            sub_bits.append(mode)
        sub = QLabel(' · '.join(sub_bits))
        sub.setStyleSheet(f'font-size: {theme.fs(11)}px; color: {theme.MUTED};')
        text.addWidget(title)
        text.addWidget(sub)
        holder = QWidget()
        holder.setLayout(text)
        line.addWidget(holder, 1)

        line.addWidget(self._cell(theme.money(row.get('pages') or 0), 110))
        line.addWidget(self._cell(theme.money(int(row.get('sheets') or 0) *
                                              int(row.get('copies') or 1)), 110))
        line.addWidget(self._services_cell(row, names), 0)
        price = self._cell(theme.money(row.get('total') or 0), 130, gold=True)
        line.addWidget(price)
        return frame

    def _cell(self, text, width, gold=False):
        widget = QLabel(str(text))
        widget.setFixedWidth(width)
        widget.setAlignment(Qt.AlignRight | Qt.AlignVCenter | Qt.AlignAbsolute)
        color = theme.GOLD if gold else theme.TEXT
        weight = 'bold' if gold else 'normal'
        widget.setStyleSheet(f'font-size: {theme.fs(13)}px; color: {color}; font-weight: {weight};')
        return widget

    def _services_cell(self, row, names):
        holder = QWidget()
        holder.setFixedWidth(170)
        box = QHBoxLayout(holder)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        chips = []
        for key in ('spiral', 'press'):
            if int(row.get(key) or 0) > 0:
                chips.append(names.get(key) or key)
        if not chips:
            empty = QLabel('—')
            empty.setStyleSheet(f'color: {theme.DIM}; font-size: {theme.fs(12)}px;')
            box.addWidget(empty)
            box.addStretch(1)
            return holder
        for name in chips:
            tag = QLabel(name)
            tag.setObjectName('ServiceTag')
            tag.setAlignment(Qt.AlignCenter)
            box.addWidget(tag)
        box.addStretch(1)
        return holder

    # ------------------------------------------------------------------ تصدير
    def export_csv(self):
        rows = self.sales.rows(self.period)
        if not rows:
            QMessageBox.information(self, 'تصدير CSV', 'ما فيه طلبات بهذي الفترة.')
            return
        suggested = str(Path.home() / f'مبيعات-{self.period}-{datetime.now():%Y%m%d}.csv')
        target, _ = QFileDialog.getSaveFileName(self, 'احفظ ملف المبيعات', suggested,
                                                'CSV (*.csv)')
        if not target:
            return
        names = self._service_names()
        try:
            with open(target, 'w', encoding='utf-8-sig', newline='') as handle:
                writer = csv.writer(handle)
                writer.writerow(['التاريخ', 'الملف', 'الصفحات', 'الأوراق', 'النسخ',
                                 'الخدمات', 'الإجمالي'])
                for row in rows:
                    services = ' + '.join(names.get(key) or key
                                          for key in ('spiral', 'press')
                                          if int(row.get(key) or 0) > 0)
                    writer.writerow([row.get('at'), row.get('title'), row.get('pages'),
                                     row.get('sheets'), row.get('copies'), services,
                                     row.get('total')])
        except OSError as error:
            QMessageBox.warning(self, 'ما انحفظ', str(error))
            return
        QMessageBox.information(self, 'تصدير CSV', f'انحفظ الملف:\n{target}')

    # ------------------------------------------------------------------ العرض
    def open_over(self, parent):
        """تفتح الشاشة بمقاس النافذة الأم، بلا إطار."""
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        if parent is not None:
            self.resize(parent.size())
            self.move(parent.mapToGlobal(parent.rect().topLeft()))
        self.show()
        self.raise_()
        self.activateWindow()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)
