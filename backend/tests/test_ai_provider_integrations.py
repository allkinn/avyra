from __future__ import annotations

import base64
import secrets
from urllib.parse import urlparse

import httpx
import pytest


@pytest.mark.parametrize('provider,model', [
    ('anthropic', 'claude-test'), ('gemini', 'gemini-test'), ('deepseek', 'deepseek-test'),
])
def test_connect_discover_select_and_generate(client, monkeypatch, provider, model):
    monkeypatch.setenv('AVYRA_CREDENTIALS_MASTER_KEY', base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())
    secret = 'private-api-key-12345'
    requests = []

    def request(method, url, *, headers, json, **kwargs):
        requests.append((method, url, headers, json))
        request_obj = httpx.Request(method, url)
        if method == 'GET':
            if provider == 'anthropic':
                assert headers['x-api-key'] == secret and headers['anthropic-version'] == '2023-06-01'
                body = {'data': [{'id': model, 'display_name': 'Claude'}], 'has_more': False}
            elif provider == 'gemini':
                assert headers['x-goog-api-key'] == secret
                body = {'models': [{'name': 'models/'+model, 'supportedGenerationMethods': ['generateContent']},
                                   {'name': 'models/embedding', 'supportedGenerationMethods': ['embedContent']}]}
            else:
                assert headers['Authorization'] == 'Bearer '+secret
                body = {'data': [{'id': model, 'name': 'DeepSeek', 'context_window': 32000}]}
        else:
            if provider == 'anthropic':
                assert url.endswith('/v1/messages') and json['system'] == 'System rules'
                assert json['messages'][-1] == {'role': 'user', 'content': 'Question'}
                body = {'content': [{'type': 'text', 'text': 'Jawaban'}], 'usage': {'input_tokens': 15, 'output_tokens': 6}, 'stop_reason': 'end_turn'}
            elif provider == 'gemini':
                assert url.endswith('/models/gemini-test:generateContent')
                assert json['systemInstruction']['parts'][0]['text'] == 'System rules'
                assert json['contents'] == [{'role': 'model', 'parts': [{'text': 'Prior'}]}, {'role': 'user', 'parts': [{'text': 'Question'}]}]
                body = {'candidates': [{'content': {'parts': [{'text': 'Jawaban'}]}, 'finishReason': 'STOP'}], 'usageMetadata': {'promptTokenCount': 15, 'candidatesTokenCount': 6}}
            else:
                assert url == 'https://api.deepseek.com/chat/completions'
                assert json['messages'] == [{'role': 'system', 'content': 'System rules'}, {'role': 'assistant', 'content': 'Prior'}, {'role': 'user', 'content': 'Question'}]
                body = {'choices': [{'message': {'content': 'Jawaban'}, 'finish_reason': 'stop'}], 'usage': {'prompt_tokens': 15, 'completion_tokens': 6}}
        return httpx.Response(200, json=body, request=request_obj)

    monkeypatch.setattr(httpx, 'request', request)
    response = client.post('/api/v1/ai/connections', json={'provider': provider, 'connection_type': 'byok', 'api_key': secret})
    assert response.status_code == 201 and secret not in response.text
    connection = response.json()['id']
    response = client.post(f'/api/v1/ai/connections/{connection}/test')
    assert response.status_code == 200, response.text
    assert [item['model_id'] for item in response.json()['models']] == [model]
    assert secret not in client.get('/api/v1/ai/connections').text
    pref = {'default_connection_id': connection, 'default_model_id': model, 'cloud_allowed': True}
    assert client.patch('/api/v1/ai/preferences', json=pref).status_code == 200
    payload = {'agent_key': 'proposal_writer', 'system_instruction': 'System rules', 'messages': [{'role': 'assistant', 'content': 'Prior'}, {'role': 'user', 'content': 'Question'}]}
    assert client.post('/api/v1/ai/generate', json=payload).status_code == 428
    payload['confirm_cloud_data_transfer'] = True
    result = client.post('/api/v1/ai/generate', json=payload)
    assert result.status_code == 200, result.text
    assert result.json()['content'] == 'Jawaban'
    assert result.json()['provider'] == provider
    assert (result.json()['input_tokens'], result.json()['output_tokens']) == (15, 6)
    assert len(requests) == 2
    assert all(secret not in item[1] for item in requests)


@pytest.mark.parametrize('provider', ['anthropic', 'gemini'])
def test_model_discovery_pagination(monkeypatch, provider):
    from backend.app.ai.providers import get_adapter
    calls = []
    def request(method, url, *, headers, json, **kwargs):
        calls.append(url)
        if provider == 'anthropic':
            body = {'data': [{'id': 'a' if len(calls) == 1 else 'b'}], 'has_more': len(calls) == 1, 'last_id': 'cursor'}
        else:
            body = {'models': [{'name': 'models/a' if len(calls) == 1 else 'models/b', 'supportedGenerationMethods': ['generateContent']}], 'nextPageToken': 'cursor' if len(calls) == 1 else None}
        return httpx.Response(200, json=body, request=httpx.Request(method, url))
    monkeypatch.setattr(httpx, 'request', request)
    assert [x.model_id for x in get_adapter(provider).list_models('api-key-123')] == ['a', 'b']
    assert 'cursor' in urlparse(calls[1]).query


