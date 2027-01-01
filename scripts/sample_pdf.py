# -*- coding: utf-8 -*-
"""يصنع ملف PDF عربي عيّنة للاختبار ولتصوير الواجهة بلا شاشة.

    python scripts/sample_pdf.py /tmp/sample.pdf 24
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QMarginsF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (QFont, QFontDatabase, QPageLayout, QPageSize, QPainter,  # noqa: E402
                           QPdfWriter, QTextOption)
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.paths import assets_dir  # noqa: E402

LINES = [
    'تسمى الدالة التي يمكن كتابتها على الصورة ض = أس² + ب س + ج',
    'دالة تربيعية، حيث أ، ب، ج أعداد حقيقية، و أ ≠ ٠.',
    'تمثيلها البياني منحنٍ يعرف بالقطع المكافئ، يفتح نحو الأعلى إذا كان أ > ٠،',
    'ونحو الأسفل إذا كان أ < ٠.',
    'محور التماثل هو المستقيم س = - ب / ٢ أ، ورأس القطع المكافئ هو النقطة التي',
    'يتقطع فيها المحور.',
    'مثال: جد رأس القطع المكافئ للدالة ص = س² - ٨ س + ٤.',
    'الحل: نحسب الإحداثي السيني للرأس من العلاقة س = - ب / ٢ أ، ثم نعوض في',
    'المعادلة لنجد ص.',
]


def main():
    target = Path(sys.argv[1] if len(sys.argv) > 1 else '/tmp/sample.pdf')
    pages = int(sys.argv[2]) if len(sys.argv) > 2 else 24
    app = QApplication.instance() or QApplication([])
    families = {}
    for name in ('Tajawal-Regular.ttf', 'Tajawal-Bold.ttf'):
        path = assets_dir() / 'fonts' / name
        if path.is_file():
            font_id = QFontDatabase.addApplicationFont(str(path))
            for family in QFontDatabase.applicationFontFamilies(font_id):
                families[family] = family
    family = next(iter(families), 'Segoe UI')

    writer = QPdfWriter(str(target))
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait,
                                     QMarginsF(18, 18, 18, 18), QPageLayout.Millimeter))
    writer.setResolution(150)
    writer.setTitle('كتاب الرياضيات — السادس الإعدادي')
    painter = QPainter(writer)

    bold = QFont(family)
    bold.setPointSizeF(17)
    body = QFont(family)
    body.setPointSizeF(12)

    for page in range(pages):
        if page:
            writer.newPage()
        rect = QRectF(0, 0, writer.width(), writer.height())
        option = QTextOption(Qt.AlignRight)
        option.setTextDirection(Qt.RightToLeft)
        painter.setFont(bold)
        painter.setPen(Qt.black)
        painter.drawText(QRectF(rect.x(), rect.y(), rect.width(), rect.height() * 0.10),
                         'الفصل ::: الدوال التربيعية', option)
        painter.setFont(body)
        y = rect.y() + rect.height() * 0.14
        for line in LINES:
            painter.drawText(QRectF(rect.x(), y, rect.width(), rect.height() * 0.05), line, option)
            y += rect.height() * 0.045
        footer = QFont(family)
        footer.setPointSizeF(9)
        painter.setFont(footer)
        painter.drawText(QRectF(rect.x(), rect.bottom() - rect.height() * 0.06,
                                rect.width(), rect.height() * 0.05),
                         f'الرياضيات — السادس الإعدادي\t\t{page + 1}', option)
    painter.end()
    print('wrote', target, target.stat().st_size, 'bytes,', pages, 'pages')


if __name__ == '__main__':
    main()
