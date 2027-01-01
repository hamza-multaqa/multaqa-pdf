# -*- coding: utf-8 -*-
"""نافذة الطباعة: كل شي بمكان واحد — الطابعة، الورق، الوجهان، النطاق، والسعر."""
from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QProgressDialog, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout,
                               QWidget)

from .. import icons, printjob, theme
from ..doc import PdfError
from ..printjob import Cost, RangeError
from .widgets import Chip, Divider, Segmented, label

SIDES_OPTIONS = [
    ('single', 'وجه واحد'),
    ('duplex_long', 'وجهين — قلب طويل'),
    ('duplex_short', 'وجهين — قلب قصير'),
    ('manual', 'وجهين — قلب يدوي'),
]

RANGE_OPTIONS = [
    ('all', 'كل الصفحات'),
    ('current', 'الصفحة الحالية'),
    ('range', 'نطاق مخصص'),
]


class PrintDialog(QDialog):
    """يجمع خيارات الطباعة، يحسب السعر مباشرة، ويطبع ويسجّل الطلب."""

    printed = Signal(dict)

    def __init__(self, document, settings, sales, current_page=0, parent=None):
        super().__init__(parent)
        self.document = document
        self.settings = settings
        self.sales = sales
        self.current_page = current_page
        self.worker = None
        self.cost = Cost(0, 0, 0, 0, 1, 40, 0, True)
        self.setWindowTitle('طباعة')
        self.setObjectName('Root')
        self.setWindowFlag(Qt.WindowType.Dialog, True)
        self.setMinimumSize(1020, 760)
        self.setStyleSheet(theme.sheet() + f'QDialog {{ background: {theme.BG}; }}')
        self.setLayoutDirection(Qt.RightToLeft)
        self._build()
        self._load_defaults()
        self._refresh()

    # ------------------------------------------------------------------ بناء
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 14, 18, 16)
        outer.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        badge = QLabel()
        badge.setPixmap(icons.pixmap('print', 18, '#FFF3E6'))
        badge.setFixedSize(34, 34)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet(f'background: {theme.ACCENT}; border-radius: 12px;')
        head.addWidget(badge)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label('طباعة', 'H1'))
        self.subtitle = label('', 'Meta')
        titles.addWidget(self.subtitle)
        head.addLayout(titles)
        head.addStretch(1)
        close = QPushButton('إغلاق')
        close.setObjectName('Ghost')
        close.clicked.connect(self.reject)
        head.addWidget(close)
        outer.addLayout(head)

        body = QHBoxLayout()
        body.setSpacing(14)
        # الملخص على اليمين (أول ما تقع عليه العين)، والخيارات على اليسار
        body.addWidget(self._summary_panel())
        # عمود الخيارات داخل تمرير: إذا انفتحت «خيارات متقدمة» ما ينضغط المحتوى
        scroller = QScrollArea()
        scroller.setWidgetResizable(True)
        scroller.setFrameShape(QFrame.NoFrame)
        scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroller.setStyleSheet('QScrollArea { background: transparent; }'
                               ' QScrollArea > QWidget > QWidget { background: transparent; }')
        scroller.setWidget(self._options_panel())
        body.addWidget(scroller, 1)
        outer.addLayout(body, 1)

    def _options_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 16, 16, 16)
        box.setSpacing(12)

        # ١) الطابعة
        box.addWidget(label('الطابعة', 'FieldLabel'))
        self.printer_list = QListWidget()
        self.printer_list.setFixedHeight(120)
        self.printer_list.setIconSize(QSize(15, 15))
        self.printer_list.setStyleSheet(
            f'QListWidget {{ background: {theme.PANEL_2}; border: 1px solid {theme.EDGE_SOFT};'
            f' border-radius: 12px; padding: 4px; }}'
            f'QListWidget::item {{ padding: 6px 10px; border-radius: 9px; color: {theme.TEXT}; }}'
            f'QListWidget::item:hover {{ background: #241D1F; }}'
            f'QListWidget::item:selected {{ background: rgba(128,20,53,0.35);'
            f' border: 1px solid {theme.ACCENT_HOT}; }}')
        box.addWidget(self.printer_list)
        self.printer_note = label('', 'Meta')
        box.addWidget(self.printer_note)
        refresh_row = QHBoxLayout()
        refresh_row.addStretch(1)
        self.refresh_printers_button = QPushButton('تحديث القائمة')
        self.refresh_printers_button.setObjectName('Ghost')
        self.refresh_printers_button.clicked.connect(self._reload_printers)
        refresh_row.addWidget(self.refresh_printers_button)
        box.addLayout(refresh_row)

        # ٢) مقاس الورق + ٣) الوجهان
        box.addWidget(Divider())
        paper_grid = QGridLayout()
        paper_grid.setHorizontalSpacing(10)
        paper_grid.setVerticalSpacing(7)
        paper_grid.addWidget(label('مقاس الورق', 'FieldLabel'), 0, 0)
        paper_grid.addWidget(label('الطباعة على الوجهين', 'FieldLabel'), 0, 1)
        self.paper_box = QComboBox()
        self.paper_box.setMinimumWidth(130)
        paper_grid.addWidget(self.paper_box, 1, 0)
        self.sides = Segmented(SIDES_OPTIONS, 'duplex_long')
        self.sides.setMinimumHeight(32)
        paper_grid.addWidget(self.sides, 1, 1)
        paper_grid.setColumnStretch(0, 2)
        paper_grid.setColumnStretch(1, 3)
        box.addLayout(paper_grid)

        # ٤) نطاق الصفحات
        box.addWidget(label('نطاق الصفحات', 'FieldLabel'))
        self.range_mode = Segmented(RANGE_OPTIONS, 'all')
        box.addWidget(self.range_mode)
        range_row = QHBoxLayout()
        range_row.setSpacing(8)
        self.range_edit = QLineEdit()
        self.range_edit.setPlaceholderText('مثال: 1-5, 8, 11-')
        self.range_edit.setEnabled(False)
        range_row.addWidget(self.range_edit, 1)
        self.parity = QComboBox()
        self.parity.addItem('الكل', 'all')
        self.parity.addItem('الفردية فقط', 'odd')
        self.parity.addItem('الزوجية فقط', 'even')
        range_row.addWidget(self.parity)
        box.addLayout(range_row)

        # ٥) النسخ
        copies_row = QHBoxLayout()
        copies_row.setSpacing(10)
        copies_row.addWidget(label('عدد النسخ', 'FieldLabel'))
        self.copies = QSpinBox()
        self.copies.setRange(1, 500)
        self.copies.setValue(1)
        self.copies.setMinimumWidth(90)
        copies_row.addWidget(self.copies)
        copies_row.addStretch(1)
        box.addLayout(copies_row)

        # خدمات المكتبة الإضافية: كروت بحدّ ذهبي، كل خدمة كرت
        box.addWidget(Divider())
        box.addWidget(label('خدمات المكتبة الإضافية (تُضاف تلقائياً للفاتورة)', 'FieldLabel'))
        services_row = QHBoxLayout()
        services_row.setSpacing(10)
        self.service_boxes = {}
        self.service_cards = {}
        for key, name, price in printjob.SERVICES:
            card = QFrame()
            card.setObjectName('ServiceCard')
            card.setProperty('chosen', False)
            card_layout = QHBoxLayout(card)
            card_layout.setContentsMargins(12, 8, 12, 8)
            card_layout.setSpacing(9)
            mark = QCheckBox()
            mark.setObjectName('ServiceCheck')
            mark.toggled.connect(self._refresh)
            mark.toggled.connect(lambda checked, widget=card: self._service_toggled(widget, checked))
            self.service_boxes[key] = mark
            name_label = label(name, 'ServiceName')
            price_label = label(f'{price:,}', 'ServicePrice')
            card_layout.addWidget(mark)
            card_layout.addWidget(name_label)
            card_layout.addStretch(1)
            card_layout.addWidget(price_label)
            self.service_cards[key] = card
            services_row.addWidget(card, 1)
        box.addLayout(services_row)

        # خيارات متقدمة: مطوية، وتتذكر حالتها
        box.addWidget(Divider())
        self.advanced_toggle = QPushButton()
        self.advanced_toggle.setObjectName('Ghost')
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setMinimumHeight(32)
        self.advanced_toggle.toggled.connect(self._toggle_advanced)
        box.addWidget(self.advanced_toggle)

        self.advanced = QWidget()
        advanced_box = QVBoxLayout(self.advanced)
        advanced_box.setContentsMargins(0, 0, 0, 0)
        advanced_box.setSpacing(8)

        orientation_row = QHBoxLayout()
        orientation_row.setSpacing(10)
        orientation_row.addWidget(label('الاتجاه', 'FieldLabel'))
        self.orientation = Segmented([('portrait', 'عمودي'), ('landscape', 'أفقي')], 'portrait')
        self.orientation.setMinimumHeight(32)
        orientation_row.addWidget(self.orientation, 1)
        advanced_box.addLayout(orientation_row)

        ink_grid = QGridLayout()
        ink_grid.setHorizontalSpacing(10)
        ink_grid.setVerticalSpacing(6)
        ink_grid.addWidget(label('نوع الحبر', 'FieldLabel'), 0, 0)
        ink_grid.addWidget(label('سعر الملون', 'FieldLabel'), 0, 1)
        ink_grid.addWidget(label('سعر الورقة', 'FieldLabel'), 0, 2)
        self.ink = Segmented(printjob.INK_OPTIONS, 'black')
        self.ink.setMinimumHeight(32)
        ink_grid.addWidget(self.ink, 1, 0)
        self.colour_rate = QSpinBox()
        self.colour_rate.setRange(0, 100000)
        self.colour_rate.setSingleStep(5)
        self.colour_rate.setSuffix(' د.ع')
        self.colour_rate.setValue(printjob.COLOUR_RATE_DEFAULT)
        self.colour_rate.setEnabled(False)
        self.colour_rate.setMinimumWidth(95)
        ink_grid.addWidget(self.colour_rate, 1, 1)
        self.rate = QSpinBox()
        self.rate.setRange(0, 100000)
        self.rate.setSingleStep(5)
        self.rate.setSuffix(' د.ع')
        self.rate.setFixedWidth(110)
        ink_grid.addWidget(self.rate, 1, 2)
        ink_grid.setColumnStretch(0, 2)
        ink_grid.setColumnStretch(1, 2)
        ink_grid.setColumnStretch(2, 2)
        advanced_box.addLayout(ink_grid)
        self.ink_note = label('', 'Meta')
        advanced_box.addWidget(self.ink_note)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        grid.addWidget(label('صفحات بالورقة', 'FieldLabel'), 0, 0)
        grid.addWidget(label('جودة الطباعة', 'FieldLabel'), 0, 1)
        self.per_sheet = QComboBox()
        self.per_sheet.addItem('صفحة واحدة', 1)
        self.per_sheet.addItem('صفحتان (2-up)', 2)
        self.per_sheet.setMinimumWidth(130)
        grid.addWidget(self.per_sheet, 1, 0)
        self.quality = QComboBox()
        self.quality.addItem('عالية (300)', 300)
        self.quality.addItem('اقتصادية (200)', 200)
        self.quality.addItem('أعلى (400)', 400)
        self.quality.setMinimumWidth(130)
        grid.addWidget(self.quality, 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        advanced_box.addLayout(grid)

        options_row = QHBoxLayout()
        options_row.setSpacing(14)
        self.booklet = QCheckBox('كتيّب (A5 على A4، خياطة وسطية)')
        self.auto_rotate = QCheckBox('تدوير الصفحات تلقائياً')
        self.auto_rotate.setChecked(True)
        self.reverse = QCheckBox('ترتيب معكوس')
        options_row.addWidget(self.booklet)
        options_row.addWidget(self.auto_rotate)
        options_row.addWidget(self.reverse)
        options_row.addStretch(1)
        advanced_box.addLayout(options_row)

        box.addWidget(self.advanced)
        box.addStretch(1)
        return panel

    def _service_toggled(self, card, checked):
        """الكرت المختار: خلفية أفتح وحدّ ذهبي ونص أوضح — مثل رسمه."""
        card.setProperty('chosen', bool(checked))
        card.style().unpolish(card)
        card.style().polish(card)

    def _toggle_advanced(self, opened):
        self.advanced.setVisible(bool(opened))
        self.advanced_toggle.setText('خيارات متقدمة  ▾' if opened else 'خيارات متقدمة  ▸')
        try:
            self.settings.set('advanced_open', bool(opened))
        except Exception:
            pass

    def _summary_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        panel.setFixedWidth(330)
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(10)

        box.addWidget(label('ملخص الطباعة', 'Section'))
        self.doc_name = label('', 'DocName', wrap=True)
        box.addWidget(self.doc_name)
        self.doc_meta = label('', 'Meta')
        box.addWidget(self.doc_meta)

        # معاينة الورقة الفعلية: الوجه الأمامي والخلفي جنب بعض
        box.addWidget(label('معاينة الورقة الفعلية', 'FieldLabel'))
        sheets_row = QHBoxLayout()
        sheets_row.setSpacing(10)
        self.preview_front = QLabel()
        self.preview_back = QLabel()
        for caption, holder in (('الوجه الأمامي', self.preview_front),
                                ('الوجه الخلفي', self.preview_back)):
            column = QVBoxLayout()
            column.setSpacing(4)
            holder.setFixedSize(96, 126)
            holder.setAlignment(Qt.AlignCenter)
            holder.setStyleSheet(
                f'background: {theme.PANEL_2}; border: 1px solid {theme.EDGE_SOFT};'
                f' border-radius: 8px;')
            column.addWidget(holder, 0, Qt.AlignHCenter)
            note = label(caption, 'Meta')
            note.setAlignment(Qt.AlignHCenter)
            column.addWidget(note)
            sheets_row.addLayout(column)
        sheets_row.addStretch(1)
        box.addLayout(sheets_row)

        self.summary = QGridLayout()
        self.summary.setHorizontalSpacing(12)
        self.summary.setVerticalSpacing(9)
        self.summary.setColumnMinimumWidth(0, 120)
        box.addLayout(self.summary)
        self.summary_rows = {}
        self._service_row_widgets = {}
        for row, (key, title) in enumerate([
                ('charged', 'الأوراق المحسوبة'),
                ('spiral', 'سبايرول'), ('press', 'كبس')]):
            name = label(title, 'Meta')
            value = label('—', 'Num')
            value.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self.summary.addWidget(name, row, 0)
            self.summary.addWidget(value, row, 1)
            self.summary_rows[key] = value
            if key in printjob.SERVICE_PRICES:
                self._service_row_widgets[key] = (name, value)
                name.setVisible(False)
                value.setVisible(False)

        box.addWidget(Divider())
        total_row = QHBoxLayout()
        total_row.addWidget(label('الإجمالي النهائي', 'FieldLabel'))
        total_row.addStretch(1)
        self.total_label = label('0', 'BigPrice')
        currency = label('د.ع', 'Meta')
        total_row.addWidget(self.total_label)
        total_row.addWidget(currency, 0, Qt.AlignBottom)
        box.addLayout(total_row)
        self.note = label('يتسجل الطلب كعملية بيع في سجل المبيعات', 'Meta')
        box.addWidget(self.note)
        box.addStretch(1)

        self.print_button = QPushButton('ابدأ الطباعة وتسجيل البيع')
        self.print_button.setObjectName('Primary')
        self.print_button.setIcon(icons.icon('print', 17, '#FFF3E6'))
        self.print_button.setIconSize(QSize(17, 17))
        self.print_button.setMinimumHeight(44)
        self.print_button.clicked.connect(self._print)
        box.addWidget(self.print_button)

        cancel = QPushButton('إلغاء')
        cancel.setObjectName('Ghost')
        cancel.setMinimumHeight(38)
        cancel.clicked.connect(self.reject)
        box.addWidget(cancel)
        return panel

    # ------------------------------------------------------------- التهيئة
    def _load_defaults(self):
        self.subtitle.setText(f'{self.document.title()} · {self.document.page_count()} صفحة')
        self.doc_name.setText(self.document.title())
        self.doc_meta.setText(f'{self.document.page_count()} صفحة · A4')

        printers = printjob.available_printers()
        self._has_printers = bool(printers)
        wanted = self.settings.get('printer') or printjob.default_printer()
        default_name = printjob.default_printer()
        for name in printers:
            label_text = name + ('  ·  الافتراضية' if name == default_name else '')
            item = QListWidgetItem(label_text)
            item.setData(Qt.UserRole, name)
            item.setIcon(icons.icon('print', 15, theme.MUTED))
            self.printer_list.addItem(item)
            if name == wanted:
                self.printer_list.setCurrentItem(item)
        if printers and self.printer_list.currentRow() < 0:
            self.printer_list.setCurrentRow(0)
        if not printers:
            item = QListWidgetItem('ما لكيت طابعة مثبتة')
            self.printer_list.addItem(item)
            self.printer_note.setText('وصل طابعة وشغّلها، بعدين افتح النافذة من جديد.')
            self.print_button.setEnabled(False)

        self.paper_box.clear()
        for name in printjob.paper_sizes_for(self._printer_name() if printers else ''):
            self.paper_box.addItem(name)
        paper = self.settings.get('paper') or 'A4'
        index = self.paper_box.findText(paper)
        if index >= 0:
            self.paper_box.setCurrentIndex(index)

        self.rate.setValue(int(self.settings.get('price_per_sheet') or 40))
        self.colour_rate.setValue(int(self.settings.get('colour_rate') or printjob.COLOUR_RATE_DEFAULT))
        ink = self.settings.get('ink') or 'black'
        self.ink.set_value(ink)
        self.colour_rate.setEnabled(ink == 'colour')
        copies = 1
        self.copies.setValue(copies)
        per = int(self.settings.get('pages_per_sheet') or 2)
        self.per_sheet.setCurrentIndex(0 if per == 1 else 1)
        sides = self.settings.get('sides') or 'duplex_long'
        self.sides.set_value(sides)
        quality = int(self.settings.get('quality_dpi') or 300)
        q_index = self.quality.findData(quality)
        if q_index >= 0:
            self.quality.setCurrentIndex(q_index)

        opened = bool(self.settings.get('advanced_open'))
        self.advanced_toggle.blockSignals(True)
        self.advanced_toggle.setChecked(opened)
        self.advanced_toggle.blockSignals(False)
        self._toggle_advanced(opened)

        self.printer_list.currentRowChanged.connect(self._printer_changed)
        self.ink.changed.connect(self._ink_changed)
        self.colour_rate.valueChanged.connect(self._refresh)
        self.paper_box.currentTextChanged.connect(self._refresh)
        self.orientation.changed.connect(self._refresh)
        self.sides.changed.connect(self._refresh)
        self.range_mode.changed.connect(self._range_mode_changed)
        self.range_edit.textChanged.connect(self._refresh)
        self.parity.currentIndexChanged.connect(self._refresh)
        self.reverse.toggled.connect(self._refresh)
        self.per_sheet.currentIndexChanged.connect(self._refresh)
        self.copies.valueChanged.connect(self._refresh)
        self.quality.currentIndexChanged.connect(self._refresh)
        self.booklet.toggled.connect(self._refresh)

        self.auto_rotate.toggled.connect(self._refresh)
        self.rate.valueChanged.connect(self._refresh)

    def _printer_name(self):
        item = self.printer_list.currentItem()
        if item is None:
            return ''
        return item.data(Qt.UserRole) or item.text()

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, '_shown_once', False):
            self._shown_once = True
            self._reload_printers()

    def _reload_printers(self):
        """يعيد قراءة طابعات ويندوز: طابعة تُضاف بعد فتح البرنامج تظهر هنا."""
        current = self._printer_name()
        printers = printjob.available_printers()
        self._has_printers = bool(printers)
        default_name = printjob.default_printer()
        wanted = current if current in printers else (self.settings.get('printer')
                                                      or default_name)
        self.printer_list.blockSignals(True)
        self.printer_list.clear()
        for name in printers:
            text = name + ('  ·  الافتراضية' if name == default_name else '')
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, name)
            item.setIcon(icons.icon('print', 15, theme.MUTED))
            self.printer_list.addItem(item)
            if name == wanted:
                self.printer_list.setCurrentItem(item)
        self.printer_list.blockSignals(False)
        if printers and self.printer_list.currentRow() < 0:
            self.printer_list.setCurrentRow(0)
        if not printers:
            self.printer_list.addItem('ما لكيت طابعة مثبتة')
            self.printer_note.setText('وصل طابعة وشغّلها، بعدين اضغط «تحديث القائمة».')
        else:
            self.printer_note.setText(f'{len(printers)} طابعة مثبتة')
        self.printer_list.setEnabled(bool(printers))
        self._refresh()

    def _printer_changed(self, row):
        name = self._printer_name() if row >= 0 else ''
        current = self.paper_box.currentText()
        self.paper_box.blockSignals(True)
        self.paper_box.clear()
        for size in printjob.paper_sizes_for(name):
            self.paper_box.addItem(size)
        index = self.paper_box.findText(current)
        self.paper_box.setCurrentIndex(max(0, index))
        self.paper_box.blockSignals(False)
        self._refresh()

    def _range_mode_changed(self, mode):
        self.range_edit.setEnabled(mode == 'range')
        if mode == 'range' and not self.range_edit.text():
            self.range_edit.setText(f'1-{min(24, self.document.page_count())}')
            self.range_edit.setFocus()
        self._refresh()

    # ------------------------------------------------------------- الحسابات
    def _selected_pages(self):
        mode = self.range_mode.value() or 'all'
        parity = self.parity.currentData() or 'all'
        try:
            return printjob.select_pages(self.document.page_count(), mode,
                                         self.range_edit.text(), parity,
                                         self.reverse.isChecked(), self.current_page)
        except RangeError:
            return []

    def _refresh(self):
        pages = self._selected_pages()
        per = self.per_sheet.currentData() or 2
        booklet = self.booklet.isChecked()
        sides_key = self.sides.value() or 'single'
        duplex = sides_key != 'single'
        cost = printjob.estimate(len(pages), 1 if booklet else per, self.copies.value(),
                                 self.rate.value(), duplex, booklet,
                                 services={key: widget.isChecked()
                                           for key, widget in self.service_boxes.items()},
                                 ink=self.ink.value() or 'black',
                                 colour_rate=self.colour_rate.value())
        self.cost = cost
        sides = printjob.build_sides(pages, 1 if booklet else per, booklet)
        self._sides = sides
        self._pages = pages

        self.doc_meta.setText(
            f'{self.document.page_count()} صفحة · {self.paper_box.currentText()} · '
            f'{dict(SIDES_OPTIONS).get(sides_key, "—")}')
        self.summary_rows['charged'].setText(f'{cost.charged} ورقة')
        for key in ('spiral', 'press'):
            chosen = self.service_boxes[key].isChecked()
            row_name, row_value = self._service_row_widgets[key]
            row_name.setVisible(chosen)
            row_value.setVisible(chosen)
            row_value.setText(f'{getattr(cost, key):,} د.ع')
        self.total_label.setText(f'{cost.total:,}')

        error = ''
        if not pages:
            error = 'النطاق ما فيه صفحات — صحّح النطاق.'
        self.print_button.setEnabled(not error and getattr(self, '_has_printers', False))
        hint = self._colour_hint()
        if hint:
            self.ink_note.setText(hint)
        rule = ('الورقة بوجهين = صفحتين · ' if duplex else 'الورقة بوجه واحد = صفحة · ')
        self.note.setText(error or rule + 'يتسجل الطلب كعملية بيع في سجل المبيعات')

        if sides:
            QTimer.singleShot(0, lambda: self._draw_previews(sides))
        else:
            self.preview_front.clear()
            self.preview_back.clear()

    def _ink_changed(self, mode):
        colour = mode == 'colour'
        self.colour_rate.setEnabled(colour)
        self._refresh()

    def _colour_hint(self):
        """هل الصفحة الحالية فيها لون؟ معلومة له، ما تغيّر السعر لحالها."""
        if self.document is None:
            return ''
        page = max(0, min(self.document.page_count() - 1, self.current_page))
        try:
            coloured = printjob.page_has_colour(self.document, page)
        except Exception:
            return ''
        where = f'الصفحة {page + 1}'
        return f'{where}: فيها ألوان — يمكن تسعيرها ملون.' if coloured else f'{where}: أسود.'

    def _draw_previews(self, sides):
        """الوجه الأمامي والخلفي: الوجه الأول والوجه اللي بعده."""
        for holder, side in ((self.preview_front, sides[0] if sides else None),
                             (self.preview_back, sides[1] if len(sides) > 1 else None)):
            if not side:
                holder.clear()
                continue
            try:
                image = printjob.preview_sheet(self.document, side, width=150,
                                               auto_rotate=self.auto_rotate.isChecked())
            except Exception:
                holder.clear()
                continue
            if image.isNull():
                holder.clear()
                continue
            holder.setPixmap(QPixmap.fromImage(image).scaled(
                92, 122, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    # -------------------------------------------------------------- الطباعة
    def _print(self):
        if not self._pages:
            QMessageBox.warning(self, 'طباعة', 'النطاق ما فيه صفحات.')
            return
        sides = list(self._sides)
        if not sides:
            return
        manual = self.sides.value() == 'manual'
        self.settings.set('price_per_sheet', self.rate.value())
        self.settings.set('paper', self.paper_box.currentText())
        self.settings.set('pages_per_sheet', self.per_sheet.currentData() or 2)
        self.settings.set('sides', self.sides.value() or 'single')
        self.settings.set('quality_dpi', self.quality.currentData() or 300)
        self.settings.set('ink', self.ink.value() or 'black')
        self.settings.set('colour_rate', self.colour_rate.value())
        if self._printer_name():
            self.settings.set('printer', self._printer_name())

        passes = [sides]
        if manual:
            passes = [sides[0::2], list(reversed(sides[1::2]))]
        self._run_passes(passes, 0)

    def _run_passes(self, passes, index):
        if index >= len(passes):
            self._finish_ok()
            return
        if index == 1:
            QMessageBox.information(
                self, 'قلب الأوراق',
                'خلصنا الأوجه الأولى.\n\nاقلب كومة الورق وحطّها بالدرج، بعدين اضغط «موافق» '
                'حتى نطبع الأوجه الثانية.')
        self._print_pass(passes[index], lambda: self._run_passes(passes, index + 1))

    def _print_pass(self, sides, done):
        total = len(sides)
        progress = QProgressDialog(f'جاري الطباعة… 0 من {total}', 'إلغاء', 0, total, self)
        progress.setWindowTitle('طباعة')
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)
        progress.setMinimumWidth(420)
        progress.setStyleSheet(theme.sheet())
        progress.setLayoutDirection(Qt.RightToLeft)
        worker = printjob.PrintWorker(
            self.document, sides,
            self._printer_name(),
            self.paper_box.currentText(), self.orientation.value() == 'landscape',
            self.sides.value() or 'single', self.copies.value(),
            auto_rotate=self.auto_rotate.isChecked())
        self.worker = worker

        def on_progress(done_count, count):
            progress.setMaximum(count)
            progress.setValue(done_count)
            progress.setLabelText(f'جاري الطباعة… {done_count} من {count}')

        worker.progress.connect(on_progress)
        worker.failed.connect(lambda message: (progress.close(), self._fail(message)))
        worker.finished_ok.connect(lambda ok: (progress.close(), done() if ok else None))
        progress.canceled.connect(worker.cancel)
        worker.start()

    def _fail(self, message):
        self._failed = message
        QMessageBox.critical(self, 'الطباعة ما كمّلت', message)

    def _finish_ok(self):
        record = {
            'title': self.document.title(),
            'pages': len(self._pages),
            'sheets': self.cost.charged,
            'copies': self.cost.copies,
            'unit_price': self.cost.rate,
            'total': self.cost.total,
            'mode': self.sides.value() or 'single',
            'paper': self.paper_box.currentText(),
            'printer': self._printer_name(),
            'file': self.document.path,
            'spiral': self.cost.spiral,
            'press': self.cost.press,
            'ink': self.cost.ink,
        }
        self.sales.log(record['title'], record['pages'], record['sheets'], record['copies'],
                       record['unit_price'], record['total'], mode=record['mode'],
                       paper=record['paper'], printer=record['printer'], file=record['file'],
                       spiral=record['spiral'], press=record['press'], ink=record['ink'])
        self.printed.emit(record)
        self.accept()

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancel()
        super().closeEvent(event)
