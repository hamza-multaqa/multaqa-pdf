# -*- coding: utf-8 -*-
"""النافذة الرئيسية: الشريط، مساحة العرض، شريط الصفحات، والبحث."""
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QCursor, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QMenu,
                               QMessageBox, QProgressDialog, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from .. import icons, ops, prefs, printjob, theme, updater
from ..doc import PageSpec, PdfDocument, PdfError
from ..paths import APP_TITLE, APP_VERSION
from .images_dialog import ImagesDialog
from .word_dialog import WordDialog
from .text_dialog import TextDialog
from .protect_dialog import ProtectDialog
from .print_dialog import PrintDialog
from .sales_window import SalesWindow
from .tools import ToolsPanel
from .search import SearchWorker
from .settings_dialog import SettingsDialog
from .start_page import StartPage
from .tabs import DocTabs
from .thumbs import ThumbPanel
from .viewer import PageView
from .widgets import Chip, Header, IconButton, TextIconButton, Toast, label, open_full


class UpdateCheck(QThread):
    """يفحص التحديث وينزّله بصمت. ما يقاطع شغل ولا يفتح نافذة."""

    done = Signal(str)      # نص الحالة، أو '' إذا ما فيه جديد

    def __init__(self, current, url='', parent=None):
        super().__init__(parent)
        self.current = current
        self.url = url

    def run(self):
        try:
            release = updater.fetch(self.url or None)
            if not updater.is_newer(release['version'], self.current):
                self.done.emit('')
                return
            updater.stage(release)
            updater.prune(keep=2)
            self.done.emit(f"النسخة {release['version']} جاهزة وتشتغل عند إغلاق البرنامج")
        except Exception:
            self.done.emit('')


class NavPill(QFrame):
    """كبسولة التنقل العائمة: ‹ 12 / 96 ›."""

    step = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Inset')
        self.setStyleSheet(
            f'QFrame#Inset {{ background: rgba(23,19,20,235); border: 1px solid {theme.EDGE};'
            f' border-radius: 16px; }}')
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 4, 6, 4)
        row.setSpacing(4)
        back = IconButton('next', 'الصفحة اللي بعدها', 30, 16)
        back.clicked.connect(lambda: self.step.emit(1))
        forward = IconButton('prev', 'الصفحة اللي قبلها', 30, 16)
        forward.clicked.connect(lambda: self.step.emit(-1))
        self.text = QLabel('1 / 1')
        self.text.setObjectName('Num')
        self.text.setAlignment(Qt.AlignCenter)
        self.text.setMinimumWidth(72)
        row.addWidget(back)
        row.addWidget(self.text)
        row.addWidget(forward)


