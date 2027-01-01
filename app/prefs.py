# -*- coding: utf-8 -*-
"""تفضيلات الشكل: حجم الخط، الخط، ولون الأيقونات — بمكان واحد.

تُقرأ من الإعدادات عند التشغيل، وتُطبّق فوراً بعد الحفظ من شاشة الإعدادات.
"""
from . import theme

FONT_SIZES = [('small', 'صغير'), ('normal', 'عادي'), ('large', 'كبير'), ('huge', 'أكبر')]
FONT_SCALES = {'small': 0.92, 'normal': 1.0, 'large': 1.08, 'huge': 1.16}
FONT_FAMILIES = [('Tajawal', 'تجوال'), ('Cairo', 'القاهرة')]
ICON_COLOURS = [('gold', 'ذهبي'), ('cream', 'كريمي'), ('rose', 'وردي')]
ICON_VALUES = {'gold': '#E9B949', 'cream': '#F3E3CB', 'rose': '#F0A6BE'}


def font_scale(settings):
    return FONT_SCALES.get(str(settings.get('font_size') or 'normal'), 1.0)


def icon_value(settings):
    return ICON_VALUES.get(str(settings.get('icon_colour') or 'gold'), ICON_VALUES['gold'])


def apply(settings):
    """يطبّق التفضيلات على theme (الخط، الحجم، لون الأيقونات)."""
    family = str(settings.get('font_family') or 'Tajawal')
    theme.apply_prefs(font_family=family, font_scale=font_scale(settings),
                      icon_colour=icon_value(settings))
