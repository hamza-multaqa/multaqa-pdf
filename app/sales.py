# -*- coding: utf-8 -*-
"""سجل المبيعات: كل طلب طباعة يتسجل صفاً واحداً في قاعدة SQLite محلية.

نفس فكرة سجل تطبيق المكتبة: الطلب يحسب بيعاً، والصفوف ما تنحذف من الواجهة.
"""
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from .paths import app_home

SCHEMA = """
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    title TEXT NOT NULL,
    file TEXT,
    pages INTEGER NOT NULL,
    sheets INTEGER NOT NULL,
    copies INTEGER NOT NULL,
    unit_price INTEGER NOT NULL,
    total INTEGER NOT NULL,
    mode TEXT,
    paper TEXT,
    printer TEXT,
    spiral INTEGER DEFAULT 0,
    press INTEGER DEFAULT 0,
    ink TEXT
);
CREATE INDEX IF NOT EXISTS sales_at ON sales(at);
"""


class SalesLog:
    def __init__(self, path=None):
        self.path = Path(path) if path else (app_home() / 'data.db')
        self.ok = True
        self.error = ''
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self._connect() as db:
                db.executescript(SCHEMA)
                self._upgrade(db)
        except sqlite3.Error as error:
            self.ok = False
            self.error = str(error)

    FINAL_COLUMNS = ('id', 'at', 'title', 'file', 'pages', 'sheets', 'copies',
                     'unit_price', 'total', 'mode', 'paper', 'printer', 'spiral', 'press', 'ink')

    @classmethod
    def _upgrade(cls, db):
        """يضيف الأعمدة الناقصة، ويحذف أعمدة الخدمات الملغاة بلا فقدان صفوف."""
        columns = {row[1] for row in db.execute('PRAGMA table_info(sales)')}
        for name in ('spiral', 'press'):
            if name not in columns:
                db.execute(f'ALTER TABLE sales ADD COLUMN {name} INTEGER DEFAULT 0')
        if 'ink' not in columns:
            db.execute('ALTER TABLE sales ADD COLUMN ink TEXT')
        columns = {row[1] for row in db.execute('PRAGMA table_info(sales)')}
        extra = columns - set(cls.FINAL_COLUMNS)
        if extra:
            shared = ', '.join(name for name in cls.FINAL_COLUMNS if name in columns)
            db.execute('ALTER TABLE sales RENAME TO sales_old')
            db.execute('''CREATE TABLE sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT NOT NULL,
                title TEXT NOT NULL,
                file TEXT,
                pages INTEGER NOT NULL,
                sheets INTEGER NOT NULL,
                copies INTEGER NOT NULL,
                unit_price INTEGER NOT NULL,
                total INTEGER NOT NULL,
                mode TEXT,
                paper TEXT,
                printer TEXT,
                spiral INTEGER DEFAULT 0,
                press INTEGER DEFAULT 0,
                ink TEXT
            )''')
            db.execute(f'INSERT INTO sales ({shared}) SELECT {shared} FROM sales_old')
            db.execute('DROP TABLE sales_old')

    def _connect(self):
        connection = sqlite3.connect(str(self.path))
        connection.row_factory = sqlite3.Row
        return connection

    def log(self, title, pages, sheets, copies, unit_price, total, mode='', paper='',
            printer='', file='', spiral=0, press=0, ink=''):
        """يسجل الطلب. يرجع رقم الصف، أو None إذا تعذر الحفظ."""
        try:
            with self._connect() as db:
                cursor = db.execute(
                    'INSERT INTO sales (at, title, file, pages, sheets, copies, unit_price,'
                    ' total, mode, paper, printer, spiral, press, ink)'
                    ' VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (datetime.now().isoformat(timespec='seconds'), title, file, int(pages),
                     int(sheets), int(copies), int(unit_price), int(total), mode, paper, printer,
                     int(spiral), int(press), ink))
                return cursor.lastrowid
        except sqlite3.Error:
            return None

    def today(self):
        day = datetime.now().strftime('%Y-%m-%d')
        try:
            with self._connect() as db:
                row = db.execute(
                    "SELECT COUNT(*) AS orders, COALESCE(SUM(total),0) AS total,"
                    " COALESCE(SUM(sheets*copies),0) AS sheets FROM sales WHERE at LIKE ?",
                    (day + '%',)).fetchone()
                return dict(row)
        except sqlite3.Error:
            return {'orders': 0, 'total': 0, 'sheets': 0}

    def recent(self, limit=10):
        try:
            with self._connect() as db:
                return [dict(row) for row in db.execute(
                    'SELECT * FROM sales ORDER BY id DESC LIMIT ?', (limit,))]
        except sqlite3.Error:
            return []

    # ------------------------------------------------------------- التقارير
    @staticmethod
    def start_of(period='today'):
        """بداية الفترة: اليوم من منتصف الليل، والأسبوع من السبت، والشهر من أوله."""
        now = datetime.now()
        if period == 'week':
            # الأسبوع يبدأ السبت وينتهي الجمعة، نفس تقارير تطبيق المكتبة
            start = now - timedelta(days=(now.weekday() - 5) % 7)
        elif period == 'month':
            start = now.replace(day=1)
        else:
            start = now
        return start.replace(hour=0, minute=0, second=0, microsecond=0).isoformat(timespec='seconds')

    def summary(self, period='today'):
        """عدد الطلبات والإجمالي والأوراق لليوم/الأسبوع/الشهر."""
        try:
            with self._connect() as db:
                row = db.execute(
                    'SELECT COUNT(*) AS orders, COALESCE(SUM(total),0) AS total,'
                    ' COALESCE(SUM(sheets*copies),0) AS sheets,'
                    ' COALESCE(SUM(pages*copies),0) AS pages'
                    ' FROM sales WHERE at >= ?', (self.start_of(period),)).fetchone()
                return dict(row)
        except sqlite3.Error:
            return {'orders': 0, 'total': 0, 'sheets': 0, 'pages': 0}

    def overall(self):
        """الإجمالي من أول طلب مسجل إلى الآن."""
        try:
            with self._connect() as db:
                row = db.execute(
                    'SELECT COUNT(*) AS orders, COALESCE(SUM(total),0) AS total,'
                    ' COALESCE(SUM(sheets*copies),0) AS sheets,'
                    ' COALESCE(SUM(pages*copies),0) AS pages FROM sales').fetchone()
                return dict(row)
        except sqlite3.Error:
            return {'orders': 0, 'total': 0, 'sheets': 0, 'pages': 0}

    def rows(self, period='today', limit=300):
        """طلبات الفترة، الأحدث أولاً."""
        try:
            with self._connect() as db:
                return [dict(row) for row in db.execute(
                    'SELECT * FROM sales WHERE at >= ? ORDER BY id DESC LIMIT ?',
                    (self.start_of(period), limit))]
        except sqlite3.Error:
            return []
