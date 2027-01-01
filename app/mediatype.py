# -*- coding: utf-8 -*-
"""نوع الورق (media type): إعداد من تعريف الطابعة، مو إعداد داخلي بالبرنامج.

ويندوز ما يعطي Qt واجهة لنوع الورق، فنتعامل مع DEVMODE مباشرة:

- نقرأ أسماء الأنواع اللي يعرضها تعريف الطابعة نفسه (DeviceCapabilities).
- قبل مهمة الطباعة نحط النوع المختار بإعداد الطابعة الافتراضي، ونتأكد إن
  التعريف قبله فعلاً، وبعد ما تخلص المهمة نرجّع الإعداد الأصلي مثل ما كان.

كل هذا ويندوز فقط. على أي نظام ثاني القائمة ترجع الأنواع الخمسة الأساسية
والتمرير ما يغيّر شي — البرنامج يبقى شغّال طبيعي.
"""
import ctypes
import sys
from contextlib import contextmanager

# الأنواع الأساسية اللي تطلع دايماً وبالترتيب المطلوب
BASE_TYPES = [
    ('plain', 'عادي'),
    ('thick', 'سميك'),
    ('glossy', 'لامع'),
    ('photo', 'فوتوغرافي'),
    ('labels', 'ملصقات'),
]

# مطابقة أسماء تعريف الطابعة مع الأنواع الأساسية (عربي وإنكليزي).
# الترتيب مهم: «Glossy Photo Paper» لازم تنحسب لامع مو فوتوغرافي.
MATCH_WORDS = [
    ('labels', ('label', 'sticker', 'ملصق')),
    ('glossy', ('glossy', 'gloss', 'لامع')),
    ('thick', ('thick', 'heavy', 'card', 'envelope', 'سميك')),
    ('photo', ('photo', 'premium', 'فوتوغرافي')),
    ('plain', ('plain', 'normal', 'standard', 'عادي')),
]

DM_MEDIATYPE = 0x00010000
DM_IN_BUFFER = 0x00000008
DM_OUT_BUFFER = 0x00000002
DC_MEDIATYPENAMES = 23

# موضع dmMediaType و dmFields داخل DEVMODEW (ثابت بالمقاسات الرسمية)
_OFF_FIELDS = 72
_OFF_MEDIATYPE = 196
_DEVMODE_SIZE = 220


class _DEVMODE(ctypes.Structure):
    _fields_ = [
        ('dmDeviceName', ctypes.c_wchar * 32),
        ('dmSpecVersion', ctypes.c_ushort),
        ('dmDriverVersion', ctypes.c_ushort),
        ('dmSize', ctypes.c_ushort),
        ('dmDriverExtra', ctypes.c_ushort),
        ('dmFields', ctypes.c_uint32),
        ('dmOrientation', ctypes.c_short),
        ('dmPaperSize', ctypes.c_short),
        ('dmPaperLength', ctypes.c_short),
        ('dmPaperWidth', ctypes.c_short),
        ('dmScale', ctypes.c_short),
        ('dmCopies', ctypes.c_short),
        ('dmDefaultSource', ctypes.c_short),
        ('dmPrintQuality', ctypes.c_short),
        ('dmColor', ctypes.c_short),
        ('dmDuplex', ctypes.c_short),
        ('dmYResolution', ctypes.c_short),
        ('dmTTOption', ctypes.c_short),
        ('dmCollate', ctypes.c_short),
        ('dmFormName', ctypes.c_wchar * 32),
        ('dmLogPixels', ctypes.c_ushort),
        ('dmBitsPerPel', ctypes.c_uint32),
        ('dmPelsWidth', ctypes.c_uint32),
        ('dmPelsHeight', ctypes.c_uint32),
        ('dmDisplayFlags', ctypes.c_uint32),
        ('dmDisplayFrequency', ctypes.c_uint32),
        ('dmICMMethod', ctypes.c_uint32),
        ('dmICMIntent', ctypes.c_uint32),
        ('dmMediaType', ctypes.c_uint32),
        ('dmDitherType', ctypes.c_uint32),
        ('dmReserved1', ctypes.c_uint32),
        ('dmReserved2', ctypes.c_uint32),
        ('dmPanningWidth', ctypes.c_uint32),
        ('dmPanningHeight', ctypes.c_uint32),
    ]


