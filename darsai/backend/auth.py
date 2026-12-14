"""Self-hosted accounts. Scrypt passwords and opaque, hashed, revocable tokens."""
import hashlib
import hmac
import secrets
import sqlite3
import time
import uuid
import threading
from contextlib import contextmanager
from pathlib import Path
from fastapi import HTTPException


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


_password_slots = threading.BoundedSemaphore(2)

def password_hash(password, salt):
    if not _password_slots.acquire(timeout=5):
        raise HTTPException(503, 'خدمت ورود مصروف است؛ دوباره کوشش کنید.')
    try:
        return hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=3, maxmem=64*1024*1024, dklen=32)
    finally:
        _password_slots.release()


class Accounts:
    def __init__(self, path):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,salt BLOB NOT NULL,password BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY,owner TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                  access_hash TEXT UNIQUE,refresh_hash TEXT UNIQUE,access_expires REAL,refresh_expires REAL);
                CREATE TABLE IF NOT EXISTS used_refresh(hash TEXT PRIMARY KEY,sid TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,expires REAL);
                CREATE INDEX IF NOT EXISTS sessions_owner ON sessions(owner);''')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    def signup(self, email, password):
        salt = secrets.token_bytes(32)
        value = password_hash(password, salt)
        owner = str(uuid.uuid4())
        try:
            with self.connect() as db:
                db.execute('INSERT INTO users VALUES(?,?,?,?)', (owner, email.strip().casefold(), salt, value))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(400, 'حساب ساخته نشد؛ نام دیگری انتخاب کنید یا وارد شوید.') from exc
        return self.session(owner)

    def login(self, email, password):
        with self.connect() as db:
            row = db.execute('SELECT * FROM users WHERE email=?', (email.strip().casefold(),)).fetchone()
        candidate = password_hash(password, row['salt'] if row else bytes(32))
        if not row or not hmac.compare_digest(candidate, row['password']):
            raise HTTPException(401, 'نام کاربری یا رمز عبور درست نیست.')
        return self.session(row['id'])

    def session(self, owner):
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        now = time.time()
        with self.connect() as db:
            db.execute('DELETE FROM sessions WHERE refresh_expires < ?', (now,))
            db.execute('INSERT INTO sessions VALUES(?,?,?,?,?,?)', (str(uuid.uuid4()), owner, digest(access), digest(refresh), now+900, now+30*86400))
        return {'access_token': access, 'refresh_token': refresh, 'expires_in': 900, 'token_type': 'bearer'}

    def verify(self, token):
        with self.connect() as db:
            row = db.execute('SELECT owner FROM sessions WHERE access_hash=? AND access_expires>? AND refresh_expires>?', (digest(token), time.time(), time.time())).fetchone()
        if not row:
            raise HTTPException(401, 'نشست پایان یافته است؛ دوباره وارد شوید.')
        return row['owner']

    def refresh(self, token):
        new_access, new_refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        now = time.time()
        valid = False
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM sessions WHERE refresh_hash=? AND refresh_expires>?', (digest(token), now)).fetchone()
            if row:
                db.execute('INSERT INTO used_refresh VALUES(?,?,?)', (digest(token), row['id'], row['refresh_expires']))
                db.execute('UPDATE sessions SET access_hash=?,refresh_hash=?,access_expires=? WHERE id=?', (digest(new_access), digest(new_refresh), now+900, row['id']))
                valid = True
            else:
                # Reuse of a rotated refresh token revokes the whole session family.
                old = db.execute('SELECT sid FROM used_refresh WHERE hash=?', (digest(token),)).fetchone()
                if old:
                    db.execute('DELETE FROM sessions WHERE id=?', (old['sid'],))
        if not valid:
            raise HTTPException(401, 'نشست معتبر نیست؛ دوباره وارد شوید.')
        return {'access_token': new_access, 'refresh_token': new_refresh, 'expires_in': 900, 'token_type': 'bearer'}

    def logout(self, token):
        with self.connect() as db:
            db.execute('DELETE FROM sessions WHERE access_hash=?', (digest(token),))
