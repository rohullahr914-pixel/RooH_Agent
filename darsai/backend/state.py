"""Atomic limits work across processes sharing one persistent SQLite volume."""
import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from fastapi import HTTPException


class State:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.connect() as db:
            db.executescript('''
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS counters(k TEXT PRIMARY KEY, n INTEGER, expires REAL);
            CREATE TABLE IF NOT EXISTS cache(k TEXT PRIMARY KEY, value TEXT, expires REAL);
            CREATE TABLE IF NOT EXISTS quizzes(id TEXT PRIMARY KEY, owner TEXT, value TEXT, expires REAL);
            ''')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def limit(self, limits):
        now = time.time()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM counters WHERE expires < ?', (now,))
            for key, maximum, period in limits:
                bucket = f'{key}:{int(now // period)}'
                row = db.execute('SELECT n FROM counters WHERE k=?', (bucket,)).fetchone()
                if row and row[0] >= maximum:
                    raise HTTPException(429, 'حد استفاده تکمیل شده است؛ بعداً کوشش کنید.', headers={'Retry-After': str(int(period - now % period) + 1)})
            for key, maximum, period in limits:
                bucket = f'{key}:{int(now // period)}'
                db.execute('INSERT INTO counters VALUES(?,1,?) ON CONFLICT(k) DO UPDATE SET n=n+1', (bucket, (int(now // period) + 1) * period))

    def cached(self, key):
        with self.connect() as db:
            db.execute('DELETE FROM cache WHERE expires < ?', (time.time(),))
            row = db.execute('SELECT value FROM cache WHERE k=?', (key,)).fetchone()
            return json.loads(row[0]) if row else None

    def cache(self, key, value, ttl):
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO cache VALUES(?,?,?)', (key, json.dumps(value), time.time() + ttl))

    def save_quiz(self, qid, owner, value):
        with self.connect() as db:
            db.execute('DELETE FROM quizzes WHERE expires < ?', (time.time(),))
            db.execute('INSERT INTO quizzes VALUES(?,?,?,?)', (qid, owner, json.dumps(value), time.time() + 86400))

    def quiz(self, qid, owner):
        with self.connect() as db:
            row = db.execute('SELECT value FROM quizzes WHERE id=? AND owner=? AND expires>?', (qid, owner, time.time())).fetchone()
        if not row:
            raise HTTPException(404, 'آزمون پیدا نشد یا زمان آن گذشته است.')
        return json.loads(row[0])

    def erase(self, owner):
        with self.connect() as db:
            db.execute('DELETE FROM quizzes WHERE owner=?', (owner,))
            # Cache keys contain hashed owner identifiers; remove by owner prefix.
            db.execute('DELETE FROM cache WHERE k LIKE ?', (owner + ':%',))
