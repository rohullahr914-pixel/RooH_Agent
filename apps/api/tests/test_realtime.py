"""Budget, signaling, and lifecycle regression tests; real API smoke is separate."""
import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.config import Settings, get_settings
from app import voice
from app.voice_budget import Ledger, usage_cost

ORIGIN={'origin':'http://localhost:3000'}


@pytest.fixture
def setup(tmp_path,monkeypatch):
    s=Settings(openai_api_key='test-key',voice_usage_db=str(tmp_path/'voice.sqlite3'))
    app.dependency_overrides[get_settings]=lambda:s
    voice.SESSIONS.clear()
    yield s
    voice.SESSIONS.clear()
    app.dependency_overrides.clear()


def test_usage_deduplicates_responses_and_excludes_legacy_reservations(tmp_path):
    path = str(tmp_path / 'usage.sqlite3')
    ledger = Ledger(path)
    sid = ledger.start_session()
    response = {'id': 'r1', 'usage': {'input_tokens': 100, 'output_tokens': 20}}
    ledger.record(sid, response)
    ledger.record(sid, response)
    with ledger.db() as db:
        db.execute('UPDATE voice_sessions SET reserved=1000000, spent=1000000 WHERE id=?', (sid,))
    another = Ledger(path).start_session()
    assert another != sid
    assert Ledger(path).summary()['day']['estimated_usd'] == .0014
    assert Ledger(path).summary()['month']['estimated_usd'] == .0014


def test_prices():
    assert usage_cost({'input_tokens':110,'output_tokens':25,
      'input_token_details':{'audio_tokens':100,'text_tokens':10,'cached_tokens_details':{'audio_tokens':50,'text_tokens':5}},
      'output_token_details':{'audio_tokens':20,'text_tokens':5}})==931


def test_session_config_and_origin(setup):
    config=voice.session_config(setup)
    assert config['model']=='gpt-realtime-2.1-mini'
    assert config['max_output_tokens']==128
    assert config['audio']['input']['turn_detection']['create_response'] is False
    assert 'transcription' not in config['audio']['input']
    with TestClient(app) as client:
        assert client.post('/api/voice/sessions',headers={'origin':'https://evil.example'}).status_code==403
        assert client.post('/api/voice/sessions').status_code==403
        assert client.get('/api/chat').status_code==404
        assert client.get('/api/voice/usage',headers=ORIGIN).json()['day']['estimated_usd']==0


def test_mint_keeps_openai_secrets_on_server(setup,monkeypatch):
    class Client:
        def __init__(self,**kw):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,url,**kw):
            assert url.endswith('/client_secrets')
            assert kw['json']['expires_after']['seconds']==30
            return SimpleNamespace(is_success=True,json=lambda:{'value':'ek_private'})
    monkeypatch.setattr(voice.httpx,'AsyncClient',Client)
    with TestClient(app) as client:
        r=client.post('/api/voice/sessions',headers=ORIGIN)
        assert r.status_code==200
        assert r.headers['cache-control']=='no-store'
        data=r.json()
        assert 'ek_private' not in r.text and 'test-key' not in r.text
        assert client.post('/api/voice/sessions',headers=ORIGIN).status_code==200
        assert client.get(f"/api/voice/sessions/{data['id']}",headers=ORIGIN).status_code==404
        headers={**ORIGIN,'Authorization':'Bearer '+data['token']}
        assert client.post(f"/api/voice/sessions/{data['id']}/end",headers=headers).status_code==200
        assert client.get('/api/voice/usage',headers=ORIGIN).json()['day']['estimated_usd']==0


def test_upstream_failure_does_not_add_cost(setup,monkeypatch):
    class Client:
        def __init__(self,**kw):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,*args,**kw):return SimpleNamespace(is_success=False,status_code=401)
    monkeypatch.setattr(voice.httpx,'AsyncClient',Client)
    with TestClient(app) as client:
        assert client.post('/api/voice/sessions',headers=ORIGIN).status_code==502
        assert client.get('/api/voice/usage',headers=ORIGIN).json()['day']['estimated_usd']==0


@pytest.mark.parametrize('failure,status', [(voice.httpx.ReadTimeout,504), (voice.httpx.ConnectError,502)])
def test_voice_network_failure_is_actionable_and_closes_ledger(setup,monkeypatch,failure,status):
    class Client:
        def __init__(self,**kw):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,*args,**kw):raise failure('private upstream details')
    monkeypatch.setattr(voice.httpx,'AsyncClient',Client)
    with TestClient(app) as client:
        response=client.post('/api/voice/sessions',headers=ORIGIN)
        assert response.status_code==status
        assert 'سرویس صدا' in response.json()['detail']
        assert 'private upstream details' not in response.text
        with Ledger(setup.voice_usage_db).db() as db:
            assert db.execute('SELECT closed,reason FROM voice_sessions').fetchall()==[(1,'setup_failed')]


