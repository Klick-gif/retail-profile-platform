import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from config import Settings
from engines.llm_client import LLMClient, LLMError
from main import create_app
from services.storage import Store


def collect(client):
    async def work():
        return [part async for part in client.stream([{'role': 'user', 'content': '你好'}])]
    return asyncio.run(work())


def test_remote_stream_and_empty_usage_chunk(tmp_path):
    def handler(request):
        assert request.url.path == '/v1/chat/completions'
        body = json.loads(request.content)
        assert body['stream'] and body['stream_options']['include_usage']
        return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"你好"},"finish_reason":null}]}\n\ndata: {"choices":[],"usage":{"total_tokens":10}}\n\ndata: [DONE]\n\n')
    s = Settings(llm_enabled=True, llm_api_key='test-key', llm_base_url='https://example.test/v1')
    llm = LLMClient(s, Store(tmp_path), httpx.MockTransport(handler))
    assert collect(llm) == ['你好']
    assert llm.status()['reserved_tokens_today'] > 0


@pytest.mark.parametrize('status', [401, 429, 500])
def test_model_http_failures_are_clear_and_do_not_leak_key(tmp_path, status):
    llm = LLMClient(Settings(llm_api_key='secret-key'), Store(tmp_path), httpx.MockTransport(lambda request: httpx.Response(status)))
    with pytest.raises(LLMError) as caught:
        collect(llm)
    assert f'HTTP {status}' in str(caught.value) and 'secret-key' not in str(caught.value)


def test_budget_blocks_before_remote_call(tmp_path):
    def should_not_call(request):
        raise AssertionError('budget must be enforced before request')
    llm = LLMClient(Settings(llm_daily_token_budget=1), Store(tmp_path), httpx.MockTransport(should_not_call))
    with pytest.raises(LLMError, match='预算不足'):
        collect(llm)


def test_timeout_and_interrupted_stream(tmp_path):
    def timeout(request):
        raise httpx.ReadTimeout('timeout')
    with pytest.raises(LLMError, match='超时'):
        collect(LLMClient(Settings(), Store(tmp_path / 'one'), httpx.MockTransport(timeout)))
    with pytest.raises(LLMError, match='提前结束'):
        collect(LLMClient(Settings(), Store(tmp_path / 'two'), httpx.MockTransport(lambda request: httpx.Response(200, text='data: {"choices":[{"delta":{"content":"partial"}}]}\n\n'))))


@pytest.fixture
def connection():
    return {
        'enabled': True,
        'base_url': 'https://model.example.test/v1/',
        'model': 'web-model',
        'api_key': 'mock-web-key',
        'max_output_tokens': 256,
        'daily_token_budget': 10000,
        'timeout_seconds': 20,
    }


def test_web_connection_save_takes_effect_and_survives_restart(client, connection):
    def handler(request):
        assert request.url == 'https://model.example.test/v1/chat/completions'
        assert request.headers['Authorization'] == 'Bearer mock-web-key'
        assert json.loads(request.content)['model'] == 'web-model'
        return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"connected"}}]}\n\ndata: [DONE]\n\n')

    client.app.state.llm.client.transport = httpx.MockTransport(handler)
    saved = client.put('/api/system/llm', json=connection).raise_for_status()
    status = saved.json()
    assert status['configured'] and status['mode'] == 'remote'
    assert status['base_url'] == 'https://model.example.test/v1'
    assert connection['api_key'] not in saved.text
    reply = client.post('/api/llm/chat', json={'question': '测试当前模型'}).raise_for_status()
    assert '"provider": "remote"' in reply.text and 'connected' in reply.text

    updated = {**connection, 'api_key': None, 'max_output_tokens': 512}
    client.put('/api/system/llm', json=updated).raise_for_status()
    with TestClient(create_app(client.app.state.settings)) as restarted:
        status = restarted.get('/api/system/settings').raise_for_status().json()['llm']
        assert status['model'] == 'web-model' and status['max_output_tokens'] == 512
        assert status['configured'] and status['mode'] == 'remote'
        assert connection['api_key'] not in json.dumps(status)


def test_connection_probe_uses_draft_without_saving_it(client, connection):
    def handler(request):
        body = json.loads(request.content)
        assert request.headers['Authorization'] == 'Bearer mock-web-key'
        assert body['model'] == 'web-model' and body['max_tokens'] == 16
        assert body['messages'] == [{'role': 'user', 'content': 'Reply with OK.'}]
        return httpx.Response(200, text='data: [DONE]\n\n')

    current = client.get('/api/llm/status').json()
    client.app.state.llm.client.transport = httpx.MockTransport(handler)
    result = client.post('/api/system/llm/test', json={**connection, 'enabled': False}).raise_for_status()
    status = client.get('/api/llm/status').json()
    assert result.json()['reserved_tokens_today'] == status['reserved_tokens_today'] > 0
    assert not status['configured'] and status['model'] == current['model']


def test_api_key_is_bound_to_saved_address_and_can_be_cleared(client, connection):
    client.put('/api/system/llm', json=connection).raise_for_status()
    change = {**connection, 'base_url': 'https://another.example.test/v1', 'api_key': None}
    assert client.put('/api/system/llm', json=change).status_code == 400
    assert client.post('/api/system/llm/test', json=change).status_code == 400
    assert client.get('/api/llm/status').json()['base_url'] == 'https://model.example.test/v1'
    status = client.put('/api/system/llm', json={**change, 'clear_api_key': True}).raise_for_status().json()
    assert status['base_url'] == change['base_url'] and not status['configured']
    assert status['mode'] == 'local'


def test_invalid_configuration_responses_do_not_echo_credentials(client, connection):
    bad_key = client.put('/api/system/llm', json={**connection, 'api_key': {'value': connection['api_key']}})
    assert bad_key.status_code == 422 and connection['api_key'] not in bad_key.text
    bad_url = 'https://user:' + connection['api_key'] + '@model.example.test/v1'
    rejected = client.post('/api/system/llm/test', json={**connection, 'base_url': bad_url})
    assert rejected.status_code == 400 and connection['api_key'] not in rejected.text
