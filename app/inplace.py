# -*- coding: utf-8 -*-
"""تعديل النص في مكانه: نحذف الحروف القديمة من محتوى الصفحة ونكتب البديل بنفس الموضع.

الفرق عن الطريقة القديمة (صندوق يتغطى ويُكتب فوقه):
هنا الحروف القديمة تُحذف فعلاً من محتوى الصفحة، فالنسخ والبحث يعطون النص
الجديد، والخلفية تبقى خلفية الصفحة نفسها.

الطريقة:
١. pdfium يعطينا صناديق الحروف ومواضعها ونوع خطها ومقاسه.
٢. نقرأ محتوى الصفحة (مشغّلات النص Tj/TJ) ونتتبّع مصفوفة النص لنعرف أي
   حرف طلع من أي مشغّل وفي أي موضع.
٣. نحذف الحروف الواقعة داخل السطر المختار، ونعيد بناء مصفوفة TJ بتعويض
   المسافات حتى لا يتحرك باقي النص ولا نقطة.
٤. نكتب البديل في نهاية محتوى الصفحة بخط Identity-H جديد يشير إلى نفس
   برنامج الخط المدمج (أو أقرب خط عندنا إذا كان المدمج ناقصاً).

الحدود المعروفة: ما فيه إعادة تدفّق — باقي الفقرة ثابتة، والبديل الأطول من
الأصلي يمتد على جاره إلا إذا اخترنا ضغطه على عرض السطر.
"""
from __future__ import annotations

import math
from ctypes import byref, c_int, c_uint, create_string_buffer
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QRawFont, QTextLayout, QTextOption
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, ByteStringObject, DecodedStreamObject, DictionaryObject,
                           FloatObject, NameObject, NumberObject, TextStringObject)

TOLERANCE = 3.0          # نقاط: تسامح ضمّ الحروف في سطر واحد
DEFAULT_DESCENT = 0.22   # نسبة النزول عن قاعدة السطر إذا ما عرفناها من الخط


class InplaceError(Exception):
    """رسالة عربية للمستخدم."""


# ------------------------------------------------------------------ أدوات pdfium
def _font_info(textpage, index):
    from pypdfium2 import raw as fpdf
    buf = create_string_buffer(256)
    flags = c_int(0)
    try:
        fpdf.FPDFText_GetFontInfo(textpage.raw, index, buf, 256, byref(flags))
    except Exception:
        return ''
    return buf.value.decode('utf-8', 'replace')


def _font_size(textpage, index):
    from pypdfium2 import raw as fpdf
    try:
        return float(fpdf.FPDFText_GetFontSize(textpage.raw, index))
    except Exception:
        return 0.0


def _fill_colour(textpage, index):
    from pypdfium2 import raw as fpdf
    red, green, blue, alpha = c_uint(0), c_uint(0), c_uint(0), c_uint(0)
    try:
        ok = fpdf.FPDFText_GetFillColor(textpage.raw, index, byref(red), byref(green),
                                        byref(blue), byref(alpha))
    except Exception:
        return None
    if not ok:
        return None
    return (red.value / 255.0, green.value / 255.0, blue.value / 255.0)


