import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.main import app, TOOLS, SYSTEM_INSTRUCTION
from app import voice


def test_removed_features_are_not_exposed():
    client = TestClient(app)
    assert client.get('/api/models/search?q=car').status_code == 404
    assert client.post('/api/vision/analyze', json={}).status_code == 404
    names = {tool['name'] for tool in TOOLS}
    assert not names & {'activate_vision', 'stop_vision', 'analyze_vision', 'load_3d_model', 'list_3d_models'}
    sections = next(tool for tool in TOOLS if tool['name'] == 'open_section')
    assert 'models' not in sections['parameters']['properties']['section']['enum']
    assert 'vision' not in sections['parameters']['properties']['section']['enum']
    assert 'load_3d_model' not in SYSTEM_INSTRUCTION


def test_cross_origin_browser_cannot_trigger_paid_operations():
    client = TestClient(app)
    for path in ['/api/trading/analysis', '/api/website/projects', '/api/voice/sessions']:
        response = client.post(path, headers={'origin': 'https://untrusted.example'}, json={'message': 'build a site'})
        assert response.status_code == 403
    assert client.get('/health', headers={'origin': 'https://untrusted.example'}).status_code == 200


def test_invalid_tool_json_does_not_consume_pending_call(monkeypatch):
    session = SimpleNamespace(closed=False, completed_calls=set(), calls={'call_1': {}})
    monkeypatch.setattr(voice, 'authorized', lambda *_: session)
    with pytest.raises(HTTPException) as error:
        asyncio.run(voice.tool_result('sid', None, voice.ToolOutput(call_id='call_1', output='{broken')))
    assert error.value.status_code == 422
    assert 'call_1' in session.calls
    assert not session.completed_calls


@pytest.mark.parametrize('field,value', [('close', 'nan'), ('high', 'inf'), ('volume', '-inf')])
def test_nonfinite_market_candles_are_rejected(field, value):
    from app.trading import normalize
    candle = {'datetime': '2026-11-25 12:00:00', 'open': '1', 'high': '2', 'low': '0.5', 'close': '1.5'}
    candle[field] = value
    with pytest.raises(ValueError):
        normalize(candle)
