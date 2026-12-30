# -*- coding: utf-8 -*-
"""وورد ← PDF: ثلاثة محرّكات بالترتيب، وأول واحد يشتغل هو اللي يحوّل.

1. مايكروسوفت وورد إن كان مثبّتاً: أعلى دقة، لأنه وورد نفسه هو اللي يصدّر.
2. ليبر أوفيس إن كان مثبّتاً: دقة عالية أيضاً وبلا وورد.
3. المحوّل الداخلي: يعمل على أي جهاز بلا تنصيب شي — يفكّ الملف إلى عناصره
   (عناوين، فقرات، جداول، صور) ويعيد بناءها بعربي RTL على صفحة A4.

الحد المعروف للمحوّل الداخلي: ما يطابق تنسيق وورد المعقّد (أعمدة، رؤوس
وتذييلات، مواضع عائمة، أنماط خطوط مخصّصة). النص والجداول والصور والاتجاه
تطلع صحيحة.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

WORD_FILTER = 'مستندات وورد (*.docx *.doc)'

ENGINE_NAMES = {
    'word': 'مايكروسوفت وورد',
    'libreoffice': 'ليبر أوفيس',
    'builtin': 'المحوّل الداخلي',
}


class WordToPdfError(Exception):
    """رسالة عربية تظهر للمستخدم."""


# ------------------------------------------------------------------ المحرّكات
def _word_installed() -> bool:
    if sys.platform != 'win32':
        return False
    try:
        import comtypes.client  # noqa: F401
    except Exception:
        return False
    try:
        import winreg
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                winreg.OpenKey(root, r'SOFTWARE\Classes\Word.Application')
                return True
            except OSError:
                continue
    except Exception:
        pass
    return False


def _soffice_path() -> str:
    if sys.platform == 'win32':
        candidates = []
        for base in (os.environ.get('ProgramFiles'), os.environ.get('ProgramFiles(x86)')):
            if base:
                candidates.append(Path(base) / 'LibreOffice' / 'program' / 'soffice.exe')
        for path in candidates:
            if path.is_file():
                return str(path)
        return ''
    for name in ('soffice', 'libreoffice'):
        found = shutil.which(name)
        if found:
            return found
    return ''


def engines() -> list[tuple[str, str]]:
    """المحرّكات المتاحة على هذا الجهاز، بالترتيب الذي نجرّبه."""
    found = []
    if _word_installed():
        found.append(('word', ENGINE_NAMES['word']))
    if _soffice_path():
        found.append(('libreoffice', ENGINE_NAMES['libreoffice']))
    found.append(('builtin', ENGINE_NAMES['builtin']))
    return found


def best_engine() -> str:
    return engines()[0][0]


# ------------------------------------------------------------------ التحويل
def convert(source, target, progress=None) -> str:
    """يحوّل source إلى target، ويرجّع مفتاح المحرّك اللي نجح."""
    source = Path(source)
    target = Path(target)
    if not source.is_file():
        raise WordToPdfError('ملف الوورد غير موجود.')
    if source.suffix.lower() not in ('.docx', '.doc'):
        raise WordToPdfError('اختر ملف وورد بامتداد .docx أو .doc')
    target.parent.mkdir(parents=True, exist_ok=True)

    last_error = ''
    for key, name in engines():
        if progress:
            progress(f'التحويل عبر {name}…')
        try:
            if key == 'word':
                _convert_word(source, target)
            elif key == 'libreoffice':
                _convert_libreoffice(source, target)
            else:
                _convert_builtin(source, target)
        except WordToPdfError:
            raise
        except Exception as error:                 # محرّك فشل: نجرّب اللي بعده
            last_error = str(error)
            continue
        if target.is_file() and target.stat().st_size > 0:
            return key
        last_error = last_error or 'ما طلع ملف من التحويل.'
    raise WordToPdfError(f'ما قدرنا نحوّل الملف. {last_error}'.strip())


def _convert_word(source: Path, target: Path) -> None:
    import comtypes.client
    word = comtypes.client.CreateObject('Word.Application')
    try:
        word.Visible = False
        document = word.Documents.Open(str(source.resolve()), ReadOnly=True,
                                       AddToRecentFiles=False)
        try:
            document.SaveAs(str(target.resolve()), FileFormat=17)   # wdFormatPDF
        finally:
            document.Close(False)
    finally:
        try:
            word.Quit()
        except Exception:
            pass


def _convert_libreoffice(source: Path, target: Path) -> None:
    soffice = _soffice_path()
    if not soffice:
        raise WordToPdfError('ليبر أوفيس غير مثبّت.')
    with tempfile.TemporaryDirectory() as folder:
        command = [soffice, '--headless', '--norestore', '--convert-to', 'pdf',
                   '--outdir', folder, str(source)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=180)
        made = Path(folder) / (source.stem + '.pdf')
        if not made.is_file():
            raise WordToPdfError((result.stderr or result.stdout or 'ليبر أوفيس ما أنتج ملفاً.').strip())
        shutil.move(str(made), str(target))


# ------------------------------------------------------------ المحوّل الداخلي
STYLE_SHEET = """
body { font-family: 'Tajawal'; font-size: 12pt; color: #000000; }
p { direction: rtl; text-align: right; margin: 0 0 8pt 0; }
h1 { direction: rtl; text-align: right; font-size: 20pt; margin: 0 0 10pt 0; }
h2 { direction: rtl; text-align: right; font-size: 16pt; margin: 12pt 0 8pt 0; }
h3, h4, h5, h6 { direction: rtl; text-align: right; font-size: 13pt; margin: 10pt 0 6pt 0; }
ul, ol { direction: rtl; margin: 0 18pt 8pt 0; }
li { text-align: right; }
table { border-collapse: collapse; direction: rtl; margin: 6pt 0 10pt 0; }
td, th { border: 1px solid #808080; padding: 4pt 6pt; direction: rtl; text-align: right; }
img { max-width: 100%; }
"""


def _convert_builtin(source: Path, target: Path) -> None:
    if source.suffix.lower() == '.doc':
        raise WordToPdfError('ملفات .doc القديمة تحتاج وورد أو ليبر أوفيس مثبّتاً.')
    try:
        import mammoth
    except Exception:
        raise WordToPdfError('المحوّل الداخلي غير متوفّر بهذه النسخة.')

    from PySide6.QtCore import QMarginsF, QSizeF, Qt
    from PySide6.QtGui import QPageSize, QPageLayout, QPdfWriter, QTextDocument, QTextOption

    images = tempfile.mkdtemp(prefix='multaqa-word-')

    def save_image(image):
        """نحفظ صور المستند بملفات مؤقتة لأن محرّك النص ما يقرأ data: URLs."""
        with image.open() as stream:
            data = stream.read()
        name = f'{len(os.listdir(images)):03d}{image.content_type.replace("image/", ".")}'
        path = Path(images) / name
        path.write_bytes(data)
        return {'src': str(path)}

    try:
        with open(source, 'rb') as stream:
            html = mammoth.convert_to_html(stream, convert_image=mammoth.images.img_element(save_image)).value
        if not html.strip():
            raise WordToPdfError('الملف فاضي — ما فيه نص ولا جدول.')

        document = QTextDocument()
        option = QTextOption()
        option.setTextDirection(Qt.RightToLeft)
        option.setAlignment(Qt.AlignRight)
        document.setDefaultTextOption(option)
        document.setDefaultStyleSheet(STYLE_SHEET)
        document.setHtml(f'<div dir="rtl">{html}</div>')

        writer = QPdfWriter(str(target))
        writer.setPageSize(QPageSize(QPageSize.A4))
        writer.setPageMargins(QMarginsF(15, 15, 15, 15), QPageLayout.Millimeter)
        writer.setResolution(300)
        writer.setTitle(source.stem)
        rect = writer.pageLayout().paintRectPixels(writer.resolution())
        document.setPageSize(QSizeF(rect.width() * 72 / writer.resolution(),
                                    rect.height() * 72 / writer.resolution()))
        document.print_(writer)
    finally:
        shutil.rmtree(images, ignore_errors=True)