def runs(textpage, tolerance=TOLERANCE):
    """سطور النص: نص، صندوق (يسار، تحت، يمين، فوق) بإحداثيات الصفحة، خط، مقاس، لون."""
    total = textpage.count_chars()
    rows = {}
    for position in range(total):
        try:
            left, bottom, right, top = textpage.get_charbox(position)
        except Exception:
            continue
        char = textpage.get_text_range(position, 1) or ''
        if char in '\r\n':
            continue
        if right <= left or top <= bottom:
            # حرف بلا مساحة (مسافة أو محرف تحكم): نحتفظ به للنص فقط
            key = round((bottom + top) / 2 / tolerance) if top or bottom else None
            if key is not None:
                rows.setdefault(key, []).append((position, left, bottom, right, top, char, False))
            continue
        key = round((bottom + top) / 2 / tolerance)
        rows.setdefault(key, []).append((position, left, bottom, right, top, char, True))

    out = []
    for key in sorted(rows, reverse=True):
        chars = sorted(rows[key], key=lambda item: item[0])
        text = ''.join(item[5] for item in chars).strip()
        drawn = [item for item in chars if item[6]]
        if not text or not drawn:
            continue
        left = min(item[1] for item in drawn)
        right = max(item[3] for item in drawn)
        bottom = min(item[2] for item in drawn)
        top = max(item[4] for item in drawn)
        mid = drawn[len(drawn) // 2][0]
        size = _font_size(textpage, mid) or max(5.0, (top - bottom) * 0.92)
        out.append({
            'text': text,
            'box': (left, bottom, right, top),
            'size': size,
            'font': _font_info(textpage, mid),
            'colour': _fill_colour(textpage, mid),
            'chars': [item[0] for item in drawn],
        })
    return out


def run_at(textpage, x, y, tolerance=6.0):
    """السطر الواقع تحت النقطة (نقاط، أصلها أسفل يسار): نصه وصندوقه.

    نبدأ من الحرف اللي تحت المؤشر ونمتد يمين ويسار على نفس القاعدة،
    فنلتقط السطر كما يلمسه المستخدم بالضبط.
    """
    from pypdfium2 import raw as fpdf
    try:
        index = int(fpdf.FPDFText_GetCharIndexAtPos(textpage.raw, float(x), float(y),
                                                    float(tolerance), float(tolerance)))
    except Exception:
        return None
    if index < 0:
        return None
    total = textpage.count_chars()

    def box_of(position):
        try:
            left, bottom, right, top = textpage.get_charbox(position)
        except Exception:
            return None
        if right <= left or top <= bottom:
            return None
        return (left, bottom, right, top)

    start = box_of(index)
    if start is None:
        for step in (-1, 1):
            probe = index + step
            if 0 <= probe < total and box_of(probe) is not None:
                index, start = probe, box_of(probe)
                break
        else:
            return None
    size = _font_size(textpage, index) or max(4.0, (start[3] - start[1]))
    slack = max(2.0, size * 0.35)

    def same_line(box):
        return abs(box[1] - start[1]) <= slack

    left, bottom, right, top = start
    first = last = index
    for direction in (-1, 1):
        cursor = index + direction
        edge = left if direction < 0 else right
        while 0 <= cursor < total:
            box = box_of(cursor)
            if box is None:
                cursor += direction
                continue
            if not same_line(box):
                break
            gap = (edge - box[2]) if direction < 0 else (box[0] - edge)
            if gap > max(6.0, size * 0.9):
                break
            left, bottom, right, top = (min(left, box[0]), min(bottom, box[1]),
                                        max(right, box[2]), max(top, box[3]))
            edge = left if direction < 0 else right
            if direction < 0:
                first = cursor
            else:
                last = cursor
            cursor += direction

    text = textpage.get_text_range(first, last - first + 1) or ''
    return {'text': text.strip(),
            'box': (left, bottom, right, top),
            'size': size,
            'font': _font_info(textpage, index),
            'colour': _fill_colour(textpage, index)}


# ------------------------------------------------------------------ مصفوفات PDF
IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _mul(first, second):
    a1, b1, c1, d1, e1, f1 = first
    a2, b2, c2, d2, e2, f2 = second
    return (a1 * a2 + b1 * c2, a1 * b2 + b1 * d2,
            c1 * a2 + d1 * c2, c1 * b2 + d1 * d2,
            e1 * a2 + f1 * c2 + e2, e1 * b2 + f1 * d2 + f2)


def _apply(matrix, x, y):
    return (matrix[0] * x + matrix[2] * y + matrix[4],
            matrix[1] * x + matrix[3] * y + matrix[5])


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


# ------------------------------------------------------------------ مقاسات الخطوط
def _width_table(font):
    """جدول عرض الحروف: (هل هو CID بترميز بايتين, dict(code -> عرض/1000))."""
    subtype = str(font.get('/Subtype', ''))
    widths = {}
    if subtype == '/Type0':
        descendants = font.get('/DescendantFonts')
        descendant = descendants[0].get_object() if descendants else font
        table = descendant.get('/W')
        if table:
            items = [item.get_object() if hasattr(item, 'get_object') else item for item in table]
            index = 0
            while index < len(items):
                first = items[index]
                if index + 1 < len(items) and isinstance(items[index + 1], (list, ArrayObject)):
                    for offset, width in enumerate(items[index + 1]):
                        widths[int(first) + offset] = _number(width)
                    index += 2
                elif index + 2 < len(items):
                    start, end, width = int(first), int(items[index + 1]), _number(items[index + 2])
                    for code in range(start, min(end, start + 65535) + 1):
                        widths[code] = width
                    index += 3
                else:
                    break
        default = _number(descendant.get('/DW', 1000)) or 1000.0
        return True, widths, default

    first_char = int(_number(font.get('/FirstChar', 0)))
    table = font.get('/Widths')
    if table:
        for offset, width in enumerate(table):
            widths[first_char + offset] = _number(width)
    descriptor = font.get('/FontDescriptor')
    default = 500.0
    if descriptor:
        default = _number(descriptor.get_object().get('/MissingWidth', 500)) or 500.0
    return False, widths, default


def _codes(data, two_bytes):
    if two_bytes:
        return [data[i] * 256 + data[i + 1] for i in range(0, len(data) - 1, 2)]
    return list(data)


def _string_of(codes, two_bytes):
    if two_bytes:
        return bytes(b for code in codes for b in (code >> 8, code & 0xFF))
    return bytes(codes)


# ------------------------------------------------------------------ قراءة المشغّلات
def _page_fonts(page):
    resources = page.get('/Resources')
    if resources is None:
        return {}
    resources = resources.get_object()
    fonts = resources.get('/Font')
    if fonts is None:
        return {}
    fonts = fonts.get_object()
    out = {}
    for name, reference in fonts.items():
        try:
            out[str(name)] = reference.get_object()
        except Exception:
            continue
    return out


def _scan(operations, fonts):
    """يمشي على مشغّلات الصفحة ويرجع لكل مشغّل نص الحروف اللي طلعها ومواضعها."""
    ctm = IDENTITY
    stack = []
    tm = tlm = IDENTITY
    font = None
    size = 12.0
    spacing = word_spacing = 0.0
    scale = 1.0
    leading = 0.0
    rise = 0.0
    colour = (0.0, 0.0, 0.0)
    results = []
    for position, (operands, operator) in enumerate(operations):
        try:
            if operator == b'q':
                stack.append(ctm)
            elif operator == b'Q':
                ctm = stack.pop() if stack else IDENTITY
            elif operator == b'cm' and len(operands) >= 6:
                matrix = tuple(_number(value) for value in operands[:6])
                ctm = _mul(matrix, ctm)
            elif operator == b'BT':
                tm = tlm = IDENTITY
            elif operator == b'Tf' and len(operands) >= 2:
                font = str(operands[0])
                size = _number(operands[1]) or size
            elif operator == b'Td' and len(operands) >= 2:
                tlm = _mul((1.0, 0.0, 0.0, 1.0, _number(operands[0]), _number(operands[1])), tlm)
                tm = tlm
            elif operator == b'TD' and len(operands) >= 2:
                leading = -_number(operands[1])
                tlm = _mul((1.0, 0.0, 0.0, 1.0, _number(operands[0]), _number(operands[1])), tlm)
                tm = tlm
            elif operator == b'Tm' and len(operands) >= 6:
                tlm = tuple(_number(value) for value in operands[:6])
                tm = tlm
            elif operator == b'T*':
                tlm = _mul((1.0, 0.0, 0.0, 1.0, 0.0, -leading), tlm)
                tm = tlm
            elif operator == b'TL' and operands:
                leading = _number(operands[0])
            elif operator == b'Tc' and operands:
                spacing = _number(operands[0])
            elif operator == b'Tw' and operands:
                word_spacing = _number(operands[0])
            elif operator == b'Tz' and operands:
                scale = _number(operands[0]) / 100.0 or 1.0
            elif operator == b'Ts' and operands:
                rise = _number(operands[0])
            elif operator in (b'rg', b'g', b'k', b'sc', b'scn'):
                values = [_number(value) for value in operands]
                if operator == b'rg' and len(values) >= 3:
                    colour = tuple(values[:3])
                elif operator == b'g' and values:
                    colour = (values[0],) * 3
                elif operator == b'k' and len(values) >= 4:
                    c, m, y, k = values[:4]
                    colour = ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
                elif values and len(values) >= 3:
                    colour = tuple(values[:3])
            elif operator in (b'Tj', b'TJ', b"'", b'"'):
                if operator == b"'":
                    tlm = _mul((1.0, 0.0, 0.0, 1.0, 0.0, -leading), tlm)
                    tm = tlm
                elif operator == b'"' and len(operands) >= 3:
                    word_spacing = _number(operands[0])
                    spacing = _number(operands[1])
                    tlm = _mul((1.0, 0.0, 0.0, 1.0, 0.0, -leading), tlm)
                    tm = tlm
                glyphs = _show_glyphs(operands[-1], font, fonts, tm, ctm, size, scale,
                                      spacing, word_spacing, rise)
                if glyphs:
                    results.append({'index': position, 'operator': operator,
                                    'glyphs': glyphs, 'colour': colour,
                                    'baseline': _apply(_mul(tm, ctm), 0.0, rise)[1],
                                    'size': size * abs(_mul(tm, ctm)[3] or 1.0),
                                    'font': font})
        except Exception:
            continue
    return results


def _show_glyphs(payload, font_name, fonts, tm, ctm, size, scale, spacing, word_spacing, rise):
    """يحسب موضع كل حرف داخل مشغّل عرض واحد."""
    font = fonts.get(font_name or '')
    if font is None:
        return []
    two_bytes, widths, default = _width_table(font)
    matrix = _mul(tm, ctm)
    origin_x, origin_y = _apply(matrix, 0.0, rise)
    step_x = matrix[0] * scale
    step_y = matrix[1] * scale
    glyphs = []

    def add(data, extra=0.0):
        nonlocal origin_x, origin_y
        for code in _codes(data, two_bytes):
            width = widths.get(code, default) / 1000.0 * size
            advance = width + spacing
            if code == 32:
                advance += word_spacing
            start_x, start_y = origin_x + extra * matrix[0], origin_y + extra * matrix[1]
            glyphs.append({
                'code': code,
                'x0': min(start_x, start_x + advance * step_x),
                'x1': max(start_x, start_x + advance * step_x),
                'y0': start_y,
                'y1': start_y + size * abs(matrix[3]) * 0.7,
                'baseline': start_y,
                'advance': advance * abs(step_x) if step_x else advance,
            })
            origin_x += advance * step_x
            origin_y += advance * step_y
        return len(data)

    if isinstance(payload, (list, ArrayObject)):
        pending = 0.0
        for item in payload:
            if isinstance(item, (int, float)) or hasattr(item, 'as_numeric'):
                try:
                    pending += -_number(item) / 1000.0 * size * scale
                except Exception:
                    pending = pending
            else:
                data = _raw(item)
                add(data, pending)
                pending = 0.0
    else:
        add(_raw(payload))
    return glyphs


def _raw(value):
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    if hasattr(value, 'original_bytes'):
        return value.original_bytes
    if hasattr(value, 'get_original_bytes'):
        return value.get_original_bytes()
    return str(value).encode('latin-1', 'replace')


# ------------------------------------------------------------------ تشكيل البديل
def _is_rtl(text):
    for char in text:
        if '\u0590' <= char <= '\u08FF' or '\uFB1D' <= char <= '\uFDFF' or '\uFE70' <= char <= '\uFEFF':
            return True
    return False


def _advance(point):
    """Qt يرجع العرض QPointF أو رقم — نأخذ المقدار الأفقي."""
    try:
        return float(point.x())
    except AttributeError:
        return float(point)


def _load_font(font_path):
    raw = QRawFont(str(font_path), 1000.0) if font_path else QRawFont()
    if not raw.isValid():
        raise InplaceError('ما قدرنا نقرأ الخط.')
    return raw


def _missing_chars(raw, text):
    return [char for char in text if char.strip() and not raw.supportsCharacter(char)]


def _shape(text, font_path, pixel_size=1000.0):
    """يشكّل النص بالخط المعطى ويرجع الحروف (معرّف، موضع، عرض) والعرض الكلي."""
    raw = font_path if isinstance(font_path, QRawFont) else _load_font(font_path)
    missing = _missing_chars(raw, text)
    layout = QTextLayout(text)
    layout.setRawFont(raw)
    option = QTextOption()
    option.setTextDirection(Qt.RightToLeft if _is_rtl(text) else Qt.LeftToRight)
    layout.setTextOption(option)
    layout.beginLayout()
    line = layout.createLine()
    line.setLineWidth(1e6)
    layout.endLayout()
    glyphs = []
    for run in line.glyphRuns():
        indexes = list(run.glyphIndexes())
        positions = list(run.positions())
        try:
            strings = list(run.stringIndexes())
        except Exception:
            strings = []
        for order, glyph in enumerate(indexes):
            cluster = strings[order] if order < len(strings) else -1
            glyphs.append({'id': int(glyph),
                           'x': float(positions[order].x()) if order < len(positions) else 0.0,
                           'cluster': int(cluster)})
    if not glyphs:
        raise InplaceError('ما قدرنا نشكّل النص.')
    widths = list(raw.advancesForGlyphIndexes([glyph['id'] for glyph in glyphs]))
    widths = [_advance(width) for width in widths]
    total = sum(widths)
    for glyph, width in zip(glyphs, widths):
        glyph['advance'] = float(width)
    return glyphs, total, missing, raw


# ------------------------------------------------------------------ بناء الخط الجديد
def _tounicode(entries):
    lines = ['/CIDInit /ProcSet findresource begin', '12 dict begin', 'begincmap',
             '/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def',
             '/CMapName /Adobe-Identity-UCS def', '/CMapType 2 def',
             '1 begincodespacerange', '<0000> <FFFF>', 'endcodespacerange']
    items = list(entries.items())
    for start in range(0, len(items), 100):
        chunk = items[start:start + 100]
        lines.append(f'{len(chunk)} beginbfchar')
        for code, text in chunk:
            encoded = ''.join(f'{ord(char):04X}' for char in text[:4])
            lines.append(f'<{code:04X}> <{encoded}>')
        lines.append('endbfchar')
    lines += ['endcmap', 'CMapName currentdict /CMap defineresource pop', 'end', 'end']
    return '\n'.join(lines).encode('ascii')


def _font_cmap(font_bytes):
    """خريطة معرّف الحرف إلى المحرف من جدول cmap داخل الخط (بلا مكتبات)."""
    import struct
    table = {}
    try:
        if len(font_bytes) < 12:
            return table
        base = 0
        if font_bytes[:4] == b'ttcf':
            base = struct.unpack('>I', font_bytes[16:20])[0]
        count = struct.unpack('>H', font_bytes[base + 4:base + 6])[0]
        cmap_offset = None
        for index in range(count):
            entry = base + 12 + index * 16
            tag = font_bytes[entry:entry + 4]
            if tag == b'cmap':
                cmap_offset = struct.unpack('>I', font_bytes[entry + 8:entry + 12])[0]
                break
        if cmap_offset is None:
            return table
        subtables = struct.unpack('>H', font_bytes[cmap_offset + 2:cmap_offset + 4])[0]
        best = None
        for index in range(subtables):
            entry = cmap_offset + 4 + index * 8
            platform, encoding, offset = struct.unpack('>HHI', font_bytes[entry:entry + 8])
            position = cmap_offset + offset
            fmt = struct.unpack('>H', font_bytes[position:position + 2])[0]
            rank = {(3, 10): 3, (3, 1): 2, (0, 4): 3, (0, 3): 2}.get((platform, encoding), 1)
            if fmt in (4, 12) and (best is None or rank > best[0]):
                best = (rank, position, fmt)
        if best is None:
            return table
        _, position, fmt = best
        if fmt == 12:
            groups = struct.unpack('>I', font_bytes[position + 12:position + 16])[0]
            for index in range(groups):
                entry = position + 16 + index * 12
                start, end, glyph = struct.unpack('>III', font_bytes[entry:entry + 12])
                for code in range(start, min(end, start + 2000) + 1):
                    table.setdefault(glyph + (code - start), chr(code))
        else:
            segments = struct.unpack('>H', font_bytes[position + 6:position + 8])[0] // 2
            ends_at = position + 14
            starts_at = ends_at + segments * 2 + 2
            deltas_at = starts_at + segments * 2
            ranges_at = deltas_at + segments * 2
            for index in range(segments):
                end = struct.unpack('>H', font_bytes[ends_at + index * 2:ends_at + index * 2 + 2])[0]
                start = struct.unpack('>H', font_bytes[starts_at + index * 2:starts_at + index * 2 + 2])[0]
                delta = struct.unpack('>h', font_bytes[deltas_at + index * 2:deltas_at + index * 2 + 2])[0]
                range_offset = struct.unpack('>H', font_bytes[ranges_at + index * 2:ranges_at + index * 2 + 2])[0]
                if start > end or start == 0xFFFF:
                    continue
                for code in range(start, min(end, start + 2000) + 1):
                    if range_offset == 0:
                        glyph = (code + delta) & 0xFFFF
                    else:
                        where = ranges_at + index * 2 + range_offset + (code - start) * 2
                        if where + 2 > len(font_bytes):
                            continue
                        glyph = struct.unpack('>H', font_bytes[where:where + 2])[0]
                        if glyph:
                            glyph = (glyph + delta) & 0xFFFF
                    if glyph:
                        table.setdefault(glyph, chr(code))
    except Exception:
        return table
    return table


def _font_objects(writer, font_bytes, glyphs, clusters, base_name):
    widths = {}
    for glyph in glyphs:
        widths.setdefault(glyph['id'], glyph['advance'])

    program = DecodedStreamObject()
    program.set_data(font_bytes)
    program[NameObject('/Length1')] = NumberObject(len(font_bytes))
    program_ref = writer._add_object(program)

    descriptor = DictionaryObject({
        NameObject('/Type'): NameObject('/FontDescriptor'),
        NameObject('/FontName'): NameObject('/' + base_name),
        NameObject('/Flags'): NumberObject(4),
        NameObject('/FontBBox'): ArrayObject([NumberObject(-500), NumberObject(-400),
                                              NumberObject(1500), NumberObject(1100)]),
        NameObject('/ItalicAngle'): NumberObject(0),
        NameObject('/Ascent'): NumberObject(1000),
        NameObject('/Descent'): NumberObject(-300),
        NameObject('/CapHeight'): NumberObject(700),
        NameObject('/StemV'): NumberObject(80),
        NameObject('/FontFile2'): program_ref,
    })
    descriptor_ref = writer._add_object(descriptor)

    width_array = ArrayObject()
    for code in sorted(widths):
        width_array.append(NumberObject(code))
        width_array.append(ArrayObject([NumberObject(int(round(widths[code])))]))
    cid_font = DictionaryObject({
        NameObject('/Type'): NameObject('/Font'),
        NameObject('/Subtype'): NameObject('/CIDFontType2'),
        NameObject('/BaseFont'): NameObject('/' + base_name),
        NameObject('/CIDSystemInfo'): DictionaryObject({
            NameObject('/Registry'): TextStringObject('Adobe'),
            NameObject('/Ordering'): TextStringObject('Identity'),
            NameObject('/Supplement'): NumberObject(0),
        }),
        NameObject('/FontDescriptor'): descriptor_ref,
        NameObject('/DW'): NumberObject(1000),
        NameObject('/W'): width_array,
        NameObject('/CIDToGIDMap'): NameObject('/Identity'),
    })
    cid_ref = writer._add_object(cid_font)

    cmap = DecodedStreamObject()
    cmap.set_data(_tounicode(clusters))
    cmap_ref = writer._add_object(cmap)

    type0 = DictionaryObject({
        NameObject('/Type'): NameObject('/Font'),
        NameObject('/Subtype'): NameObject('/Type0'),
        NameObject('/BaseFont'): NameObject('/' + base_name),
        NameObject('/Encoding'): NameObject('/Identity-H'),
        NameObject('/DescendantFonts'): ArrayObject([cid_ref]),
        NameObject('/ToUnicode'): cmap_ref,
    })
    return writer._add_object(type0)


# ------------------------------------------------------------------ التنفيذ
def _embedded_font(fonts, name):
    font = fonts.get(name or '')
    if font is None:
        return None, str(font.get('/BaseFont', '')) if font else ''
    base = str(font.get('/BaseFont', '')).lstrip('/')
    candidates = [font]
    if str(font.get('/Subtype', '')) == '/Type0':
        descendants = font.get('/DescendantFonts')
        if descendants:
            candidates = [descendants[0].get_object()]
    for candidate in candidates:
        descriptor = candidate.get('/FontDescriptor')
        if descriptor is None:
            continue
        descriptor = descriptor.get_object()
        for key in ('/FontFile2', '/FontFile3', '/FontFile'):
            stream = descriptor.get(key)
            if stream is None:
                continue
            try:
                return stream.get_object().get_data(), base
            except Exception:
                continue
    return None, base


def _fallback_font(base_name):
    from .paths import assets_dir
    folder = assets_dir() / 'fonts'
    bold = 'bold' in base_name.lower() or 'black' in base_name.lower()
    wanted = ['Tajawal-Bold.ttf', 'Tajawal-Regular.ttf'] if bold else \
             ['Tajawal-Regular.ttf', 'Tajawal-Bold.ttf']
    for name in wanted:
        path = folder / name
        if path.is_file():
            return path
    for path in sorted(folder.glob('*.ttf')):
        return path
    return None


def _inside(glyph, box, tolerance):
    centre_x = (glyph['x0'] + glyph['x1']) / 2
    centre_y = glyph['baseline']
    left, bottom, right, top = box
    return (left - tolerance <= centre_x <= right + tolerance
            and bottom - tolerance * 2 <= centre_y <= top + tolerance * 2)


def _rebuild_show(operands, operator, keep, two_bytes, size, scale):
    """يعيد بناء مشغّل TJ/Tj بعد حذف الحروف غير المطلوبة، مع تعويض المسافات."""
    payload = operands[-1]
    pieces = []
    pending = 0.0

    def flush(text_codes):
        nonlocal pending
        if not text_codes:
            return
        if abs(pending) > 0.01:
            pieces.append(FloatObject(round(-pending * 1000.0 / max(0.01, size * scale), 3)))
            pending = 0.0
        pieces.append(ByteStringObject(_string_of(text_codes, two_bytes)))

    def walk(data, offset):
        nonlocal pending
        codes = _codes(data, two_bytes)
        kept = []
        for order, code in enumerate(codes):
            if keep[offset + order]:
                kept.append(code)
            else:
                pending += 1.0  # يضبط لاحقاً بعرض الحرف الحقيقي
                if kept:
                    flush(kept)
                    kept = []
        flush(kept)

    if isinstance(payload, (list, ArrayObject)):
        offset = 0
        for item in payload:
            if isinstance(item, (int, float)) or hasattr(item, 'as_numeric'):
                pending += -_number(item) / 1000.0 * size * scale
            else:
                data = _raw(item)
                walk(data, offset)
                offset += len(_codes(data, two_bytes))
    else:
        walk(_raw(payload), 0)
    if not pieces:
        return None
    if len(pieces) == 1 and isinstance(pieces[0], ByteStringObject):
        return ([pieces[0]], b'Tj')
    return (ArrayObject(pieces), b'TJ')


def replace(pdf_path, index, box, new_text, out_path, fit=False):
    """يستبدل السطر الواقع داخل box بالنص الجديد ويحفظ الملف في out_path."""
    new_text = (new_text or '').strip()
    if not new_text:
        raise InplaceError('ما فيه نص جديد.')
    reader = PdfReader(str(pdf_path))
    writer = PdfWriter(clone_from=str(pdf_path))
    page = writer.pages[index]
    fonts = _page_fonts(page)
    if not fonts:
        raise InplaceError('هذي الصفحة ما فيها نص قابل للتعديل.')

    from pypdf.generic import ContentStream
    stream = ContentStream(page.get_contents(), writer)
    operations = list(stream.operations)
    scanned = _scan(operations, fonts)

    targets = []
    for entry in scanned:
        inside = [glyph for glyph in entry['glyphs'] if _inside(glyph, box, TOLERANCE)]
        if inside:
            targets.append((entry, inside))
    if not targets:
        raise InplaceError('ما لقينا نص قابل للحذف في هذا الموضع — جرّب الصندوق اليدوي.')

    keep_map = {}
    geometry = {}
    for entry, inside in targets:
        keep = [not _inside(glyph, box, TOLERANCE) for glyph in entry['glyphs']]
        keep_map[entry['index']] = keep
        for glyph in inside:
            geometry.setdefault('left', glyph['x0'])
            geometry['left'] = min(geometry['left'], glyph['x0'])
            geometry['right'] = max(geometry.get('right', glyph['x1']), glyph['x1'])
            geometry['baseline'] = glyph['baseline']
        geometry['colour'] = entry['colour']
        geometry['font'] = entry['font']
        geometry['size'] = entry['size']

    if 'baseline' not in geometry:
        raise InplaceError('ما قدرنا نحدد قاعدة السطر.')

    # حذف الحروف القديمة من محتوى الصفحة
    first = targets[0][0]
    font_obj = fonts.get(first['font'] or '')
    two_bytes = str(font_obj.get('/Subtype', '')) == '/Type0' if font_obj else False
    new_operations = []
    for position, (operands, operator) in enumerate(operations):
        if position in keep_map and operator in (b'Tj', b'TJ', b"'", b'"'):
            keep = keep_map[position]
            if not any(keep):
                continue
            rebuilt = _rebuild_show(operands, operator, keep, two_bytes,
                                    first['size'], 1.0)
            if rebuilt is None:
                continue
            new_operations.append(rebuilt)
            continue
        new_operations.append((operands, operator))
    stream.operations = new_operations
    page.replace_contents(stream)

    # الخط: المدمج إذا كان يحوي كل الحروف، وإلا أقرب خط عندنا
    embedded, base_name = _embedded_font(fonts, first['font'])
    chosen = None
    missing = []
    if embedded:
        try:
            import tempfile
            handle = tempfile.NamedTemporaryFile(suffix='.ttf', delete=False)
            handle.write(embedded)
            handle.close()
            candidate = _load_font(handle.name)
            if not _missing_chars(candidate, new_text):
                glyphs, total, missing, raw = _shape(new_text, candidate)
                chosen = (handle.name, base_name or 'Embedded', True)
            else:
                Path(handle.name).unlink(missing_ok=True)
        except Exception:
            chosen = None
    if chosen is None:
        path = _fallback_font(base_name)
        if path is None:
            raise InplaceError('ما لقينا خطاً نكتب به.')
        glyphs, total, missing, raw = _shape(new_text, path)
        chosen = (str(path), path.stem, False)

    scale_to_size = geometry['size'] / 1000.0
    natural = total * scale_to_size
    width = max(1.0, geometry['right'] - geometry['left'])
    horizontal = 1.0
    if fit and natural > 0:
        horizontal = max(0.6, min(1.0, width / natural))
    drawn_width = natural * horizontal

    clusters = _font_cmap(Path(chosen[0]).read_bytes())
    for glyph in glyphs:
        clusters.setdefault(glyph['id'], '')
    # عروض /W بوحدات الألف من الإم، والتشكيل صار بمقاس 1000 فالأرقام جاهزة
    scaled = [{'id': glyph['id'], 'advance': glyph['advance']} for glyph in glyphs]
    font_ref = _font_objects(writer, Path(chosen[0]).read_bytes(), scaled, clusters, 'MqInplace')

    resources = page['/Resources'].get_object()
    font_dict = resources.get('/Font')
    if font_dict is None:
        font_dict = DictionaryObject()
        resources[NameObject('/Font')] = font_dict
    font_dict = font_dict.get_object()
    name = '/MqF1'
    suffix = 1
    while name in font_dict:
        suffix += 1
        name = f'/MqF{suffix}'
    font_dict[NameObject(name)] = font_ref

    hex_text = ''.join(f'{glyph["id"]:04X}' for glyph in sorted(glyphs, key=lambda item: item['x']))
    origin_x = geometry['right'] - drawn_width if _is_rtl(new_text) else geometry['left']
    colour = geometry.get('colour') or (0.0, 0.0, 0.0)
    size = geometry['size']
    block = (
        f'q\nBT\n{name} {size:.4f} Tf\n'
        f'{colour[0]:.4f} {colour[1]:.4f} {colour[2]:.4f} rg\n'
        f'{horizontal:.5f} 0 0 1 {origin_x:.4f} {geometry["baseline"]:.4f} Tm\n'
        f'<{hex_text}> Tj\nET\nQ\n'
    ).encode('ascii')
    extra = DecodedStreamObject()
    extra.set_data(block)
    extra_ref = writer._add_object(extra)
    contents = page.get_contents()
    contents_ref = page.raw_get('/Contents')
    resolved = contents_ref.get_object() if hasattr(contents_ref, 'get_object') else contents_ref
    if isinstance(resolved, ArrayObject):
        items = ArrayObject([item for item in resolved])
    else:
        items = ArrayObject([contents_ref])
    items.append(extra_ref)
    page[NameObject('/Contents')] = items

    with open(out_path, 'wb') as handle:
        writer.write(handle)

    return {
        'font': chosen[1],
        'embedded': chosen[2],
        'missing': missing,
        'size': round(size, 2),
        'colour': tuple(round(value, 3) for value in colour),
        'width': round(width, 1),
        'text_width': round(drawn_width, 1),
        'overflow': drawn_width > width + 0.5,
    }
