# -*- coding: utf-8 -*-
"""حماية الملف: كلمة سر تفتحه، وحجب صفحات (إزالة أو تفريغ).

كلها بـpypdf (رخصة BSD) وتُكتب في ملف جديد — الأصل ما ينلمس.
التشفير AES-256 إذا مكتبة cryptography موجودة (تجي مع البرنامج)، وإلا RC4-128
اللي يشتغل بلا أي إضافة.
"""
from pathlib import Path

from pypdf import PdfReader, PdfWriter

HIDE_MODES = [('remove', 'إزالة الصفحات'), ('blank', 'تفريغها بيضاء')]


class ProtectError(Exception):
    """رسالة عربية للمستخدم."""


def _pages_to_hide(total, text):
    """'3, 7-9' → [2, 6, 7, 8] (ترقيم من صفر). يقبل الأرقام العربية."""
    from .printjob import parse_pages

    if not (text or '').strip():
        return []
    try:
        return parse_pages(text, total)
    except Exception as error:
        raise ProtectError(str(error)) from error


def protect(source, target, password='', owner_password=None, hide='', mode='remove',
            allow_printing=True):
    """يحفظ نسخة محمية. يرجع (عدد الصفحات الناتجة، هل فيها كلمة سر)."""
    source = Path(source)
    target = Path(target)
    if not source.is_file():
        raise ProtectError('الملف غير موجود.')
    reader = PdfReader(str(source))
    total = len(reader.pages)
    hidden = set(_pages_to_hide(total, hide))
    if password:
        if len(password) < 4:
            raise ProtectError('كلمة السر قصيرة — أربعة أحرف على الأقل.')

    writer = PdfWriter()
    for index, page in enumerate(reader.pages):
        if index in hidden:
            if mode == 'remove':
                continue
            box = page.mediabox
            writer.add_blank_page(width=float(box.width), height=float(box.height))
            continue
        writer.add_page(page)

    if not len(writer.pages):
        raise ProtectError('كل الصفحات محجوبة — الملف بيطلع فاضي.')

    if password:
        algorithm = 'AES-256'
        try:
            import cryptography  # noqa: F401
        except Exception:
            algorithm = 'RC4-128'
        writer.encrypt(user_password=password,
                       owner_password=owner_password or password,
                       algorithm=algorithm)

    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'wb') as handle:
        writer.write(handle)
    return len(writer.pages), bool(password)
