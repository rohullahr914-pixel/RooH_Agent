import json
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.settings import Settings
from backend.state import State
from backend.text import normalize
from backend.tutor import references

ROW = {'id': 'test-p1-c0', 'book_id': 'test', 'title': 'Synthetic test fixture', 'chapter': 'Test chapter',
       'pdf_page': 1, 'printed_page': None, 'content': 'این یک متن آزمایشی برای بررسی منابع است.', 'source_url': 'https://example.invalid/test.pdf'}


class Repo:
    def __init__(self):
        self.rows = [ROW]
    def search(self, *args):
        return self.rows
    def chapters(self, *_):
        return [{'chapter': 'Test chapter', 'first_page': 1, 'last_page': 1}]


@pytest.fixture
def fixture(tmp_path):
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps({'books': [{'id': 'test', 'title': 'Synthetic test fixture',
        'approved_for_rag': True, 'approved_for_distribution': False, 'sha256': 'fixture', 'permission_evidence': 'Synthetic fixture only',
        'verification': {'complete': True}}]}))
    s = Settings(_env_file=None, state_path=str(tmp_path / 'state.db'), auth_path=str(tmp_path / 'auth.db'), manifest_path=str(manifest), dev_auth_token='test-token', requests_per_minute=100, requests_per_day=1000)
    repo = Repo()
    return TestClient(create_app(s, repo)), repo, manifest


AUTH = {'Authorization': 'Bearer test-token'}
PAYLOAD = {'book_id': 'test', 'question': 'متن آزمایشی'}


def test_auth_and_manifest(fixture):
    c, _, _ = fixture
    assert c.get('/health').status_code == 200
    assert c.get('/v1/books').status_code == 200
    assert c.post('/v1/tutor', json=PAYLOAD).status_code == 401
    assert c.get('/v1/books/test/pdf', headers=AUTH).status_code == 403


def test_unapproved_books_block_all_ai(fixture):
    c, _, manifest = fixture
    manifest.write_text(json.dumps({'books': [{'id': 'test', 'approved_for_rag': False}]}))
    assert c.post('/v1/tutor', headers=AUTH, json=PAYLOAD).status_code == 409
    assert c.post('/v1/quizzes', headers=AUTH, json=PAYLOAD).status_code == 409


def test_absence_abstains_without_provider(fixture):
    c, repo, _ = fixture
    repo.rows = []
    data = c.post('/v1/tutor', headers=AUTH, json=PAYLOAD).json()
    assert data['abstained'] is True and data['sections'] == []


def test_missing_groq_fails_explicitly(fixture):
    c, _, _ = fixture
    assert c.post('/v1/tutor', headers=AUTH, json=PAYLOAD).status_code == 503


def test_citation_forgery_rejected():
    with pytest.raises(KeyError):
        references({'citation_ids': ['invented'], 'quote': 'این یک متن'}, [ROW])
    with pytest.raises(ValueError):
        references({'citation_ids': [ROW['id']], 'quote': 'عبارت ساختگی'}, [ROW])
    actual = references({'citation_ids': [ROW['id']], 'quote': 'متن آزمایشی'}, [ROW])
    assert actual[0]['pdf_page'] == 1
    assert actual[0]['printed_page'] is None


def test_tutor_cache_and_validation(fixture, monkeypatch):
    c, _, _ = fixture
    calls = []
    async def generated(*args):
        calls.append(1)
        return {'sections': [{'text': 'توضیح آزمایشی', 'citation_ids': [ROW['id']], 'quote': 'متن آزمایشی'}]}
    monkeypatch.setattr('backend.main.generate', generated)
    first = c.post('/v1/tutor', headers=AUTH, json=PAYLOAD)
    assert first.status_code == 200
    assert first.json()['sections'][0]['citations'][0]['textbook'] == ROW['title']
    assert c.post('/v1/tutor', headers=AUTH, json=PAYLOAD).json()['cached']
    assert len(calls) == 1


def test_invalid_provider_citations_never_reach_client(fixture, monkeypatch):
    c, _, _ = fixture
    async def generated(*args):
        return {'sections': [{'text': 'unsupported', 'citation_ids': ['forged'], 'quote': 'fake quote'}]}
    monkeypatch.setattr('backend.main.generate', generated)
    r = c.post('/v1/tutor', headers=AUTH, json=PAYLOAD)
    assert r.status_code == 502 and 'unsupported' not in r.text


def test_quiz_hides_answers_and_grades(fixture, monkeypatch):
    c, _, _ = fixture
    async def generated(*args):
        return {'questions': [{'prompt': 'Test?', 'options': ['a', 'b', 'c', 'd'], 'answer': '2', 'explanation': 'fixture', 'citation_ids': [ROW['id']], 'quote': 'متن آزمایشی'}]}
    monkeypatch.setattr('backend.main.generate', generated)
    response = c.post('/v1/quizzes', headers=AUTH, json=PAYLOAD)
    assert response.status_code == 200
    quiz = response.json()
    assert 'answer' not in quiz['questions'][0]
    r = c.post(f"/v1/quizzes/{quiz['id']}/grade", headers=AUTH, json={'answers': ['2']})
    assert r.json()['score'] == 1 and r.json()['total'] == 1
    assert c.post('/v1/quizzes/missing/grade', headers=AUTH, json={'answers': ['2']}).status_code == 404
    assert c.delete('/v1/account/data', headers=AUTH).status_code == 204
    assert c.post(f"/v1/quizzes/{quiz['id']}/grade", headers=AUTH, json={'answers': ['2']}).status_code == 404