class MainWindow(QWidget):
    def __init__(self, settings, sales):
        super().__init__()
        self.settings = settings
        self.sales = sales
        self.document = None
        self.open_docs = []        # كل ملف مفتوح: مسار، مستند، الصفحة، التكبير
        self.active_index = -1
        self.render = None
        self.search_worker = None
        self.hits = []
        self.hit_index = -1
        self.update_note = ''
        self.sales_window = None
        self.setWindowTitle(APP_TITLE)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setObjectName('Root')
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAcceptDrops(True)
        self.setMinimumSize(1080, 700)
        self.setLayoutDirection(Qt.RightToLeft)
        self._build()
        self._shortcuts()
        self._start_update_check()

    # ------------------------------------------------------------------ بناء
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.header = Header(self)
        root.addWidget(self.header)
        self._build_header()

        self.tabs_bar = DocTabs()
        self.tabs_bar.selected.connect(self._activate_tab)
        self.tabs_bar.closed.connect(self._close_tab)
        self.tabs_bar.hide()
        root.addWidget(self.tabs_bar)

        root.addWidget(self._build_toolbar())

        self.stack = QStackedWidget()
        self.start_page = StartPage(self.settings)
        self.start_page.open_requested.connect(self.open_file)
        self.start_page.merge_requested.connect(self.merge_files)
        self.start_page.print_requested.connect(self._print_from_start)
        self.start_page.settings_requested.connect(self.open_settings)
        self.stack.addWidget(self.start_page)

        self.reader = QWidget()
        reader_row = QHBoxLayout(self.reader)
        reader_row.setContentsMargins(theme.WINDOW_MARGIN, theme.WINDOW_MARGIN,
                                      theme.WINDOW_MARGIN, theme.WINDOW_MARGIN)
        reader_row.setSpacing(theme.SPACE_MD)
        self.viewer = PageView()
        self.viewer.request_page.connect(self._request_page)
        self.viewer.page_changed.connect(self._page_changed)
        self.viewer.zoom_changed.connect(self._zoom_changed)
        self.viewer.resized.connect(self._place_pill)
        self.thumbs = ThumbPanel()
        self.thumbs.page_picked.connect(self._thumb_picked)
        self.thumbs.menu_requested.connect(self._thumb_menu)
        self.tools = ToolsPanel()
        self.tools.tool.connect(self._tool_chosen)
        self.tools.print_requested.connect(self.open_print)
        # مثل التصميم المعتمد: لوحة الأدوات على اليمين، والصفحة بالوسط،
        # وشريط الصفحات على اليسار
        reader_row.addWidget(self.tools)
        reader_row.addWidget(self.viewer, 1)
        reader_row.addWidget(self.thumbs)
        self.stack.addWidget(self.reader)
        root.addWidget(self.stack, 1)

        self.pill = NavPill(self.viewer)
        self.pill.step.connect(self._step_page)
        self.pill.hide()

        self.toast = Toast(self)
        root.addWidget(self._build_status())
        self.stack.setCurrentWidget(self.start_page)
        self._set_controls_enabled(False)

    def _build_header(self):
        # الشعار على اليسار، وأزرار النافذة على اليمين (Header يحطها في left)
        mark = QLabel('M')
        mark.setFixedSize(28, 28)
        mark.setAlignment(Qt.AlignCenter)
        mark.setStyleSheet(f'background: {theme.ACCENT}; border-radius: 9px;'
                           f' color: #FFF3E6; font-size: 15px; font-weight: bold;')
        self.header.right.addWidget(label('Multaqa PDF', 'AppName'))
        self.header.right.addWidget(mark)
        self.header.right.addSpacing(4)

        # الإعدادات والمبيعات جنب أزرار النافذة
        self.settings_button = IconButton('gear', 'الإعدادات', 30, 17, theme.MUTED)
        self.settings_button.clicked.connect(self.open_settings)
        self.header.left.addWidget(self.settings_button)
        self.header.left.addSpacing(2)
        self.sales_button = IconButton('cart', 'المبيعات — سجل الطلبات', 30, 17, theme.MUTED)
        self.sales_button.clicked.connect(self.open_sales)
        self.header.left.addWidget(self.sales_button)
        self.header.left.addSpacing(4)

        # كبسولة اسم الملف في وسط الشريط
        pill = QFrame()
        pill.setObjectName('DocPill')
        pill.setStyleSheet('QFrame#DocPill { background: #26171A; border: 1px solid #45222A;'
                           ' border-radius: 16px; }')
        row = QHBoxLayout(pill)
        row.setContentsMargins(16, 4, 8, 4)
        row.setSpacing(10)
        self.state_chip = Chip('محفوظ', gold=True)
        self.doc_title = label('', 'DocName')
        row.addWidget(self.state_chip)
        row.addWidget(self.doc_title)
        self.header.center.addWidget(pill)

    def _build_toolbar(self):
        bar = QFrame()
        bar.setObjectName('Header')
        bar.setFixedHeight(theme.TOOLBAR_H)
        row = QHBoxLayout(bar)
        row.setContentsMargins(theme.WINDOW_MARGIN + 4, 8, theme.WINDOW_MARGIN + 4, 8)
        row.setSpacing(theme.SPACE_SM)

        # من اليمين: فتح ملف، مساحة، البحث، مساحة، رقم الصفحة، ملء العرض،
        # التكبير، وشريط الصفحات
        self.open_button = TextIconButton('open', 'فتح ملف', primary=True)
        self.open_button.setMinimumHeight(40)
        self.open_button.setMinimumWidth(136)
        self.open_button.clicked.connect(lambda: self.open_file(''))
        row.addWidget(self.open_button)

        row.addStretch(1)

        search_frame = QFrame()
        search_frame.setObjectName('Inset')
        search_frame.setStyleSheet(
            'QFrame#Inset { background: #1E1417; border: 1px solid '
            f'{theme.EDGE_SOFT}; border-radius: 20px; }}')
        search_frame.setFixedHeight(40)
        search_frame.setMinimumWidth(320)
        search_frame.setMaximumWidth(420)
        search_row = QHBoxLayout(search_frame)
        search_row.setContentsMargins(14, 2, 12, 2)
        search_row.setSpacing(6)
        glass = QLabel()
        glass.setPixmap(icons.pixmap('search', 15, theme.MUTED))
        search_row.addWidget(glass)
        self.search_box = QLineEdit()
        self.search_box.setObjectName('Search')
        self.search_box.setPlaceholderText('ابحث في المستند')
        self.search_box.setClearButtonEnabled(True)
        self.search_box.returnPressed.connect(self._search_next)
        self.search_box.textChanged.connect(self._search_text_changed)
        search_row.addWidget(self.search_box, 1)
        self.search_count = QLabel('')
        self.search_count.setObjectName('Meta')
        search_row.addWidget(self.search_count)
        row.addWidget(search_frame)

        row.addStretch(1)

        self.page_chip = Chip('—')
        row.addWidget(self.page_chip)

        self.fit_button = QPushButton('ملء العرض')
        self.fit_button.setObjectName('Ghost')
        self.fit_button.setMinimumHeight(38)
        self.fit_button.clicked.connect(lambda: self.viewer.fit_width())
        row.addWidget(self.fit_button)

        zoom = QFrame()
        zoom.setObjectName('Inset')
        zoom.setStyleSheet('QFrame#Inset { background: %s; border: 1px solid %s;'
                           ' border-radius: 12px; }' % (theme.PANEL_2, theme.EDGE_SOFT))
        zoom.setFixedHeight(38)
        zoom_row = QHBoxLayout(zoom)
        zoom_row.setContentsMargins(2, 1, 2, 1)
        zoom_row.setSpacing(0)
        self.zoom_out = IconButton('minus', 'تصغير', 32, 15)
        self.zoom_out.clicked.connect(lambda: self.viewer.set_zoom(self.viewer.zoom / 1.2))
        self.zoom_label = QPushButton('100%')
        self.zoom_label.setObjectName('Ghost')
        self.zoom_label.setFixedSize(58, 32)
        self.zoom_label.setStyleSheet('QPushButton { background: transparent; border: none; }')
        self.zoom_label.setToolTip('اضغط للرجوع إلى 100%')
        self.zoom_label.clicked.connect(lambda: self.viewer.actual_size())
        self.zoom_in = IconButton('plus', 'تكبير', 32, 15)
        self.zoom_in.clicked.connect(lambda: self.viewer.set_zoom(self.viewer.zoom * 1.2))
        zoom_row.addWidget(self.zoom_out)
        zoom_row.addWidget(self.zoom_label)
        zoom_row.addWidget(self.zoom_in)
        for button in (self.zoom_out, self.zoom_in):
            button.setStyleSheet('QPushButton { background: transparent; border: none;'
                                 ' border-radius: 9px; }'
                                 'QPushButton:hover { background: rgba(255,255,255,0.07); }')
        row.addWidget(zoom)

        self.thumbs_button = IconButton('thumbs', 'شريط الصفحات', 38, 18)
        self.thumbs_button.setCheckable(True)
        self.thumbs_button.setChecked(True)
        self.thumbs_button.clicked.connect(self._toggle_thumbs)
        row.addWidget(self.thumbs_button)
        return bar

    def _build_status(self):
        bar = QFrame()
        bar.setObjectName('StatusBar')
        bar.setFixedHeight(theme.STATUS_H)
        row = QHBoxLayout(bar)
        row.setContentsMargins(theme.WINDOW_MARGIN + 8, 0, theme.WINDOW_MARGIN + 8, 0)
        row.setSpacing(theme.SPACE_LG)
        self.status_paper = label('A4 · 210×297 ملم', 'Meta')
        row.addWidget(self.status_paper)
        row.addStretch(1)
        self.status_page = label('', 'Meta')
        row.addWidget(self.status_page)
        row.addStretch(1)
        self.status_zoom = label('معاينة الطباعة · 100%', 'Meta')
        row.addWidget(self.status_zoom)
        return bar

    def _shortcuts(self):
        for keys, slot in (
                ('Ctrl+O', lambda: self.open_file('')),
                ('Ctrl+P', self.open_print),
                ('Ctrl+M', self.open_sales),
                ('Ctrl+,', self.open_settings),
                ('Ctrl+F', self._focus_search),
                ('F3', self._search_next),
                ('Ctrl+0', lambda: self.viewer.fit_page()),
                ('Ctrl+1', lambda: self.viewer.actual_size()),
                ('Ctrl+2', lambda: self.viewer.fit_width()),
                ('Ctrl+Z', self.undo),
                ('Ctrl+S', self.save_copy),
                ('Escape', self._escape),
                ('Ctrl+Plus', lambda: self.viewer.set_zoom(self.viewer.zoom * 1.2)),
                ('Ctrl+Minus', lambda: self.viewer.set_zoom(self.viewer.zoom / 1.2))):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.activated.connect(slot)

    # ------------------------------------------------------------------ الملف
    def open_file(self, path=''):
        if not path:
            folder = self.settings.get('last_dir') or str(Path.home())
            path, _ = QFileDialog.getOpenFileName(self, 'افتح ملف PDF', folder, 'PDF (*.pdf)')
            if not path:
                return
        self.load_document(path)

    def load_document(self, path, remember=True, fresh=False):
        """يفتح الملف بتبويب جديد، أو ينقلك لتبويبه إذا كان مفتوح أصلاً.

        fresh=True معناها الملف انبنى من جديد (دمج، تحويل، حجب): نعيد تحميله
        حتى لو كان مفتوح بتبويب.
        """
        path = str(path)
        for index, state in enumerate(self.open_docs):
            if state['path'] == path:
                if fresh:
                    self._close_tab(index)
                    break
                self._activate_tab(index)
                return
        try:
            document = PdfDocument(path)
        except PdfError as error:
            QMessageBox.warning(self, 'ما انفتح الملف', str(error))
            return
        # نحفظ صفحة التبويب الحالي قبل ما ننتقل للجديد
        self._save_tab_state()
        state = {'path': path, 'document': document, 'page': 0, 'zoom': None}
        self.open_docs.append(state)
        self.tabs_bar.add(Path(path).stem)
        self.tabs_bar.show()
        self.active_index = len(self.open_docs) - 1
        self.tabs_bar.set_current(self.active_index)
        self._apply_document(state, remember=remember)

    # ------------------------------------------------------- تبويبات الملفات
    def _save_tab_state(self):
        """يحفظ صفحة التبويب الحالي وتكبيرة قبل الانتقال لغيره."""
        if 0 <= self.active_index < len(self.open_docs) and self.document is not None:
            state = self.open_docs[self.active_index]
            try:
                state['page'] = int(getattr(self.viewer, 'current', 0) or 0)
                state['zoom'] = float(getattr(self.viewer, 'zoom', 1.0) or 1.0)
            except Exception:
                pass

    def _activate_tab(self, index):
        if not (0 <= index < len(self.open_docs)):
            return
        if index == self.active_index:
            self.tabs_bar.set_current(index)
            return
        self._save_tab_state()
        self.active_index = index
        self.tabs_bar.set_current(index)
        self._apply_document(self.open_docs[index], remember=False)

    def _apply_document(self, state, remember=False):
        """يعرض مستند التبويب على نفس الواجهة (الصفحة، الشريط، الأدوات)."""
        self._stop_render()
        self.document = state['document']
        self.hits = []
        self.hit_index = -1
        self.search_count.setText('')
        self.viewer.set_document(self.document)
        self.thumbs.set_document(self.document.page_count())
        self.thumbs.request_thumbs = self._request_thumbs
        total = self.document.page_count()
        page = max(0, min(int(state.get('page') or 0), max(0, total - 1)))
        self.thumbs.select(page)
        self.stack.setCurrentWidget(self.reader)
        self._set_controls_enabled(True)
        self.tools.set_enabled_tools(True)
        self.pill.show()
        self._update_header()
        self._start_render(state['path'])
        self.viewer.goto_page(page)
        if state.get('zoom'):
            self.viewer.set_zoom(state['zoom'])
        QTimer.singleShot(0, self._place_pill)
        self._refresh_status()
        if remember:
            self.settings.remember(state['path'])
            self.start_page.refresh()
        self.viewer.setFocus()

    def _close_tab(self, index):
        if not (0 <= index < len(self.open_docs)):
            return
        was_active = index == self.active_index
        if was_active:
            self._save_tab_state()
            self._stop_render()
        state = self.open_docs.pop(index)
        try:
            state['document'].close()
        except Exception:
            pass
        self.tabs_bar.remove(index)
        if not self.open_docs:
            self.document = None
            self.active_index = -1
            self.tabs_bar.hide()
            self.pill.hide()
            self.stack.setCurrentWidget(self.start_page)
            self._set_controls_enabled(False)
            self.tools.set_enabled_tools(False)
            self._update_header()
            self._refresh_status()
            return
        if was_active:
            self.active_index = -1
            self._activate_tab(min(index, len(self.open_docs) - 1))
        elif index < self.active_index:
            self.active_index -= 1
        self.tabs_bar.set_current(self.active_index)

    def _start_render(self, path):
        self._stop_render()
        self.render = self.render_for(path)
        self.render.page_ready.connect(self.viewer.accept_page)
        self.render.thumb_ready.connect(self.thumbs.accept_thumb)
        self.render.set_plan(self.document.plan.specs)
        self.render.start()
        QTimer.singleShot(60, self._request_thumbs)

    def render_for(self, path):
        from ..render import RenderService
        return RenderService(path)

    def _stop_render(self):
        if self.render is not None:
            try:
                self.render.page_ready.disconnect()
                self.render.thumb_ready.disconnect()
            except (RuntimeError, TypeError):
                pass
            self.render.stop()
            self.render = None

    def _request_page(self, key, index, scale):
        if self.render is not None:
            self.render.request_page(key, index, scale)

    def _request_thumbs(self, indices=None, width=None):
        if self.render is None or self.document is None:
            return
        wanted = indices or list(range(min(self.document.page_count(), 12)))
        self.render.request_thumbs(wanted, width or 138)

    # --------------------------------------------------------------- الواجهة
    def _set_controls_enabled(self, enabled):
        for widget in (self.zoom_in, self.zoom_out, self.zoom_label, self.fit_button,
                       self.search_box, self.thumbs_button, self.tools.print_button):
            widget.setEnabled(enabled)

    def _tool_chosen(self, key):
        if key == 'merge':
            self.merge_files()
        elif key == 'blank':
            if self.document is None:
                self.toast.show_message('افتح ملف أول')
                return
            self._insert_blank(self.viewer.current)
            self.toast.show_message('انضافت صفحة فارغة بعد الصفحة الحالية')
        elif key in ('export_images', 'images_to_pdf'):
            mode = 'build' if key == 'images_to_pdf' else 'export'
            if mode == 'export' and self.document is None:
                self.toast.show_message('افتح ملف أول')
                return
            dialog = ImagesDialog(self.document, mode=mode, current_page=self.viewer.current,
                                  last_folder=self.settings.get('last_export') or '', parent=self)
            dialog.exported.connect(lambda count, folder: (
                self.settings.set('last_export', folder),
                self.toast.show_message(f'انحفظت {count} صورة')))
            dialog.built.connect(lambda target: (
                self.settings.set('last_export', str(Path(target).parent)),
                self.load_document(target, fresh=True)))
            dialog.exec()
        elif key == 'word_to_pdf':
            dialog = WordDialog(last_folder=self.settings.get('last_export') or '', parent=self)
            dialog.converted.connect(lambda target: (
                self.settings.set('last_export', str(Path(target).parent)),
                self.load_document(target, fresh=True)))
            dialog.exec()
        elif key == 'edit_text':
            if self.document is None:
                self.toast.show_message('افتح ملف أول')
                return
            dialog = TextDialog(self.document, current_page=self.viewer.current, parent=self)
            dialog.edited.connect(self._after_text_edit)
            open_full(dialog, self)
            self._after_text_edit()
        elif key == 'protect':
            if self.document is None:
                self.toast.show_message('افتح ملف أول')
                return
            dialog = ProtectDialog(self.document,
                                   last_folder=self.settings.get('last_export') or '', parent=self)
            dialog.saved.connect(lambda target: (
                self.settings.set('last_export', str(Path(target).parent)),
                self.load_document(target, fresh=True)))
            dialog.exec()
        elif key == 'organize':
            if self.document is None:
                self.toast.show_message('افتح ملف أول')
                return
            self._organize_menu()

    def _after_text_edit(self):
        """بعد تعديل النص: نعيد رسم الصفحة والصور المصغّرة ونعلّم الملف معدّلاً."""
        self.viewer.invalidate()
        try:
            self.thumbs.set_document(self.document.page_count())
        except Exception:
            pass
        self._update_header()

    def _organize_menu(self):
        menu = QMenu(self)
        rotate = menu.addAction('تدوير الصفحة الحالية 90°')
        delete = menu.addAction('حذف الصفحة الحالية')
        blank = menu.addAction('إدراج صفحة فارغة بعدها')
        extract = menu.addAction('استخراج الصفحة الحالية')
        menu.addSeparator()
        undo = menu.addAction('تراجع عن آخر عملية')
        undo.setEnabled(self.document.plan.can_undo())
        chosen = menu.exec(self.mapToGlobal(self.tools.mapTo(self, self.tools.rect().topLeft())))
        if chosen is None:
            return
        page = self.viewer.current
        if chosen is rotate:
            self._rotate_page(page)
        elif chosen is delete:
            self._delete_page(page)
        elif chosen is blank:
            self._insert_blank(page)
        elif chosen is extract:
            self._extract_page(page)
        elif chosen is undo:
            self.undo()

    def _update_header(self):
        if self.document is None:
            self.doc_title.setText('')
            self.state_chip.setText('بلا ملف')
            self.pill.hide()
            return
        name = Path(self.document.path).name
        self.doc_title.setText(name)
        changed = self.document.plan.changed()
        self.state_chip.setText('تغييرات ما انحفظت' if changed else 'محفوظ')
        self.tools.print_button.setEnabled(True)

    def _refresh_status(self):
        if self.document is None:
            self.status_paper.setText('A4 · 210×297 ملم')
            self.status_page.setText('')
            return
        width, height = self.document.size(self.viewer.current)
        mm = lambda pt: round(pt * 25.4 / 72)
        paper = self.settings.get('paper') or 'A4'
        self.status_paper.setText(f'{paper} · {mm(width)}×{mm(height)} ملم')
        self.status_page.setText(f'صفحة {self.viewer.current + 1} من {self.document.page_count()}')
        self.page_chip.setText(f'{self.viewer.current + 1} / {self.document.page_count()}')

    def _refresh_sales_status(self):
        """شارة المبيعات في الشريط العلوي: عدد طلبات اليوم."""
        try:
            today = self.sales.today()
        except Exception:
            return
        orders = today.get('orders', 0)
        self.sales_button.setToolTip(
            f"المبيعات — اليوم {orders} طلب · {theme.money(today.get('total', 0))} د.ع")
        if self.sales_window is not None and self.sales_window.isVisible():
            self.sales_window.refresh()

    def _page_changed(self, index):
        self.thumbs.select(index)
        self.thumbs.set_counter(index)
        self.pill.text.setText(f'{index + 1} / {self.document.page_count()}' if self.document else '—')
        self._refresh_status()

    def _zoom_changed(self, zoom):
        self.zoom_label.setText(f'{int(round(zoom * 100))}%')
        self.status_zoom.setText(f'معاينة الطباعة · {int(round(zoom * 100))}%')

    # ------------------------------------------------------------------ المبيعات
    def open_sales(self):
        """شاشة المبيعات: سجل الطلبات وإجمالي المبيعات."""
        if self.sales_window is None:
            self.sales_window = SalesWindow(self.sales, self.settings, self)
        self.sales_window.refresh()
        self.sales_window.open_over(self)

    def _thumb_picked(self, index):
        self.viewer.goto_page(index)

    def _step_page(self, delta):
        self.viewer.step_page(delta)

    def _toggle_thumbs(self, checked):
        self.thumbs.setVisible(checked)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_pill()
        if self.toast.isVisible():
            self.toast.show_message(self.toast.text(), 1200)

    def _place_pill(self):
        if self.document is None:
            return
        width = self.viewer.width()
        height = self.viewer.height()
        self.pill.adjustSize()
        self.pill.move(max(0, (width - self.pill.width()) // 2),
                       max(0, height - self.pill.height() - 18))

    # ------------------------------------------------------------------ الطباعة
    def open_print(self):
        if self.document is None:
            self.open_file('')
            if self.document is None:
                return
        dialog = PrintDialog(self.document, self.settings, self.sales,
                             current_page=self.viewer.current, parent=self)
        dialog.printed.connect(self._printed)
        open_full(dialog, self)
        self._refresh_sales_status()

    def _print_from_start(self):
        self.open_file('')
        if self.document is not None:
            self.open_print()

    def _printed(self, record):
        self.toast.show_message(
            f"تمت الطباعة — {record['sheets']} ورقة · {theme.money(record['total'])} د.ع، "
            f"وانسجلت بالمبيعات")
        self._refresh_sales_status()

    # ------------------------------------------------------------------- البحث
    def _focus_search(self):
        self.search_box.setFocus()
        self.search_box.selectAll()

    def _search_text_changed(self, text):
        if not text.strip():
            self._clear_search()
            return
        if len(text.strip()) >= 2:
            self._start_search(text)

    def _start_search(self, text):
        if self.document is None:
            return
        self._cancel_search()
        self.search_count.setText('…')
        worker = SearchWorker(self.document.path, self.document.plan.specs, text)
        self.search_worker = worker
        worker.found.connect(self._search_found)
        worker.failed.connect(lambda message: self.search_count.setText(''))
        worker.start()

    def _cancel_search(self):
        if self.search_worker is not None:
            self.search_worker.cancel()
            self.search_worker = None

    def _search_found(self, results):
        self.hits = [(page, hits) for page, hits in results]
        if not self.hits:
            self.search_count.setText('ما لكينا')
            self.viewer.set_highlights({})
            return
        self.hit_index = 0
        self._apply_hits()
        self.search_count.setText(f'1 من {self._total_hits()}')
        self._goto_hit(0)

    def _total_hits(self):
        return sum(len(hits) for _, hits in self.hits)

    def _apply_hits(self):
        self.viewer.set_highlights({page: hits for page, hits in self.hits})
        if 0 <= self.hit_index < len(self.hits):
            page = self.hits[self.hit_index][0]
            self.viewer.set_active_hit(page, 0)

    def _goto_hit(self, index):
        if not self.hits:
            return
        index %= len(self.hits)
        self.hit_index = index
        page, hits = self.hits[index]
        self.viewer.goto_page(page)
        self.viewer.set_active_hit(page, 0)
        self.search_count.setText(f'{index + 1} من {self._total_hits()}')

    def _search_next(self):
        if not self.hits:
            text = self.search_box.text().strip()
            if text:
                self._start_search(text)
            return
        self._goto_hit(self.hit_index + 1)

    def _clear_search(self):
        self._cancel_search()
        self.hits = []
        self.hit_index = -1
        self.search_count.setText('')
        self.viewer.set_highlights({})

    def _escape(self):
        if self.search_box.text():
            self.search_box.clear()
            self._clear_search()
        elif self.search_box.hasFocus():
            self.viewer.setFocus()

    # -------------------------------------------------------- عمليات الصفحات
    def _thumb_menu(self, index):
        if self.document is None:
            return
        menu = QMenu(self)
        rotate = menu.addAction('تدوير 90°')
        delete = menu.addAction('حذف الصفحة')
        insert = menu.addAction('إدراج صفحة فارغة بعدها')
        extract = menu.addAction('استخراج الصفحة في ملف جديد')
        menu.addSeparator()
        print_page = menu.addAction('طباعة هذي الصفحة')
        chosen = menu.exec(QCursor.pos())
        if chosen is None:
            return
        if chosen is rotate:
            self._rotate_page(index)
        elif chosen is delete:
            self._delete_page(index)
        elif chosen is insert:
            self._insert_blank(index)
        elif chosen is extract:
            self._extract_page(index)
        elif chosen is print_page:
            self.viewer.goto_page(index)
            self.open_print()

    def _after_plan_change(self):
        self.render.set_plan(self.document.plan.specs)
        self.thumbs.set_document(self.document.page_count())
        self.thumbs.request_thumbs = self._request_thumbs
        self.viewer.set_highlights({})
        self.hits = []
        self._update_header()
        self._refresh_status()
        self.viewer.goto_page(min(self.viewer.current, self.document.page_count() - 1))
        QTimer.singleShot(60, self._request_thumbs)

    def _rotate_page(self, index):
        self.document.plan.snapshot('تدوير صفحة')
        self.document.plan.specs[index].rotation = (self.document.plan.specs[index].rotation + 90) % 360
        self._after_plan_change()

    def _delete_page(self, index):
        if self.document.page_count() <= 1:
            self.toast.show_message('ما ينحذف آخر صفحة بالملف')
            return
        self.document.plan.snapshot('حذف صفحة')
        del self.document.plan.specs[index]
        self._after_plan_change()

    def _insert_blank(self, index):
        width, height = self.document.size(index)
        self.document.plan.snapshot('إدراج صفحة فارغة')
        self.document.plan.specs.insert(index + 1, PageSpec(None, 0, (width, height)))
        self._after_plan_change()

    def _extract_page(self, index):
        target, _ = QFileDialog.getSaveFileName(
            self, 'استخراج الصفحة', str(Path.home() / 'صفحة.pdf'), 'PDF (*.pdf)')
        if not target:
            return
        try:
            ops.extract_pages(self.document, [index], target)
        except Exception as error:
            QMessageBox.warning(self, 'ما انحفظ', str(error))
            return
        self.toast.show_message('انحفظت الصفحة بملف جديد')

    def undo(self):
        if self.document is None or not self.document.plan.undo():
            return
        self._after_plan_change()
        self.toast.show_message('رجّعنا آخر عملية')

    def save_copy(self):
        if self.document is None:
            return
        folder = self.document.folder()
        suggested = str(folder / (Path(self.document.path).stem + ' — نسخة.pdf'))
        target, _ = QFileDialog.getSaveFileName(self, 'احفظ نسخة جديدة', suggested, 'PDF (*.pdf)')
        if not target:
            return
        try:
            ops.save_plan(self.document, target)
        except Exception as error:
            QMessageBox.warning(self, 'ما انحفظ', str(error))
            return
        self.settings.remember(target)
        self.start_page.refresh()
        self.toast.show_message('انحفظت نسخة جديدة — الملف الأصلي ما انلمس')

    def merge_files(self):
        folder = self.settings.get('last_dir') or str(Path.home())
        paths, _ = QFileDialog.getOpenFileNames(self, 'اختر ملفات الدمج', folder, 'PDF (*.pdf)')
        if not paths:
            return
        target, _ = QFileDialog.getSaveFileName(
            self, 'احفظ الملف المدمج', str(Path(paths[0]).with_name('ملف مدمج.pdf')), 'PDF (*.pdf)')
        if not target:
            return
        progress = QProgressDialog('جاري الدمج…', 'إلغاء', 0, len(paths), self)
        progress.setWindowTitle('دمج ملفات')
        progress.setMinimumDuration(0)
        progress.setStyleSheet(theme.sheet())
        progress.setLayoutDirection(Qt.RightToLeft)
        try:
            ops.merge_files(paths, target,
                            progress=lambda done, total: (progress.setValue(done),
                                                          QApplication.processEvents()))
        except Exception as error:
            progress.close()
            QMessageBox.warning(self, 'ما انمزج', str(error))
            return
        progress.close()
        self.load_document(target, fresh=True)
        self.toast.show_message(f'اندمج {len(paths)} ملفات بملف واحد')

    # ---------------------------------------------------------------- الإعدادات
    def open_settings(self):
        dialog = SettingsDialog(self.settings, self, on_open_sales=self.open_sales)
        if dialog.exec() == QDialog.Accepted:
            self.apply_preferences()
            self.toast.show_message('انحفظت الإعدادات')

    def apply_preferences(self):
        """يطبّق الخط وحجمه ولون الأيقونات على البرنامج فوراً بعد الحفظ."""
        prefs.apply(self.settings)
        application = QApplication.instance()
        if application is not None:
            font = QFont(theme.FONT)
            font.setPointSizeF(11.0 * theme.FONT_SCALE)
            application.setFont(font)
            application.setStyleSheet(theme.sheet())
        try:
            self.tools.refresh_icons()
        except Exception:
            pass
        # كل زر محفوظ عنده اسم أيقونته يتلوّن من جديد
        for button in self.findChildren(QPushButton):
            name = getattr(button, 'icon_name', '')
            if not name:
                continue
            size = getattr(button, 'icon_size_px', 17)
            colour = getattr(button, 'icon_color', theme.TEXT)
            if colour == theme.GOLD or getattr(button, 'follows_icon_colour', False):
                colour = theme.ICON
            button.setIcon(icons.icon(name, size, colour))
        self.update()

    def edit_mode(self):
        dialog = QDialog(self)
        dialog.setWindowTitle('وضع التعديل')
        dialog.setMinimumWidth(420)
        dialog.setStyleSheet(theme.sheet() + f'QDialog {{ background: {theme.PANEL}; }}')
        dialog.setLayoutDirection(Qt.RightToLeft)
        box = QVBoxLayout(dialog)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(10)
        box.addWidget(label('وضع التعديل — النسخة الجاية', 'H1'))
        box.addWidget(label(
            'تعديل النص داخل الملف يحتاج خطوة إضافية حتى يطلع العربي مضبوط: '
            'سحب الخط الأصلي، وتشكيل الحروف، وإعادة الرسم بمكانه. '
            'هذا شغل النسخة الجاية، ومو موجود بهذي النسخة.', 'Body', wrap=True))
        box.addWidget(label('الجاهز هسه: العرض، البحث، الطباعة بالسعر، وتدوير/حذف/إدراج '
                            'صفحات وحفظ نسخة.', 'Meta', wrap=True))
        close = QPushButton('تم')
        close.setObjectName('Primary')
        close.clicked.connect(dialog.accept)
        box.addWidget(close, 0, Qt.AlignLeft)
        dialog.exec()

    # ------------------------------------------------------------- التحديث
    def _start_update_check(self):
        self.update_check = UpdateCheck(APP_VERSION, self.settings.get('update_url') or '')
        self.update_check.done.connect(self._update_ready)
        self.update_check.start()

    def _update_ready(self, note):
        self.update_note = note
        if note:
            self.status_zoom.setToolTip(note)

    def closeEvent(self, event):
        self._cancel_search()
        self._stop_render()
        # سكّر كل الملفات المفتوحة، مو التبويب النشط بس
        for state in self.open_docs:
            try:
                state['document'].close()
            except Exception:
                pass
        self.open_docs = []
        self.document = None
        try:
            size = [self.width(), self.height()]
            self.settings.set('window', size)
        except Exception:
            pass
        # التحديث ينزل بصمت ويشتغل عند الإغلاق، مثل تطبيق المكتبة
        if self.update_note and updater.launch_staged(APP_VERSION):
            event.accept()
            return
        event.accept()

    # ------------------------------------------------------------ سحب وإفلات
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith('.pdf'):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith('.pdf'):
                self.load_document(path)
                break
