# -*- coding: utf-8 -*-
"""عمليات على الملف: حفظ الخطة، استخراج صفحات، دمج ملفات.

كلها بـpypdf (رخصة BSD) وتشتغل على نسخة جديدة — الملف الأصلي ما ينكتب عليه.
"""
from pathlib import Path

from pypdf import PdfReader, PdfWriter


class OpError(Exception):
    """رسالة عربية للمستخدم."""


def save_plan(document, target):
    """يكتب خطة العرض الحالية إلى ملف جديد (نفس الترتيب والدوران)."""
    reader = PdfReader(document.path)
    writer = PdfWriter()
    for spec in document.plan.specs:
        if spec.source is None:
            width, height = spec.blank
            writer.add_blank_page(width=width, height=height)
            continue
        page = reader.pages[spec.source]
        writer.add_page(page)
        if spec.rotation:
            base = int(page.get('/Rotate', 0) or 0)
            writer.pages[-1].rotate((base + spec.rotation) % 360 - base)
    target = Path(target)
    with open(target, 'wb') as handle:
        writer.write(handle)
    return target


def extract_pages(document, indices, target):
    """يحفظ الصفحات المختارة فقط في ملف جديد."""
    reader = PdfReader(document.path)
    writer = PdfWriter()
    picked = 0
    for index in indices:
        spec = document.plan.specs[index]
        if spec.source is None:
            width, height = spec.blank
            writer.add_blank_page(width=width, height=height)
        else:
            page = reader.pages[spec.source]
            writer.add_page(page)
            if spec.rotation:
                writer.pages[-1].rotate(spec.rotation)
        picked += 1
    if not picked:
        raise OpError('ما اخترت صفحات.')
    target = Path(target)
    with open(target, 'wb') as handle:
        writer.write(handle)
    return target


def merge_files(paths, target, progress=None):
    """يدمج ملفات PDF بالترتيب المعطى في ملف واحد."""
    writer = PdfWriter()
    total = len(paths)
    for position, path in enumerate(paths, start=1):
        try:
            reader = PdfReader(str(path))
            for page in reader.pages:
                writer.add_page(page)
        except Exception as error:
            raise OpError(f'ما قدرنا نقرأ {Path(path).name}') from error
        if progress is not None:
            progress(position, total)
    target = Path(target)
    with open(target, 'wb') as handle:
        writer.write(handle)
    return target
