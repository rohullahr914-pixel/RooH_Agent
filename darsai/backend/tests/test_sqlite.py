import hashlib
import json
import sqlite3
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from backend.auth import Accounts
from backend.main import create_app
from backend.settings import Settings
from backend.sqlite_repository import SQLiteRepository


def vector(axis=0):
    values = [0.0]*384
    values[axis] = 1.0
    return values


def settings(tmp_path):
    return Settings(_env_file=None, state_path=str(tmp_path/'state.sqlite3'), auth_path=str(tmp_path/'auth.sqlite3'),
        knowledge_path=str(tmp_path/'knowledge.sqlite3'), manifest_path=str(tmp_path/'manifest.json'))


def seed(repo, name='fixture', text='این متن آزمایشی ریاضی درباره ضرب است.', axis=0):
    book = {'id': name, 'title': 'Synthetic fixture', 'source_url': 'https://example.invalid/fixture', 'sha256': 'synthetic-digest',
        'edition': 'test-only', 'approved_for_rag': True, 'permission_evidence': 'Own synthetic test text',
        'verification': {'complete': True, 'language': 'Dari'}}
    rows = [(name+'-p1', {'chapter': 'Synthetic chapter', 'pdf_page': 1, 'printed_page': None, 'reviewed': True}, text)]
    repo.replace_book(book, rows, [vector(axis)])
    return book


def test_real_sqlite_fts_cosine_and_chapters(tmp_path):
    repo = SQLiteRepository(settings(tmp_path), encoder=lambda q: vector())
    seed(repo)
    rows = repo.search('ضرب', 'fixture', expected_sha='synthetic-digest')
    assert len(rows) == 1 and rows[0]['pdf_page'] == 1
    assert rows[0]['score'] == pytest.approx(2/61)
    assert rows[0]['retrieval'] == 'sqlite_fts5_cosine_rrf'
    assert 'embedding' not in rows[0]
    assert repo.chapters('fixture', 'synthetic-digest')[0]['first_page'] == 1
    # No keyword overlap; injected deterministic embedding exercises semantic path.
    assert len(repo.search('unrelated-token', 'fixture', expected_sha='synthetic-digest')) == 1


def test_sqlite_filters_digest_book_chapter_and_approval(tmp_path):
    repo = SQLiteRepository(settings(tmp_path), encoder=lambda q: vector())
    seed(repo)
    seed(repo, 'another')
    assert repo.search('ضرب', 'fixture', expected_sha='wrong') == []
    assert repo.search('ضرب', 'fixture', chapter='missing', expected_sha='synthetic-digest') == []
    assert {r['book_id'] for r in repo.search('ضرب', 'fixture', expected_sha='synthetic-digest')} == {'fixture'}
    with repo.connect() as db:
        db.execute('UPDATE textbooks SET approved=0 WHERE id=?', ('fixture',))
    assert repo.search('ضرب', 'fixture', expected_sha='synthetic-digest') == []
    assert repo.chapters('fixture', 'synthetic-digest') == []


def test_sqlite_fts_normalization_syntax_safety_and_no_evidence(tmp_path):
    repo = SQLiteRepository(settings(tmp_path), encoder=lambda q: vector(1))
    seed(repo, text='كتاب يك متن آزمایشی است.')
    assert repo.search('کتاب', 'fixture', expected_sha='synthetic-digest')
    assert repo.search('" OR { *', 'fixture', expected_sha='synthetic-digest') == []
    assert repo.search('کاملاًنامربوط', 'fixture', expected_sha='synthetic-digest') == []


def test_sqlite_replacement_updates_fts_and_rolls_back_invalid_vectors(tmp_path):
    repo = SQLiteRepository(settings(tmp_path), encoder=lambda q: vector(1))
    book = seed(repo, text='ابتدایی')
    seed(repo, text='جدید')
    assert repo.search('ابتدایی', 'fixture', expected_sha='synthetic-digest') == []
    assert repo.search('جدید', 'fixture', expected_sha='synthetic-digest')
    with pytest.raises(ValueError):
        repo.replace_book(book, [('bad', {'reviewed': True, 'chapter': 'x', 'pdf_page': 1}, 'bad')], [[1.0]])
    assert repo.search('جدید', 'fixture', expected_sha='synthetic-digest')


def test_accounts_password_hash_login_and_revocation(tmp_path):
    accounts = Accounts(str(tmp_path/'auth.sqlite3'))
    session = accounts.signup('learner@example.invalid', 'test-passphrase-123')
    owner = accounts.verify(session['access_token'])
    login = accounts.login('LEARNER@example.invalid', 'test-passphrase-123')
    assert accounts.verify(login['access_token']) == owner
    with accounts.connect() as db:
        row = db.execute('SELECT * FROM users').fetchone()
        assert row['password'] != b'test-passphrase-123' and len(row['salt']) == 32
        hashes = db.execute('SELECT access_hash FROM sessions').fetchall()
        assert session['access_token'] not in [r['access_hash'] for r in hashes]
    with pytest.raises(HTTPException):
        accounts.login('learner@example.invalid', 'wrong-password')
    accounts.logout(login['access_token'])
    with pytest.raises(HTTPException):
        accounts.verify(login['access_token'])
    assert accounts.verify(session['access_token']) == owner


def test_refresh_rotation_and_reuse_detection(tmp_path):
    accounts = Accounts(str(tmp_path/'auth.sqlite3'))
    old = accounts.signup('learner@example.invalid', 'test-passphrase-123')
    new = accounts.refresh(old['refresh_token'])
    assert accounts.verify(new['access_token'])
    with pytest.raises(HTTPException):
        accounts.verify(old['access_token'])
    with pytest.raises(HTTPException):
        accounts.refresh(old['refresh_token'])
    with pytest.raises(HTTPException):
        accounts.verify(new['access_token'])


def test_expired_access_and_duplicate_account(tmp_path):
    accounts = Accounts(str(tmp_path/'auth.sqlite3'))
    session = accounts.signup('learner@example.invalid', 'test-passphrase-123')
    with pytest.raises(HTTPException):
        accounts.signup('learner@example.invalid', 'other-passphrase')
    with accounts.connect() as db:
        db.execute('UPDATE sessions SET access_expires=0')
    with pytest.raises(HTTPException):
        accounts.verify(session['access_token'])


def test_local_auth_http_and_private_routes_without_supabase(tmp_path):
    s = settings(tmp_path)
    (tmp_path/'manifest.json').write_text('{"books": []}')
    with TestClient(create_app(s)) as c:
        credentials = {'email': 'learner@example.invalid', 'password': 'test-passphrase-123'}
        session = c.post('/v1/auth/signup', json=credentials)
        assert session.status_code == 200
        token = session.json()['access_token']
        headers = {'Authorization': 'Bearer '+token}
        assert c.delete('/v1/account/data', headers=headers).status_code == 204
        assert c.post('/v1/auth/logout', headers=headers).status_code == 204
        assert c.delete('/v1/account/data', headers=headers).status_code == 401
        assert c.post('/v1/auth/login', json=credentials).status_code == 200
        assert c.post('/v1/auth/signup', json={**credentials, 'password': 'short'}).status_code == 422


def test_local_login_rate_limit(tmp_path):
    s = settings(tmp_path)
    with TestClient(create_app(s)) as c:
        for _ in range(8):
            assert c.post('/v1/auth/login', json={'email': 'no@example.invalid', 'password': 'invalid-passphrase'}).status_code == 401
        assert c.post('/v1/auth/login', json={'email': 'no@example.invalid', 'password': 'invalid-passphrase'}).status_code == 429