class _PRINTER_INFO_2(ctypes.Structure):
    _fields_ = [
        ('pServerName', ctypes.c_wchar_p),
        ('pPrinterName', ctypes.c_wchar_p),
        ('pShareName', ctypes.c_wchar_p),
        ('pPortName', ctypes.c_wchar_p),
        ('pDriverName', ctypes.c_wchar_p),
        ('pComment', ctypes.c_wchar_p),
        ('pLocation', ctypes.c_wchar_p),
        ('pDevMode', ctypes.c_void_p),
        ('pSepFile', ctypes.c_wchar_p),
        ('pPrintProcessor', ctypes.c_wchar_p),
        ('pDatatype', ctypes.c_wchar_p),
        ('pParameters', ctypes.c_wchar_p),
        ('pSecurityDescriptor', ctypes.c_void_p),
        ('Attributes', ctypes.c_uint32),
        ('Priority', ctypes.c_uint32),
        ('DefaultPriority', ctypes.c_uint32),
        ('StartTime', ctypes.c_uint32),
        ('UntilTime', ctypes.c_uint32),
        ('Status', ctypes.c_uint32),
        ('cJobs', ctypes.c_uint32),
        ('AveragePPM', ctypes.c_uint32),
    ]


class _PRINTER_INFO_8(ctypes.Structure):
    _fields_ = [('pDevMode', ctypes.POINTER(_DEVMODE))]


def _winspool():
    """مكتبة الطباعة، أو None إذا مو ويندوز."""
    if sys.platform != 'win32':
        return None
    try:
        return ctypes.WinDLL('winspool.drv')
    except OSError:
        return None


def _printer_port(spool, handle):
    """اسم منفذ الطابعة — DeviceCapabilities يحتاجه مع اسم الطابعة."""
    needed = ctypes.c_uint32(0)
    spool.GetPrinterW(handle, 2, None, 0, ctypes.byref(needed))
    if needed.value <= 0:
        return ''
    buffer = ctypes.create_string_buffer(needed.value)
    if not spool.GetPrinterW(handle, 2, buffer, needed.value, ctypes.byref(needed)):
        return ''
    info = ctypes.cast(buffer, ctypes.POINTER(_PRINTER_INFO_2)).contents
    return info.pPortName or ''


def _driver_types(printer_name):
    """أسماء أنواع الورق من تعريف الطابعة: [(القيمة, الاسم)] أو [] إذا ما نعرف."""
    spool = _winspool()
    if not spool or not printer_name:
        return []
    handle = ctypes.c_void_p()
    try:
        if not spool.OpenPrinterW(printer_name, ctypes.byref(handle), None):
            return []
        port = _printer_port(spool, handle)
        size = spool.DeviceCapabilitiesW(printer_name, port, DC_MEDIATYPENAMES, None, None)
        if not size or size == 0xFFFFFFFF or size < 0:
            return []
        buffer = ctypes.create_unicode_buffer(max(1, int(size)) * 96)
        count = spool.DeviceCapabilitiesW(printer_name, port, DC_MEDIATYPENAMES, buffer, None)
        if not count or count == 0xFFFFFFFF or count < 0:
            return []
        text = buffer[:]
        names = [piece for piece in text.split('\x00') if piece.strip()]
        return [(index, name.strip()) for index, name in enumerate(names[:int(count)])]
    except Exception:
        return []
    finally:
        if handle:
            try:
                spool.ClosePrinter(handle)
            except Exception:
                pass


def _base_key(name):
    """يرجّع مفتاح النوع الأساسي اللي يطابق اسم التعريف، أو '' إذا ما طابق شي."""
    low = name.lower()
    for key, words in MATCH_WORDS:
        for word in words:
            if word in low:
                return key
    return ''


def available(printer_name=''):
    """خيارات نوع الورق للطابعة: الأنواع الخمسة أولاً، بعدها أنواع تعريف الطابعة الزايدة.

    يرجّع [(المفتاح, الاسم المعروض)]. المفتاح «plain/thick/...» للنواع الأساسية،
    و«drv:<القيمة>» لأنواع زايدة من التعريف.
    """
    options = [(key, label) for key, label in BASE_TYPES]
    matched = set()
    extras = []
    for value, name in _driver_types(printer_name):
        key = _base_key(name)
        if key and key not in matched:
            matched.add(key)
        elif not key:
            extras.append((f'drv:{value}', name))
    return options + extras