def test_watchdog_ends_idle_sessions_but_leaves_active_sessions_open(setup):
    async def scenario():
        ledger=Ledger(setup.voice_usage_db)
        sid=ledger.start_session()
        session=voice.VoiceSession(sid,'cap',setup,ledger,'ek')
        session.activated=True
        session.last_activity-=16
        await session.watch()
        assert session.reason=='inactivity'
        sid=ledger.start_session()
        session=voice.VoiceSession(sid,'cap',setup,ledger,'ek')
        session.activated=True
        session.speaking = True
        task = asyncio.create_task(session.watch())
        await asyncio.sleep(.3)
        assert not session.closed
        await session.close('user_ended')
        await task
    asyncio.run(scenario())


def test_setup_does_not_consume_user_idle_window(setup):
    async def scenario():
        ledger=Ledger(setup.voice_usage_db)
        sid=ledger.start_session()
        session=voice.VoiceSession(sid,'cap',setup,ledger,'ek')
        session.last_activity-=20
        task=asyncio.create_task(session.watch())
        await asyncio.sleep(.3)
        assert not session.closed
        session.setup_started-=46
        await task
        assert session.reason=='setup_timeout'
    asyncio.run(scenario())


def test_ready_starts_idle_window_once(setup):
    ledger=Ledger(setup.voice_usage_db)
    sid=ledger.start_session()
    session=voice.VoiceSession(sid,'cap',setup,ledger,'ek',call_id='rtc_test')
    session.ready.set()
    session.last_activity-=20
    before=session.last_activity
    voice.SESSIONS[sid]=session
    from starlette.requests import Request
    request=Request({'type':'http','headers':[(b'authorization',b'Bearer cap')]})
    assert asyncio.run(voice.activate(sid,request))=={'ready':True}
    assert session.activated and session.last_activity>before
    activated_at=session.last_activity
    asyncio.run(voice.activate(sid,request))
    assert session.last_activity==activated_at


def test_sideband_prevents_overlapping_responses_without_turn_cap(setup):
    async def scenario():
        ledger=Ledger(setup.voice_usage_db)
        sid=ledger.start_session()
        session=voice.VoiceSession(sid,'cap',setup,ledger,'ek')
        sent=[]
        async def send(message):sent.append(json.loads(message))
        session.upstream=SimpleNamespace(send=send)
        await session.respond()
        await session.respond()
        assert sent==[{'type':'response.create'}]
        session.pending=False
        for _ in range(12):
            session.pending = False
            await session.respond()
        assert len(sent) == 13
        assert not session.closed
    asyncio.run(scenario())


def test_end_records_pending_response_before_closing(setup, monkeypatch):
    class Client:
        def __init__(self, **kw): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, *args, **kw): return SimpleNamespace(is_success=True)
    monkeypatch.setattr(voice.httpx, 'AsyncClient', Client)
    async def scenario():
        ledger = Ledger(setup.voice_usage_db)
        sid = ledger.start_session()
        session = voice.VoiceSession(sid, 'cap', setup, ledger, '', call_id='rtc_test', pending=True)
        async def send(raw):
            assert json.loads(raw) == {'type': 'response.cancel'}
            assert ledger.summary()['day']['estimated_usd'] == 0
            ledger.record(sid, {'id': 'cancelled', 'usage': {'input_tokens': 100, 'output_tokens': 20}})
            session.pending = False
            session.response_settled.set()
        async def close(): pass
        session.upstream = SimpleNamespace(send=send, close=close)
        await session.close('user_ended')
        assert ledger.summary()['day'] == {'estimated_usd': .0014}
    asyncio.run(scenario())


def test_cancelled_secret_setup_closes_session(setup, monkeypatch):
    class Client:
        def __init__(self, **kw): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, *args, **kw): raise asyncio.CancelledError()
    monkeypatch.setattr(voice.httpx, 'AsyncClient', Client)
    async def scenario():
        from fastapi import Response
        with pytest.raises(asyncio.CancelledError):
            await voice.create_session(Response(), setup)
        with Ledger(setup.voice_usage_db).db() as db:
            assert db.execute('SELECT closed, reason FROM voice_sessions').fetchall() == [(1, 'setup_failed')]
    asyncio.run(scenario())