def test_deepseek_http_errors_do_not_reveal_key(client, monkeypatch):
    monkeypatch.setenv('AVYRA_DEEPSEEK_API_KEY', 'secret-provider-key')
    def fail(method, url, **kwargs):
        return httpx.Response(401, json={'error': 'secret-provider-key'}, request=httpx.Request(method, url))
    monkeypatch.setattr(httpx, 'request', fail)
    conn = client.post('/api/v1/ai/connections', json={'provider': 'deepseek', 'connection_type': 'managed'}).json()
    res = client.post('/api/v1/ai/connections/'+conn['id']+'/test')
    assert res.status_code == 502 and 'Autentikasi' in res.text
    assert 'secret-provider-key' not in res.text and 'secret-provider-key' not in client.get('/api/v1/ai/connections').text


def test_incomplete_provider_response_is_not_returned_as_success(client, monkeypatch):
    from backend.app.api.v1.routes import ai
    from backend.app.ai.domain import GenerationResult
    monkeypatch.setenv('AVYRA_DEEPSEEK_API_KEY', 'test-key')
    conn = client.post('/api/v1/ai/connections', json={'provider': 'deepseek', 'connection_type': 'managed'}).json()
    monkeypatch.setattr(ai, 'gateway_generate', lambda *a, **kw: GenerationResult('incomplete', 'deepseek', 'test', 12, 20, 'length'))
    client.patch('/api/v1/ai/preferences', json={'cloud_allowed': True, 'ask_before_cloud': False})
    res = client.post('/api/v1/ai/generate', json={'connection_id': conn['id'], 'model_id': 'test', 'messages': [{'role': 'user', 'content': 'Hello'}]})
    assert res.status_code == 502 and 'terpotong' in res.text
    assert client.get('/api/v1/ai/usage').json()['output_tokens'] == 20


def test_model_test_without_available_text_models_gives_clear_error(client, monkeypatch):
    monkeypatch.setenv('AVYRA_GEMINI_API_KEY', 'test-provider-key')
    monkeypatch.setattr(httpx, 'request', lambda method, url, **kw: httpx.Response(200, json={'models': [{'name': 'models/embedding', 'supportedGenerationMethods': ['embedContent']}]}, request=httpx.Request(method, url)))
    conn = client.post('/api/v1/ai/connections', json={'provider': 'gemini', 'connection_type': 'managed'}).json()
    res = client.post('/api/v1/ai/connections/'+conn['id']+'/test')
    assert res.status_code == 502 and 'tidak ada model teks' in res.text
    assert client.get('/api/v1/ai/connections').json()[0]['connection_status'] == 'error'


@pytest.mark.parametrize('provider', ['anthropic', 'gemini', 'deepseek'])
def test_proposal_generation_uses_selected_provider(client, monkeypatch, provider):
    from backend.app.api.v1.routes import proposal
    from backend.tests.test_proposal_studio import ready
    import json

    monkeypatch.setenv({'anthropic': 'AVYRA_ANTHROPIC_API_KEY', 'gemini': 'AVYRA_GEMINI_API_KEY', 'deepseek': 'AVYRA_DEEPSEEK_API_KEY'}[provider], 'provider-test-key')
    root = ready(client)
    url = root + '/proposal'
    client.get(url)
    monkeypatch.setattr(proposal, 'search_crossref', lambda *a: [{'doi': '10.1234/a', 'title': 'Paper'}])
    client.post(url+'/search', json={'query': 'sensor', 'version': 0}).raise_for_status()
    client.put(url+'/sources', json={'dois': ['10.1234/a'], 'version': 1}).raise_for_status()
    conn = client.post('/api/v1/ai/connections', json={'provider': provider, 'connection_type': 'managed'}).json()
    output = json.dumps({'bab1': 'Pendahuluan [S1]', 'bab2': 'Teori', 'bab3': 'Metode'})
    def mock_request(method, endpoint, *, headers, json, **kwargs):
        if method == 'GET':
            data = {'models': [{'name': 'models/test-model', 'supportedGenerationMethods': ['generateContent']}]} if provider == 'gemini' else {'data': [{'id': 'test-model'}]}
        elif provider == 'anthropic':
            data = {'content': [{'type': 'text', 'text': output}], 'stop_reason': 'end_turn'}
        elif provider == 'gemini':
            data = {'candidates': [{'content': {'parts': [{'text': output}]}, 'finishReason': 'STOP'}]}
        else:
            data = {'choices': [{'message': {'content': output}, 'finish_reason': 'stop'}]}
        return httpx.Response(200, json=data, request=httpx.Request(method, endpoint))
    monkeypatch.setattr(httpx, 'request', mock_request)
    client.post('/api/v1/ai/connections/'+conn['id']+'/test').raise_for_status()
    client.patch('/api/v1/ai/preferences', json={'cloud_allowed': True, 'default_connection_id': conn['id'], 'default_model_id': 'test-model'}).raise_for_status()
    result = client.post(url+'/generate', json={'version': 2, 'confirm_cloud_data_transfer': True})
    assert result.status_code == 200, result.text
    assert result.json()['sections']['bab1'] == 'Pendahuluan [S1]'
    assert client.get('/api/v1/ai/usage').json()['events'][0]['provider'] == provider