def value_for(printer_name, key):
    """قيمة dmMediaType للمفتاح المختار، أو None إذا الطابعة ما تدعمه."""
    if not key:
        return None
    types = _driver_types(printer_name)
    if not types:
        return None
    if key.startswith('drv:'):
        try:
            wanted = int(key.split(':', 1)[1])
        except (IndexError, ValueError):
            return None
        return wanted if any(value == wanted for value, _ in types) else None
    for value, name in types:
        if _base_key(name) == key:
            return value
    return None


def _open(spool, printer_name):
    handle = ctypes.c_void_p()
    if not spool.OpenPrinterW(printer_name, ctypes.byref(handle), None):
        return None
    return handle


def _get_devmode(spool, handle):
    """DEVMODE الافتراضي للطابعة كنسخة بايتات كاملة (مع بيانات التعريف الزايدة)."""
    needed = ctypes.c_uint32(0)
    spool.GetPrinterW(handle, 8, None, 0, ctypes.byref(needed))
    if needed.value <= 0:
        return None
    buffer = ctypes.create_string_buffer(needed.value)
    if not spool.GetPrinterW(handle, 8, buffer, needed.value, ctypes.byref(needed)):
        return None
    info = ctypes.cast(buffer, ctypes.POINTER(_PRINTER_INFO_8)).contents
    if not info.pDevMode:
        return None
    raw = bytes(ctypes.string_at(ctypes.cast(info.pDevMode, ctypes.c_void_p),
                                 max(_DEVMODE_SIZE, ctypes.sizeof(_DEVMODE))))
    size = int.from_bytes(raw[68:70], 'little')
    extra = int.from_bytes(raw[70:72], 'little')
    total = max(size or _DEVMODE_SIZE, _DEVMODE_SIZE) + extra
    return bytearray(ctypes.string_at(ctypes.cast(info.pDevMode, ctypes.c_void_p), total))


def _set_devmode(spool, handle, raw):
    buffer = (ctypes.c_char * len(raw)).from_buffer_copy(bytes(raw))
    info = _PRINTER_INFO_8()
    info.pDevMode = ctypes.cast(buffer, ctypes.POINTER(_DEVMODE))
    return bool(spool.SetPrinterW(handle, 8, ctypes.byref(info), 0))


def _with_media_type(spool, handle, printer_name, raw, media_value):
    """نسخة من DEVMODE بنوع الورق المطلوب، بعد ما يتحقق منها تعريف الطابعة."""
    patched = bytearray(raw)
    fields = int.from_bytes(patched[_OFF_FIELDS:_OFF_FIELDS + 4], 'little') | DM_MEDIATYPE
    patched[_OFF_FIELDS:_OFF_FIELDS + 4] = fields.to_bytes(4, 'little')
    patched[_OFF_MEDIATYPE:_OFF_MEDIATYPE + 4] = int(media_value).to_bytes(4, 'little')
    size = len(patched)
    source = (ctypes.c_char * size).from_buffer_copy(bytes(patched))
    target = (ctypes.c_char * size).from_buffer_copy(bytes(patched))
    result = spool.DocumentPropertiesW(None, handle, printer_name,
                                       ctypes.cast(target, ctypes.POINTER(_DEVMODE)),
                                       ctypes.cast(source, ctypes.POINTER(_DEVMODE)),
                                       DM_IN_BUFFER | DM_OUT_BUFFER)
    if result is None or result < 0:
        return None
    final = bytearray(bytes(target))
    accepted = int.from_bytes(final[_OFF_MEDIATYPE:_OFF_MEDIATYPE + 4], 'little')
    if accepted != int(media_value):
        return None
    return final


@contextmanager
def applied(printer_name, key):
    """يحط نوع الورق قبل الطباعة ويرجّع إعداد الطابعة الأصلي بعدها.

    إذا الطابعة ما تدعم النوع المختار، ما نغيّر شي ونطبع عادي.
    """
    spool = _winspool()
    handle = None
    original = None
    try:
        value = value_for(printer_name, key) if spool else None
        if value is not None:
            handle = _open(spool, printer_name)
            if handle:
                original = _get_devmode(spool, handle)
                if original is not None:
                    patched = _with_media_type(spool, handle, printer_name, original, value)
                    if patched is None or not _set_devmode(spool, handle, patched):
                        original = None
        yield
    finally:
        if spool and handle and original is not None:
            try:
                _set_devmode(spool, handle, original)
            except Exception:
                pass
        if spool and handle:
            try:
                spool.ClosePrinter(handle)
            except Exception:
                pass