def test_invalid_quiz_does_not_get_stored(fixture, monkeypatch):
    c, _, _ = fixture
    async def generated(*args):
        return {'questions': [{'prompt': 'Test?', 'options': ['one'], 'answer': '8', 'explanation': 'bad', 'citation_ids': [ROW['id']], 'quote': 'متن آزمایشی'}]}
    monkeypatch.setattr('backend.main.generate', generated)
    assert c.post('/v1/quizzes', headers=AUTH, json=PAYLOAD).status_code == 502


def test_atomic_limits_and_privacy(tmp_path):
    state = State(str(tmp_path / 'state.db'))
    def attempt(_):
        try:
            state.limit([('test', 7, 86400)])
            return True
        except HTTPException:
            return False
    with ThreadPoolExecutor(max_workers=12) as pool:
        assert sum(pool.map(attempt, range(40))) == 7
    state.save_quiz('id', 'alice', {'secret': 'answer'})
    with pytest.raises(HTTPException):
        state.quiz('id', 'bob')
    state.cache('alice:abc', {'answer': 'private'}, 100)
    state.erase('alice')
    assert state.cached('alice:abc') is None


def test_normalize():
    assert normalize('  كِتاب ي  ') == 'کتاب ی'
    assert normalize('روح\u200cالله') == 'روح\u200cالله'


def test_chunked_body_size_limit(fixture):
    c, _, _ = fixture
    response = c.post('/v1/tutor', headers={**AUTH, 'Content-Type': 'application/json'}, content=iter([b'{"question":"', b'x' * 17000, b'"}']))
    assert response.status_code == 413


def test_malformed_provider_object_is_rejected(fixture, monkeypatch):
    c, _, _ = fixture
    async def generated(*args):
        return ['invalid object']
    monkeypatch.setattr('backend.main.generate', generated)
    assert c.post('/v1/tutor', headers=AUTH, json=PAYLOAD).status_code == 502


def test_empty_normalized_quote_is_rejected():
    with pytest.raises(ValueError):
        references({'citation_ids': [ROW['id']], 'quote': '\u0640' * 4}, [ROW])


def test_limits_validate_input(fixture):
    c, _, _ = fixture
    assert c.post('/v1/tutor', headers=AUTH, json={**PAYLOAD, 'question': 'x' * 1801}).status_code == 422
    assert c.post('/v1/tutor', headers=AUTH, json={**PAYLOAD, 'book_id': '../secret'}).status_code == 422
    assert c.post('/v1/tutor', headers=AUTH, json={**PAYLOAD, 'mode': 'execute'}).status_code == 422


def test_descriptive_feedback_and_retry_cache(fixture, monkeypatch):
    c, _, _ = fixture
    calls = []
    async def generated(settings, task, rows, shape):
        calls.append(task)
        if 'rubric' in task:
            return {'score': 1, 'sections': [{'text': 'بازخورد آزمایشی', 'citation_ids': [ROW['id']], 'quote': 'متن آزمایشی'}]}
        return {'questions': [{'prompt': 'Synthetic question', 'options': [], 'answer': 'Synthetic rubric', 'explanation': 'Synthetic explanation', 'citation_ids': [ROW['id']], 'quote': 'متن آزمایشی'}]}
    monkeypatch.setattr('backend.main.generate', generated)
    q = c.post('/v1/quizzes', headers=AUTH, json={**PAYLOAD, 'kind': 'descriptive'}).json()
    path = f"/v1/quizzes/{q['id']}/grade"
    r = c.post(path, headers=AUTH, json={'answers': ['Synthetic student answer']})
    assert r.status_code == 200 and r.json()['score'] == 1
    assert c.post(path, headers=AUTH, json={'answers': ['Synthetic student answer']}).json() == r.json()
    assert len(calls) == 2


def test_revocation_blocks_cached_answers(fixture, monkeypatch):
    c, _, manifest = fixture
    async def generated(*args):
        return {'sections': [{'text': 'fixture', 'citation_ids': [ROW['id']], 'quote': 'متن آزمایشی'}]}
    monkeypatch.setattr('backend.main.generate', generated)
    assert c.post('/v1/tutor', headers=AUTH, json=PAYLOAD).status_code == 200
    data = json.loads(manifest.read_text())
    data['books'][0]['approved_for_rag'] = False
    manifest.write_text(json.dumps(data))
    assert c.post('/v1/tutor', headers=AUTH, json=PAYLOAD).status_code == 409


def test_daily_generation_limit_fails_closed(fixture, monkeypatch):
    c, _, _ = fixture
    calls = []
    async def generated(*args):
        calls.append(1)
        return {'sections': [{'text': 'fixture', 'citation_ids': [ROW['id']], 'quote': 'متن آزمایشی'}]}
    monkeypatch.setattr('backend.main.generate', generated)
    # A separately configured app proves endpoint-level use of the global limit.
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        source = path / 'manifest.json'
        source.write_text(json.dumps({'books': [{'id': 'test', 'approved_for_rag': True, 'permission_evidence': 'test-only', 'verification': {'complete': True}}]}))
        settings = Settings(_env_file=None, state_path=str(path / 'state.db'), manifest_path=str(source), dev_auth_token='test-token', global_generations_per_day=1)
        client = TestClient(create_app(settings, Repo()))
        assert client.post('/v1/tutor', headers=AUTH, json=PAYLOAD).status_code == 200
        assert client.post('/v1/tutor', headers=AUTH, json={**PAYLOAD, 'question': 'Different fixture question'}).status_code == 429
        assert len(calls) == 1
