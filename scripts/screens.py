# -*- coding: utf-8 -*-
"""يصوّر الواجهة بلا شاشة (offscreen) — للاختبار وإرفاق الصور مع التسليم.

    python scripts/screens.py /tmp/sample.pdf /tmp/shots
"""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import theme  # noqa: E402
from app.sales import SalesLog  # noqa: E402
from app.settings import Settings  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.print_dialog import PrintDialog  # noqa: E402
from app.ui.sales_window import SalesWindow  # noqa: E402
from app.ui.text_dialog import TextDialog  # noqa: E402


def pump(app, seconds=1.2):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def seed_sales(sales):
    """طلبات عيّنة حتى تبان شاشة المبيعات بشكلها."""
    if sales.recent(1):
        return
    from datetime import datetime, timedelta
    now = datetime.now()
    rows = [
        ('كتاب الرياضيات — السادس الإعدادي', 72, 72, 2, 4880, 'duplex_long', 1000, 0, 0),
        ('ملزمة الفصل الأول — فيزياء', 24, 36, 3, 2940, 'duplex_long', 0, 500, 0),
        ('امتحان الشهر الأول', 4, 16, 8, 4640, 'single', 0, 500, 0),
        ('أوراق عمل — رياضيات', 12, 30, 5, 1200, 'duplex_long', 0, 0, 0),
    ]
    for index, (title, pages, sheets, copies, total, mode, spiral, press, ink) in enumerate(rows):
        at = (now - timedelta(minutes=40 + index * 35)).isoformat(timespec='seconds')
        with sales._connect() as db:
            db.execute('INSERT INTO sales (at, title, file, pages, sheets, copies, unit_price,'
                       ' total, mode, paper, printer, spiral, press, ink)'
                       ' VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                       (at, title, '', pages, sheets, copies, 40, total, mode, 'A4',
                        'Epson WorkForce Pro WF-C579R', spiral, press, ink))


def main():
    pdf = sys.argv[1] if len(sys.argv) > 1 else '/tmp/sample.pdf'
    out = Path(sys.argv[2] if len(sys.argv) > 2 else '/tmp/shots')
    out.mkdir(parents=True, exist_ok=True)

    app = QApplication([])
    app.setLayoutDirection(Qt.RightToLeft)
    from main import load_fonts
    load_fonts()
    font = QFont(theme.FONT)
    font.setPointSizeF(11.0)
    app.setFont(font)
    app.setStyleSheet(theme.sheet())

    # آلة البناء بلا طابعة مثبتة: نعطي أسماء عيّنة حتى تبان النافذة بشكلها الكامل.
    from app import printjob
    printjob.available_printers = lambda: [
        'Epson WorkForce Pro WF-C579R', 'HP LaserJet M404dn', 'Canon i-SENSYS MF445dw']
    printjob.default_printer = lambda: 'Epson WorkForce Pro WF-C579R'
    printjob.paper_sizes_for = lambda name: ['A4', 'A5', 'A3', 'Letter', 'Legal', 'B5']

    for stale in ('/tmp/shots-settings.json', '/tmp/shots-sales.db'):
        Path(stale).unlink(missing_ok=True)
    settings = Settings('/tmp/shots-settings.json')
    settings.data['recent'] = [pdf]
    sales = SalesLog('/tmp/shots-sales.db')
    seed_sales(sales)

    window = MainWindow(settings, sales)
    window.resize(1440, 900)
    window.show()
    pump(app, 0.6)
    window.grab().save(str(out / '01-start.png'))

    window.load_document(pdf)
    pump(app, 2.5)
    window.viewer.goto_page(3)
    window.viewer.fit_page()
    window.viewer.viewport().update()
    pump(app, 2.0)
    window.viewer.viewport().repaint()
    pump(app, 1.2)
    window.grab().save(str(out / '02-reader.png'))

    dialog = PrintDialog(window.document, settings, sales, current_page=3, parent=window)
    dialog.resize(1440, 900)
    dialog.show()
    pump(app, 2.0)
    dialog.grab().save(str(out / '04-print.png'))
    dialog.close()

    editor = TextDialog(window.document, current_page=3, parent=window)
    editor.resize(1440, 900)
    editor.show()
    pump(app, 1.5)
    editor._point_picked(editor.canvas._to_points(editor.canvas._fit().center()))
    pump(app, 0.8)
    editor.grab().save(str(out / '05-edit.png'))
    editor.close()

    board = SalesWindow(sales, settings, window)
    board.resize(1440, 900)
    board.show()
    pump(app, 1.2)
    board.grab().save(str(out / '06-sales.png'))
    board.close()

    print('shots ->', out)


if __name__ == '__main__':
    main()
