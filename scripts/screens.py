# -*- coding: utf-8 -*-
"""يصوّر الواجهة بلا شاشة (offscreen) — للاختبار وإرفاق الصور مع التسليم."""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFont, QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import theme  # noqa: E402
from app.paths import assets_dir  # noqa: E402
from app.sales import SalesLog  # noqa: E402
from app.settings import Settings  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.print_dialog import PrintDialog  # noqa: E402


def pump(app, seconds=1.2):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def main():
    pdf = sys.argv[1] if len(sys.argv) > 1 else '/downloads/كتاب-الرياضيات-السادس-الإعدادي.pdf'
    out = Path(sys.argv[2] if len(sys.argv) > 2 else '/workspace/shots')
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
    # على ويندوز تطلع طابعاته الحقيقية من النظام.
    from app import printjob
    printjob.available_printers = lambda: [
        'Epson WorkForce Pro WF-C579R', 'HP LaserJet M404dn', 'Canon i-SENSYS MF445dw']
    printjob.default_printer = lambda: 'Epson WorkForce Pro WF-C579R'
    printjob.paper_sizes_for = lambda name: ['A4', 'A5', 'A3', 'Letter', 'Legal', 'B5']

    settings = Settings('/tmp/shots-settings.json')
    settings.data['recent'] = [pdf]
    sales = SalesLog('/tmp/shots-sales.db')

    window = MainWindow(settings, sales)
    window.resize(1400, 900)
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

    window.search_box.setText('المتتابعة')
    pump(app, 5.0)
    window.grab().save(str(out / '03-search.png'))

    dialog = PrintDialog(window.document, settings, sales, current_page=3, parent=window)
    dialog.resize(1020, 760)
    dialog.show()
    pump(app, 2.0)
    dialog.grab().save(str(out / '04-print.png'))
    dialog.close()

    window.edit_mode_panel = None
    print('shots ->', out)


if __name__ == '__main__':
    main()