def test_first_session_connects_and_next_session_can_start(setup, monkeypatch):
    class Client:
        def __init__(self, **kw): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, **kw):
            if url.endswith('/client_secrets'):
                return SimpleNamespace(is_success=True, json=lambda: {'value': 'ek_private'})
            if url.endswith('/hangup'):
                return SimpleNamespace(is_success=True)
            assert url.endswith('/calls')
            return SimpleNamespace(is_success=True, headers={'location': '/v1/realtime/calls/rtc_test'}, text='v=0\r\n')
    async def monitor(session):
        session.ready.set()
    monkeypatch.setattr(voice.httpx, 'AsyncClient', Client)
    monkeypatch.setattr(voice.VoiceSession, 'monitor', monitor)
    with TestClient(app) as client:
        first = client.post('/api/voice/sessions', headers=ORIGIN)
        assert first.status_code == 200
        data = first.json()
        headers = {**ORIGIN, 'Authorization': 'Bearer ' + data['token']}
        answer = client.post(f"/api/voice/sessions/{data['id']}/connect",
                             headers={**headers, 'Content-Type': 'application/sdp'}, content='v=0\r\n')
        assert answer.status_code == 200
        assert client.post(f"/api/voice/sessions/{data['id']}/connect",
                           headers=headers).status_code == 409
        assert client.post(f"/api/voice/sessions/{data['id']}/end", headers=headers).status_code == 200
        assert client.post('/api/voice/sessions', headers=ORIGIN).status_code == 200


def test_missing_final_usage_does_not_add_cost(setup):
    async def scenario():
        ledger = Ledger(setup.voice_usage_db)
        sid = ledger.start_session()
        session = voice.VoiceSession(sid, 'cap', setup, ledger, '', pending=True)
        async def send(raw):
            session.pending = False
            session.response_settled.set()
        session.upstream = SimpleNamespace(send=send)
        await session.close('inactivity')
        assert ledger.summary()['day']['estimated_usd'] == 0
        assert ledger.start_session() != sid
    asyncio.run(scenario())


@pytest.fixture
def successful_hangup(monkeypatch):
    class Client:
        def __init__(self, **kw): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, **kw):
            assert url.endswith('/hangup')
            return SimpleNamespace(is_success=True)
    monkeypatch.setattr(voice.httpx, 'AsyncClient', Client)


@pytest.mark.parametrize('playing', [False, True])
def test_truncated_audio_continues_within_existing_limits(setup, monkeypatch, successful_hangup, playing):
    async def scenario():
        ledger = Ledger(setup.voice_usage_db)
        sid = ledger.start_session()
        session = voice.VoiceSession(sid, 'cap', setup, ledger, '', pending=True, call_id='rtc_test')
        sent = []
        class Upstream:
            async def __aenter__(self): return self
            async def __aexit__(self, *args): pass
            async def send(self, raw): sent.append(json.loads(raw))
            def __aiter__(self): return self.events()
            async def events(self):
                yield json.dumps({'type': 'session.updated'})
                if playing:
                    yield json.dumps({'type': 'output_audio_buffer.started'})
                yield json.dumps({'type': 'response.done', 'response': {
                    'id': 'truncated', 'status': 'incomplete',
                    'status_details': {'type': 'incomplete', 'reason': 'max_output_tokens'},
                    'output': [{'type': 'message'}],
                    'usage': {'input_tokens': 100, 'output_tokens': 128}}})
                if playing:
                    assert not any(event['type'] == 'response.create' for event in sent)
                    yield json.dumps({'type': 'output_audio_buffer.stopped'})
                    yield json.dumps({'type': 'output_audio_buffer.stopped'})
                assert session.pending
                yield json.dumps({'type': 'response.done', 'response': {
                    'id': 'finished', 'status': 'completed', 'output': [],
                    'usage': {'input_tokens': 100, 'output_tokens': 30}}})
        monkeypatch.setattr(voice, 'connect', lambda *args, **kwargs: Upstream())
        await session.monitor()
        responses = [event for event in sent if event['type'] == 'response.create']
        assert len(responses) == 1
        assert 'Do not repeat' in responses[0]['response']['instructions']
        config = sent[0]['session']
        assert config['reasoning'] == {'effort': 'minimal'}
        assert config['max_output_tokens'] == 128
        assert ledger.summary()['day']['estimated_usd'] == .00516
    asyncio.run(scenario())


@pytest.mark.parametrize('status,reason,speaking', [
    ('cancelled', 'client_cancelled', False),
    ('incomplete', 'max_output_tokens', True),
    ('incomplete', 'content_filter', False),
])
def test_continuation_respects_interruption(setup, monkeypatch, successful_hangup, status, reason, speaking):
    async def scenario():
        ledger = Ledger(setup.voice_usage_db)
        sid = ledger.start_session()
        session = voice.VoiceSession(sid, 'cap', setup, ledger, '', pending=True, speaking=speaking, call_id='rtc_test')
        sent = []
        class Upstream:
            async def __aenter__(self): return self
            async def __aexit__(self, *args): pass
            async def send(self, raw): sent.append(json.loads(raw))
            def __aiter__(self): return self.events()
            async def events(self):
                yield json.dumps({'type': 'response.done', 'response': {
                    'id': 'response', 'status': status, 'status_details': {'reason': reason},
                    'output': [{'type': 'message'}], 'usage': {'input_tokens': 100, 'output_tokens': 128}}})
        monkeypatch.setattr(voice, 'connect', lambda *args, **kwargs: Upstream())
        await session.monitor()
        assert not any(event['type'] == 'response.create' for event in sent)
        assert session.closed
    asyncio.run(scenario())
