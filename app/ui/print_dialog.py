# -*- coding: utf-8 -*-
"""نافذة الطباعة: كل شي بمكان واحد — الطابعة، الورق، الوجهان، النطاق، والسعر.

الشاشة من التصميم المعتمد: الخيارات على اليمين والملخص على اليسار.
"""
from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QMenu, QMessageBox, QProgressDialog,
                               QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from .. import icons, mediatype, printjob, theme
from ..printjob import Cost, RangeError
from .widgets import Combo, Divider, Segmented, label

SIDES_OPTIONS = [
    ('duplex_long', 'Two-sided (long edge)'),
    ('duplex_short', 'Two-sided (short edge)'),
    ('single', 'One-sided'),
    ('manual', 'Two-sided (manual)'),
]

RANGE_OPTIONS = [
    ('all', 'كل الصفحات'),
    ('current', 'الصفحة الحالية'),
    ('range', 'نطاق مخصص'),
]

QUALITY_OPTIONS = [('400', 'Best (400 dpi)'), ('300', 'High (300 dpi)'), ('200', 'Normal (200 dpi)')]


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
        self.services = [item for item in settings.services() if item.get('enabled', True)]
        self.setWindowTitle('طباعة')
        self.setObjectName('Root')
        self.setWindowFlag(Qt.WindowType.Dialog, True)
        self.setMinimumSize(1000, 700)
        self.setStyleSheet(theme.sheet())
        # قيم القوائم بهذي الشاشة: خط أكبر وأبيض واضح — كانت ١٢ كريمي على الداكن
        # فكانت صعبة القراية. النطاق هذي الشاشة بس، وباقي الشاشات ما تتغيّر.
        value_size = theme.fs(15)
        self.setStyleSheet(theme.sheet() + f"""
        QComboBox#Combo, QComboBox {{ color: #FFFFFF; font-size: {value_size}px; }}
        QComboBox#Combo QAbstractItemView, QComboBox QAbstractItemView {{
            color: #FFFFFF; font-size: {value_size}px;
        }}
        """)
        self.setLayoutDirection(Qt.RightToLeft)
        self._build()
        self._load_defaults()
        self._refresh()

    # ------------------------------------------------------------------ بناء
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(theme.WINDOW_MARGIN, theme.WINDOW_MARGIN,
                                 theme.WINDOW_MARGIN, theme.WINDOW_MARGIN)
        outer.setSpacing(theme.SPACE_MD)
        outer.addLayout(self._header())

        body = QHBoxLayout()
        body.setSpacing(theme.SPACE_MD)
        # الخيارات على اليمين (أول ما تقع عليه العين)، والملخص على اليسار
        scroller = QScrollArea()
        scroller.setWidgetResizable(True)
        scroller.setFrameShape(QFrame.NoFrame)
        scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroller.setWidget(self._options_panel())
        body.addWidget(scroller, 1)
        body.addWidget(self._summary_panel())
        outer.addLayout(body, 1)

    def _header(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        badge = QLabel()
        badge.setFixedSize(44, 44)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(icons.pixmap('print', 22, theme.ICON))
        badge.setStyleSheet(f'background: {theme.GRAD_BADGE}; border: 1px solid'
                            f' rgba(233,185,73,0.42); border-radius: 14px;')
        row.addWidget(badge)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label('طباعة', 'ScreenTitle'))
        self.subtitle = label('', 'Meta')
        titles.addWidget(self.subtitle)
        row.addLayout(titles)
        row.addStretch(1)
        close = QPushButton('إغلاق')
        close.setObjectName('Outline')
        close.setMinimumHeight(38)
        close.clicked.connect(self.reject)
        row.addWidget(close)
        return row

    def _field(self, text):
        widget = label(text, 'FieldLabel')
        widget.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        return widget

    def _options_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        box = QVBoxLayout(panel)
        box.setContentsMargins(theme.SPACE_LG, theme.SPACE_MD,
                               theme.SPACE_LG, theme.SPACE_MD)
        box.setSpacing(6)

        # ١) الطابعة: بطاقة الماكينة المثبتة، والاختيار من قائمة عند الضغط
        self.printer_card = QFrame()
        self.printer_card.setObjectName('Inset')
        self.printer_card.setCursor(Qt.PointingHandCursor)
        self.printer_card.setMinimumHeight(72)
        card_row = QHBoxLayout(self.printer_card)
        card_row.setContentsMargins(16, 10, 16, 10)
        card_row.setSpacing(12)
        mark = QLabel()
        mark.setPixmap(icons.pixmap('print', 22, theme.ICON))
        mark.setFixedSize(26, 26)
        card_row.addWidget(mark)
        printer_text = QVBoxLayout()
        printer_text.setSpacing(2)
        self.printer_title = label('ماكينة طباعة مثبتة', 'Body')
        self.printer_title.setStyleSheet(
            f'font-size: {theme.fs(14)}px; font-weight: bold; color: {theme.TEXT};')
        self.printer_title.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        self.printer_note = label('', 'Meta')
        self.printer_note.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        printer_text.addWidget(self.printer_title)
        printer_text.addWidget(self.printer_note)
        card_row.addLayout(printer_text)
        card_row.addStretch(1)
        self.refresh_printers_button = QPushButton('تحديث القائمة')
        self.refresh_printers_button.setObjectName('Outline')
        self.refresh_printers_button.setMinimumHeight(36)
        self.refresh_printers_button.clicked.connect(self._reload_printers)
        card_row.addWidget(self.refresh_printers_button)
        box.addWidget(self.printer_card)

        # ٤) نطاق الصفحات
        box.addWidget(self._field('نطاق الصفحات'))
        self.range_mode = Segmented(RANGE_OPTIONS, 'all')
        self.range_mode.set_compact()
        self.range_mode.setMinimumHeight(40)
        self.range_mode.changed.connect(self._range_mode_changed)
        box.addWidget(self.range_mode)
        range_row = QHBoxLayout()
        range_row.setSpacing(theme.SPACE_SM)
        self.range_edit = QLineEdit()
        self.range_edit.setPlaceholderText('مثال: 1-5، 8، 11')
        self.range_edit.setEnabled(False)
        self.range_edit.setMinimumHeight(38)
        self.range_edit.textChanged.connect(self._refresh)
        range_row.addWidget(self.range_edit, 1)
        self.parity = QComboBox()
        self.parity.addItem('كل الصفحات', 'all')
        self.parity.addItem('الفردية فقط', 'odd')
        self.parity.addItem('الزوجية فقط', 'even')
        self.parity.setFixedWidth(150)
        self.parity.setMinimumHeight(38)
        self.parity.currentIndexChanged.connect(self._refresh)
        self.range_apply = QPushButton('الحل')
        self.range_apply.setObjectName('Seg')
        self.range_apply.setMinimumHeight(38)
        self.range_apply.setFixedWidth(80)
        self.range_apply.clicked.connect(self._apply_range)
        range_row.addWidget(self.range_apply)
        box.addLayout(range_row)

        # ٥) عدد النسخ: عدّاد − رقم +
        box.addWidget(self._field('عدد النسخ'))
        copies_row = QHBoxLayout()
        copies_row.setSpacing(theme.SPACE_SM)
        note = label('النسخ تُضاف إلى نفس الطلب', 'Meta')
        stepper = QFrame()
        stepper.setObjectName('Inset')
        stepper.setFixedHeight(40)
        step_row = QHBoxLayout(stepper)
        step_row.setContentsMargins(4, 2, 4, 2)
        step_row.setSpacing(0)
        minus = QPushButton()
        minus.setObjectName('Ghost')
        minus.setFixedSize(32, 32)
        minus.setIcon(icons.icon('minus', 14, theme.TEXT))
        minus.setStyleSheet('QPushButton { background: transparent; border: none; }')
        minus.clicked.connect(lambda: self.copies.setValue(self.copies.value() - 1))
        self.copies = QSpinBox()
        self.copies.setRange(1, 500)
        self.copies.setValue(1)
        self.copies.setFixedSize(64, 32)
        self.copies.setAlignment(Qt.AlignCenter)
        self.copies.setButtonSymbols(QSpinBox.NoButtons)
        self.copies.setStyleSheet('QSpinBox { background: transparent; border: none;'
                                  ' font-size: {theme.fs(15)}px; }')
        self.copies.valueChanged.connect(self._refresh)
        plus = QPushButton()
        plus.setObjectName('Ghost')
        plus.setFixedSize(32, 32)
        plus.setIcon(icons.icon('plus', 14, theme.TEXT))
        plus.setStyleSheet('QPushButton { background: transparent; border: none; }')
        plus.clicked.connect(lambda: self.copies.setValue(self.copies.value() + 1))
        # من اليمين: + ثم الرقم ثم −
        step_row.addWidget(plus)
        step_row.addWidget(self.copies)
        step_row.addWidget(minus)
        copies_row.addWidget(stepper)
        copies_row.addStretch(1)
        copies_row.addWidget(note)
        box.addLayout(copies_row)

        # ٦) خدمات المكتبة: اسم وسعر من الإعدادات
        box.addWidget(self._field('خدمات إضافية (تُضاف تلقائياً للفاتورة)'))
        services_row = QHBoxLayout()
        services_row.setSpacing(theme.SPACE_MD)
        self.service_boxes = {}
        self.service_cards = {}
        for item in self.services:
            key = item['key']
            card = QFrame()
            card.setObjectName('ServiceCard')
            card.setProperty('chosen', False)
            card.setMinimumHeight(52)
            card_layout = QHBoxLayout(card)
            card_layout.setContentsMargins(14, 8, 14, 8)
            card_layout.setSpacing(10)
            mark = QCheckBox()
            mark.setObjectName('ServiceCheck')
            mark.toggled.connect(self._refresh)
            mark.toggled.connect(lambda checked, widget=card: self._service_toggled(widget, checked))
            self.service_boxes[key] = mark
            name_label = label(item['name'], 'ServiceName')
            price_label = label(f"{theme.money(item['price'])} د.ع", 'ServicePrice')
            card_layout.addWidget(mark)
            card_layout.addWidget(name_label)
            card_layout.addStretch(1)
            card_layout.addWidget(price_label)
            self.service_cards[key] = card
            services_row.addWidget(card, 1)
        if not self.services:
            empty = label('ما فيه خدمات مضافة — تضيفها من الإعدادات', 'Meta')
            services_row.addWidget(empty, 1)
        box.addLayout(services_row)

        # ٧) نوع الورق: ظاهر دايماً بالخيارات الرئيسية، فوق «إعدادات أكثر»
        #    (يعني فوق «مقاس الورق» مباشرة) حتى يوصل له بلا ما يفتح شي
        media_row = QHBoxLayout()
        media_row.setSpacing(theme.SPACE_SM)
        media_row.addWidget(self._field('نوع الورق'))
        self.media = Combo([(key, name) for key, name in mediatype.BASE_TYPES], 'plain')
        self.media.setMinimumHeight(38)
        self.media.setMinimumWidth(210)
        self.media.setMaximumWidth(240)
        self.media.changed.connect(self._refresh)
        media_row.addWidget(self.media)
        media_row.addStretch(1)
        box.addLayout(media_row)

        # ٨) إعدادات أكثر: الورق والصفحات والجودة والقياس والوجهين ونافذة النظام
        self.more_toggle = QPushButton()
        self.more_toggle.setObjectName('Ghost')
        self.more_toggle.setCheckable(True)
        self.more_toggle.setChecked(True)
        self.more_toggle.setMinimumHeight(36)
        more_row = QHBoxLayout(self.more_toggle)
        more_row.setContentsMargins(16, 0, 16, 0)
        more_row.setSpacing(8)
        self.more_chevron = QLabel()
        self.more_chevron.setPixmap(icons.pixmap('prev', 14, theme.MUTED))
        more_row.addWidget(self.more_chevron)
        more_row.addStretch(1)
        more_row.addWidget(label('إعدادات أكثر', 'Body'))
        self.more_toggle.toggled.connect(self._toggle_more)
        box.addWidget(self.more_toggle)

        self.more = QFrame()
        self.more.setObjectName('Inset')
        more_box = QVBoxLayout(self.more)
        more_box.setContentsMargins(14, 10, 14, 10)
        more_box.setSpacing(6)

        self.paper_sizes = []
        self.paper = Combo([('A4', 'A4')], 'A4')
        self.sides = Combo(SIDES_OPTIONS, 'duplex_long')
        self.quality = Combo(QUALITY_OPTIONS, '300')
        self.per_sheet = Combo([('1', '1'), ('2', '2')], '1')
        self.scale = Combo(printjob.SCALE_OPTIONS, 'default')
        self.scale_percent = QSpinBox()
        self.scale_percent.setRange(10, 400)
        self.scale_percent.setSuffix(' ٪')
        self.scale_percent.setValue(100)
        self.scale_percent.setMinimumHeight(36)
        self.scale_percent.setFixedWidth(210)
        self.scale_percent.setEnabled(False)
        for widget in (self.paper, self.sides, self.quality, self.per_sheet, self.scale):
            widget.setMinimumWidth(210)
            widget.changed.connect(self._refresh)
        self.scale.changed.connect(self._scale_changed)
        self.scale_percent.valueChanged.connect(self._refresh)

        more_grid = QGridLayout()
        more_grid.setHorizontalSpacing(theme.SPACE_MD)
        more_grid.setVerticalSpacing(6)
        rows = [('مقاس الورق', self.paper),
                ('صفحات بالورقة', self.per_sheet),
                ('الجودة', self.quality),
                ('القياس', self.scale),
                ('نسبة القياس', self.scale_percent),
                ('على الوجهين', self.sides)]
        for position, (title, widget) in enumerate(rows):
            field = self._field(title)
            field.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
            widget.setMaximumWidth(240)
            more_grid.addWidget(field, position, 0)
            more_grid.addWidget(widget, position, 1)
        more_grid.setColumnStretch(0, 1)
        more_grid.setColumnStretch(1, 0)
        more_box.addLayout(more_grid)
        self.scale_label = more_grid.itemAtPosition(4, 0).widget()
        self.scale_percent.setVisible(False)
        self.scale_label.setVisible(False)

        self.system_button = QPushButton('طباعة بنافذة النظام')
        self.system_button.setObjectName('Outline')
        self.system_button.setMinimumHeight(38)
        self.system_button.setIcon(icons.icon('print', 16, theme.ICON))
        self.system_button.setToolTip('Ctrl + Shift + P')
        self.system_button.clicked.connect(self._print_system)
        # الاختصار نفسه اللي مكتوب جنب الزر
        self.system_shortcut = QShortcut(QKeySequence('Ctrl+Shift+P'), self)
        self.system_shortcut.activated.connect(self._print_system)
        system_row = QHBoxLayout()
        system_row.setSpacing(theme.SPACE_SM)
        system_row.addWidget(self.system_button)
        system_row.addWidget(label('Ctrl + Shift + P', 'Meta'))
        system_row.addStretch(1)
        more_box.addLayout(system_row)
        box.addWidget(self.more)

        # ٨) خيارات متقدمة: مطوية، وتتذكر حالتها
        self.advanced_toggle = QPushButton()
        self.advanced_toggle.setObjectName('Ghost')
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setMinimumHeight(36)
        toggle_row = QHBoxLayout(self.advanced_toggle)
        toggle_row.setContentsMargins(16, 0, 16, 0)
        toggle_row.setSpacing(8)
        self.advanced_chevron = QLabel()
        self.advanced_chevron.setPixmap(icons.pixmap('prev', 14, theme.MUTED))
        toggle_row.addWidget(self.advanced_chevron)
        toggle_row.addStretch(1)
        toggle_row.addWidget(label('خيارات متقدمة', 'Body'))
        self.advanced_toggle.toggled.connect(self._toggle_advanced)
        box.addWidget(self.advanced_toggle)

        self.advanced = QFrame()
        self.advanced.setObjectName('Inset')
        advanced_box = QVBoxLayout(self.advanced)
        advanced_box.setContentsMargins(14, 10, 14, 10)
        advanced_box.setSpacing(6)

        price_grid = QGridLayout()
        price_grid.setHorizontalSpacing(theme.SPACE_MD)
        price_grid.setVerticalSpacing(6)
        price_grid.addWidget(self._field('سعر الورقة'), 0, 0)
        self.rate = QSpinBox()
        self.rate.setRange(0, 100000)
        self.rate.setSingleStep(5)
        self.rate.setSuffix(' د.ع')
        self.rate.setMinimumHeight(38)
        price_grid.addWidget(self.rate, 1, 0)
        price_grid.setColumnStretch(0, 1)
        advanced_box.addLayout(price_grid)

        row2 = QGridLayout()
        row2.setHorizontalSpacing(theme.SPACE_MD)
        row2.setVerticalSpacing(6)
        row2.addWidget(self._field('اتجاه الصفحة'), 0, 0)
        row2.addWidget(self._field('أوجه الصفحات'), 0, 1)
        self.orientation = Segmented([('portrait', 'عمودي'), ('landscape', 'أفقي')], 'portrait')
        self.orientation.setMinimumHeight(38)
        row2.addWidget(self.orientation, 1, 0)
        row2.addWidget(self.parity, 1, 1)
        row2.setColumnStretch(0, 1)
        row2.setColumnStretch(1, 1)
        advanced_box.addLayout(row2)

        options_row = QHBoxLayout()
        options_row.setSpacing(theme.SPACE_LG)
        self.booklet = QCheckBox('كتيّب (A5 على A4، خياطة وسطية)')
        self.auto_rotate = QCheckBox('تدوير الصفحات تلقائياً')
        self.auto_rotate.setChecked(True)
        self.reverse = QCheckBox('ترتيب معكوس')
        for widget in (self.booklet, self.auto_rotate, self.reverse):
            options_row.addWidget(widget)
        options_row.addStretch(1)
        advanced_box.addLayout(options_row)


        box.addWidget(self.advanced)
        box.addStretch(1)

        self.printer_card.mousePressEvent = self._pick_printer
        return panel

    def _service_toggled(self, card, checked):
        """الكرت المختار: خلفية أفتح وحدّ ذهبي ونص أوضح — مثل رسمه."""
        card.setProperty('chosen', bool(checked))
        card.style().unpolish(card)
        card.style().polish(card)

    def _apply_range(self):
        text = (self.range_edit.text() or '').strip()
        if text:
            self.range_mode.set_value('custom')
        self._refresh()

    def _toggle_more(self, opened):
        self.more.setVisible(bool(opened))
        self.more_chevron.setPixmap(icons.pixmap('prev' if opened else 'next', 14, theme.MUTED))

    def _scale_changed(self, value):
        custom = value == 'custom'
        self.scale_percent.setVisible(custom)
        self.scale_label.setVisible(custom)
        self.scale_percent.setEnabled(custom)
        self._refresh()

    def _scale_mode(self):
        return self.scale.value() or 'default'

    def _scale_value(self):
        return int(self.scale_percent.value() or 100)

    def _quality_dpi(self):
        """كثافة رسم الوجه المختارة بالجودة (200/300/400 نقطة بالإنش)."""
        try:
            return max(72, min(600, int(self.quality.value() or 300)))
        except (TypeError, ValueError):
            return 300

    def _print_system(self):
        """طباعة بنافذة النظام: نختار الطابعة وإعداداتها من نافذة ويندوز نفسها."""
        if not self._sides:
            QMessageBox.warning(self, 'طباعة', 'النطاق ما فيه صفحات.')
            return
        if not self._printer:
            QMessageBox.warning(self, 'طباعة', 'ما لكيت طابعة مثبتة — وصل طابعة وشغّلها.')
            return
        from PySide6.QtPrintSupport import QPrintDialog
        from .. import printing
        with mediatype.applied(self._printer, self.media.value()):
            printer = printing.make_printer(self.document.path, self._printer, self._paper_name(),
                                            self.orientation.value() == 'landscape',
                                            self.sides.value() or 'single', self.copies.value())
            dialog = QPrintDialog(printer, self)
            dialog.setWindowTitle('طباعة — نافذة النظام')
            if dialog.exec() != QDialog.Accepted:
                return
            try:
                area = printjob.side_area(printer, self._quality_dpi())
                pages = printjob._SideImages(self.document, list(self._sides), area,
                                             self.auto_rotate.isChecked(),
                                             self._scale_mode(), self._scale_value(),
                                             dpi=self._quality_dpi())
                sent = printing.send_pages(printer, pages)
            except Exception as error:
                QMessageBox.critical(self, 'الطباعة ما كمّلت', f'خطأ بالطباعة: {error}')
                return
        if sent:
            self._finish_ok()

    def _toggle_advanced(self, opened):
        self.advanced.setVisible(bool(opened))
        self.advanced_chevron.setPixmap(icons.pixmap('prev' if opened else 'next', 14, theme.MUTED))
        try:
            self.settings.set('advanced_open', bool(opened))
        except Exception:
            pass

    def _summary_panel(self):
        panel = QFrame()
        panel.setObjectName('Panel')
        panel.setFixedWidth(400)
        box = QVBoxLayout(panel)
        box.setContentsMargins(theme.SPACE_LG, theme.SPACE_LG,
                               theme.SPACE_LG, theme.SPACE_LG)
        box.setSpacing(10)

        title = label('ملخص الطباعة', 'Section')
        title.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        box.addWidget(title)
        self.doc_name = label('', 'Meta', wrap=True)
        self.doc_name.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        box.addWidget(self.doc_name)

        # معاينة الورقة الفعلية: الوجه الأمامي والخلفي جنب بعض
        sheets_row = QHBoxLayout()
        sheets_row.setSpacing(14)
        self.preview_front = QLabel()
        self.preview_back = QLabel()
        for caption, holder in (('الوجه الأمامي', self.preview_front),
                                ('الوجه الخلفي', self.preview_back)):
            column = QVBoxLayout()
            column.setSpacing(6)
            holder.setFixedSize(124, 160)
            holder.setAlignment(Qt.AlignCenter)
            holder.setStyleSheet(f'background: {theme.PANEL_2}; border: 1px solid {theme.EDGE_SOFT};'
                                 f' border-radius: 10px;')
            column.addWidget(holder, 0, Qt.AlignHCenter)
            note = label(caption, 'Meta')
            note.setAlignment(Qt.AlignHCenter)
            column.addWidget(note)
            sheets_row.addLayout(column)
        sheets_row.addStretch(1)
        box.addLayout(sheets_row)

        box.addWidget(Divider())
        self.summary = QGridLayout()
        self.summary.setHorizontalSpacing(12)
        self.summary.setVerticalSpacing(10)
        box.addLayout(self.summary)
        self.summary_rows = {}
        self._service_row_widgets = {}
        for row, (key, title_text) in enumerate([
                ('charged', 'الأوراق المحسوبة'),
                ('paper', 'مقاس الورق'),
                ('sides', 'الطباعة على الوجوه'),
                ('copies', 'عدد النسخ'),
                ('services', 'خدمات إضافية')]):
            name = label(title_text, 'Meta')
            name.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
            value = label('—', 'Body')
            value.setAlignment(Qt.AlignLeft | Qt.AlignVCenter | Qt.AlignAbsolute)
            self.summary.addWidget(name, row, 0)
            self.summary.addWidget(value, row, 1)
            self.summary_rows[key] = value
        box.addWidget(Divider())

        total_row = QHBoxLayout()
        total_row.setSpacing(8)
        total_label = label('الإجمالي', 'Meta')
        total_row.addWidget(total_label)
        self.total_label = label('0', 'BigPrice')
        currency = label('د.ع', 'Meta')
        total_row.addWidget(self.total_label)
        total_row.addWidget(currency, 0, Qt.AlignBottom)
        total_row.addStretch(1)
        box.addLayout(total_row)
        self.note = label('الورقة بوجهين — يُحسب الطلب كاملاً كبيع في سجل المبيعات', 'Meta', wrap=True)
        self.note.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        box.addWidget(self.note)
        box.addStretch(1)

        # وقت الطباعة المتوقع
        timing = QFrame()
        timing.setObjectName('Inset')
        timing_row = QHBoxLayout(timing)
        timing_row.setContentsMargins(16, 10, 16, 10)
        timing_row.setSpacing(10)
        clock = QLabel()
        clock.setPixmap(icons.pixmap('clock', 16, theme.ICON))
        clock.setFixedSize(18, 18)
        timing_row.addWidget(clock)
        self.timing = label('', 'Meta')
        self.timing.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        timing_row.addWidget(self.timing, 1)
        box.addWidget(timing)

        self.print_button = QPushButton('ابدأ الطباعة وتسجيل البيع')
        self.print_button.setObjectName('Primary')
        self.print_button.setIcon(icons.icon('print', 18, '#FFF3E6'))
        self.print_button.setIconSize(QSize(18, 18))
        self.print_button.setMinimumHeight(52)
        self.print_button.clicked.connect(self._print)
        box.addWidget(self.print_button)

        cancel = QPushButton('إلغاء')
        cancel.setObjectName('Ghost')
        cancel.setMinimumHeight(42)
        cancel.clicked.connect(self.reject)
        box.addWidget(cancel)
        return panel

    # ------------------------------------------------------------- التهيئة
    def _paper_name(self):
        return self.paper.value() or 'A4'

    def _load_defaults(self):
        self.subtitle.setText(f'{self.document.title()} · {self.document.page_count()} صفحة')
        self.doc_name.setText(self.document.title())

        printers = printjob.available_printers()
        self._has_printers = bool(printers)
        self._printers = list(printers)
        wanted = self.settings.get('printer') or printjob.default_printer()
        self._printer = wanted if wanted in printers else (printers[0] if printers else '')
        self._update_printer_card()

        self._rebuild_paper(self._printer)
        self._rebuild_media(self._printer)
        self.rate.setValue(int(self.settings.get('price_per_sheet') or 40))
        self.copies.setValue(1)
        per = int(self.settings.get('pages_per_sheet') or 1)
        self.per_sheet.set_value('2' if per != 1 else '1')
        sides = self.settings.get('sides') or 'duplex_long'
        self.sides.set_value(sides)
        quality = str(int(self.settings.get('quality_dpi') or 300))
        self.quality.set_value(quality)
        # القياس يبدأ من الاستندر كل تشغيل — والعرض ما يطلق الإشارة، فنضبط الصف يدوياً
        self.scale.set_value(self.settings.get('scale_mode') or 'default')
        try:
            self.scale_percent.setValue(int(self.settings.get('scale_percent') or 100))
        except (TypeError, ValueError):
            self.scale_percent.setValue(100)
        self._scale_changed(self.scale.value())

        raw = self.settings.get('advanced_open')
        opened = True if raw is None else bool(raw)
        self.advanced_toggle.blockSignals(True)
        self.advanced_toggle.setChecked(opened)
        self.advanced_toggle.blockSignals(False)
        self._toggle_advanced(opened)

        self.orientation.changed.connect(self._refresh)
        self.reverse.toggled.connect(self._refresh)
        self.quality.changed.connect(self._refresh)
        self.booklet.toggled.connect(self._refresh)
        self.auto_rotate.toggled.connect(self._refresh)
        self.rate.valueChanged.connect(self._refresh)

    def _rebuild_paper(self, printer_name):
        """مقاسات الورق من الطابعة نفسها — كل المقاسات اللي تدعمها، بلا حصر بأربعة."""
        sizes = printjob.paper_sizes_for(printer_name) if printer_name else printjob.PAPER_CHOICES
        sizes = list(dict.fromkeys(sizes or printjob.PAPER_CHOICES))
        current = self.settings.get('paper') or 'A4'
        if current not in sizes:
            current = 'A4' if 'A4' in sizes else sizes[0]
        self.paper_sizes = sizes
        self.paper.set_options([(name, name) for name in sizes], current)

    def _rebuild_media(self, printer_name):
        """أنواع الورق من تعريف الطابعة: الخمسة الأساسية، وبعدها أي نوع زايد عندها."""
        options = mediatype.available(printer_name)
        keys = [key for key, _name in options]
        current = self.settings.get('media_type') or 'plain'
        if current not in keys:
            current = 'plain' if 'plain' in keys else keys[0]
        self.media.set_options(options, current)

    def _update_printer_card(self):
        if self._printer:
            self.printer_title.setText('ماكينة طباعة مثبتة')
            self.printer_note.setText(
                f'{self._printer} — جاهزة · ورق {self.settings.get("paper") or "A4"} · ملون')
            self.printer_note.setStyleSheet(f'font-size: {theme.fs(12)}px; color: {theme.TEXT};')
        else:
            self.printer_note.setText('ما لكيت طابعة مثبتة — وصل طابعة وشغّلها')
            self.printer_note.setStyleSheet(f'font-size: {theme.fs(12)}px; color: {theme.GOLD};')
        self.printer_card.setCursor(Qt.PointingHandCursor if self._printers else Qt.ArrowCursor)

    def _pick_printer(self, event):
        """قائمة الطابعات المثبتة."""
        if not self._printers:
            return
        menu = QMenu(self)
        default_name = printjob.default_printer()
        chosen = None
        for name in self._printers:
            text = name + ('  ·  الافتراضية' if name == default_name else '')
            action = menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(name == self._printer)
            if name == self._printer:
                chosen = action
        picked = menu.exec(self.printer_card.mapToGlobal(
            self.printer_card.rect().bottomLeft()))
        if picked is None:
            return
        index = list(menu.actions()).index(picked)
        self._printer = self._printers[index]
        self._update_printer_card()
        self._rebuild_paper(self._printer)
        self._rebuild_media(self._printer)
        self._refresh()

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, '_shown_once', False):
            self._shown_once = True
            self._reload_printers()

    def _reload_printers(self):
        """يعيد قراءة طابعات ويندوز: طابعة تُضاف بعد فتح البرنامج تظهر هنا."""
        printers = printjob.available_printers()
        self._has_printers = bool(printers)
        self._printers = list(printers)
        default_name = printjob.default_printer()
        if self._printer not in printers:
            self._printer = (self.settings.get('printer') if self.settings.get('printer') in printers
                             else (default_name if default_name in printers
                                   else (printers[0] if printers else '')))
        self._update_printer_card()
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

    def _service_prices(self):
        return {item['key']: item['price'] for item in self.services}

    def _refresh(self):
        pages = self._selected_pages()
        per = 2 if (self.per_sheet.value() or '1') == '2' else 1
        booklet = self.booklet.isChecked()
        sides_key = self.sides.value() or 'single'
        duplex = sides_key != 'single'
        cost = printjob.estimate(len(pages), 1 if booklet else per, self.copies.value(),
                                 self.rate.value(), duplex, booklet,
                                 services={key: widget.isChecked()
                                           for key, widget in self.service_boxes.items()},
                                 service_prices=self._service_prices())
        self.cost = cost
        sides = printjob.build_sides(pages, 1 if booklet else per, booklet)
        self._sides = sides
        self._pages = pages

        self.summary_rows['charged'].setText(f'{theme.money(cost.charged)} ورقة')
        self.summary_rows['paper'].setText(f'{self._paper_name()} — 210×297 ملم'
                                          if self._paper_name() == 'A4' else self._paper_name())
        self.summary_rows['sides'].setText(dict(SIDES_OPTIONS).get(sides_key, '—').split('—')[-1].strip()
                                           if '—' in dict(SIDES_OPTIONS).get(sides_key, '')
                                           else dict(SIDES_OPTIONS).get(sides_key, '—'))
        self.summary_rows['copies'].setText(str(self.copies.value()))
        chosen = [item['name'] for item in self.services if self.service_boxes[item['key']].isChecked()]
        self.summary_rows['services'].setText('، '.join(chosen) if chosen else '—')
        self.total_label.setText(f'{cost.total:,}')
        self.timing.setText(f'حوالي {self._estimate_minutes(cost)} دقائق · '
                            f'{theme.money(cost.charged)} ورقة')

        error = ''
        if not pages:
            error = 'النطاق ما فيه صفحات — صحّح النطاق.'
        self.print_button.setEnabled(not error and getattr(self, '_has_printers', False))
        rule = ('الورقة بوجهين — يُحسب الطلب كاملاً كبيع في سجل المبيعات' if duplex
                else 'الورقة بوجه واحد — يُحسب الطلب كاملاً كبيع في سجل المبيعات')
        self.note.setText(error or rule)
        self._update_printer_card()

        if sides:
            QTimer.singleShot(0, lambda: self._draw_previews(sides))
        else:
            self.preview_front.clear()
            self.preview_back.clear()

    def _estimate_minutes(self, cost):
        """وقت تقريبي: كل ورقة تُطبع بوجهين تاخذ ثانيتين تقريباً."""
        sheets = max(1, cost.paper_sheets)
        return max(1, round(sheets * 2 / 60))

    def _draw_previews(self, sides):
        """الوجه الأمامي والخلفي: الوجه الأول والوجه اللي بعده."""
        for holder, side in ((self.preview_front, sides[0] if sides else None),
                             (self.preview_back, sides[1] if len(sides) > 1 else None)):
            if not side:
                holder.clear()
                continue
            try:
                image = printjob.preview_sheet(
                    self.document, side, width=170,
                    auto_rotate=self.auto_rotate.isChecked(),
                    aspect=printjob.sheet_aspect(self._paper_name(),
                                                 self.orientation.value() == 'landscape'),
                    scale_mode=self._scale_mode(), scale_percent=self._scale_value(),
                    paper=self._paper_name())
            except Exception:
                holder.clear()
                continue
            if image.isNull():
                holder.clear()
                continue
            holder.setPixmap(QPixmap.fromImage(image).scaled(
                120, 156, Qt.KeepAspectRatio, Qt.SmoothTransformation))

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
        self.settings.set('paper', self._paper_name())
        self.settings.set('pages_per_sheet', 2 if (self.per_sheet.value() or '2') == '2' else 1)
        self.settings.set('sides', self.sides.value() or 'single')
        self.settings.set('quality_dpi', int(self.quality.value() or 300))
        self.settings.set('media_type', self.media.value() or 'plain')
        self.settings.set('scale_mode', self._scale_mode())
        self.settings.set('scale_percent', self._scale_value())
        if self._printer:
            self.settings.set('printer', self._printer)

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
            self._printer,
            self._paper_name(), self.orientation.value() == 'landscape',
            self.sides.value() or 'single', self.copies.value(),
            auto_rotate=self.auto_rotate.isChecked(),
            scale_mode=self._scale_mode(), scale_percent=self._scale_value(),
            dpi=self._quality_dpi(), media_type=self.media.value())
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
            'paper': self._paper_name(),
            'printer': self._printer,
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
