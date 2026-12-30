# -*- coding: utf-8 -*-
"""سجل المبيعات: كل طلب طباعة يتسجل صفاً واحداً في قاعدة SQLite محلية.

نفس فكرة سجل تطبيق المكتبة: الطلب يحسب بيعاً، والصفوف ما تنحذف من الواجهة.
"""
import sqlite3
from datetime import datetime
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
    cover INTEGER DEFAULT 0,
    press_a5 INTEGER DEFAULT 0,
    stamp INTEGER DEFAULT 0,
    numbering INTEGER DEFAULT 0,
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

    @staticmethod
    def _upgrade(db):
        """قواعد قديمة ما فيها أعمدة الإضافات: نضيفها بدل ما نفقد السجل."""
        columns = {row[1] for row in db.execute('PRAGMA table_info(sales)')}
        for name in ('spiral', 'press', 'cover', 'press_a5', 'stamp', 'numbering', 'ink'):
            if name not in columns:
                db.execute(f'ALTER TABLE sales ADD COLUMN {name} INTEGER DEFAULT 0')

    def _connect(self):
        connection = sqlite3.connect(str(self.path))
        connection.row_factory = sqlite3.Row
        return connection

    def log(self, title, pages, sheets, copies, unit_price, total, mode='', paper='',
            printer='', file='', spiral=0, press=0, cover=0, press_a5=0,
            stamp=0, numbering=0, ink=''):
        """يسجل الطلب. يرجع رقم الصف، أو None إذا تعذر الحفظ."""
        try:
            with self._connect() as db:
                cursor = db.execute(
                    'INSERT INTO sales (at, title, file, pages, sheets, copies, unit_price,'
                    ' total, mode, paper, printer, spiral, press, cover, press_a5,'
                    ' stamp, numbering, ink) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (datetime.now().isoformat(timespec='seconds'), title, file, int(pages),
                     int(sheets), int(copies), int(unit_price), int(total), mode, paper, printer,
                     int(spiral), int(press), int(cover), int(press_a5),
                     int(stamp), int(numbering), ink))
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
