from fastapi.testclient import TestClient

from app.main import create_app


def test_api_requires_the_workbench_token(settings):
    with TestClient(create_app(settings)) as anonymous:
        response = anonymous.get('/api/documents')
        assert response.status_code == 403
        assert response.json()['error']['code'] == 'forbidden'
        assert anonymous.get('/health').json() == {'status': 'ok'}


def test_unknown_route_uses_the_error_format(client):
    response = client.get('/api/nowhere')
    assert response.status_code == 404
    assert response.json()['error']['code'] == 'not_found'


def test_non_ascii_token_is_rejected(settings):
    with TestClient(create_app(settings)) as anonymous:
        assert anonymous.get('/api/documents', headers={'X-Workbench-Token': b'caf\xe9'}).status_code == 403


def test_briefing_serves_the_ticket_pool(client):
    body = client.get('/api/briefing').json()
    assert body['available'] is True
    assert [group['name'] for group in body['groups']][0] == 'AI harness'
    first = body['groups'][0]['tickets'][0]
    assert first['id'] == 'AI-401' and first['priority'] == 'P1' and first['body'].startswith('# AI-401')
    assert '资料工作站接手挑战' in body['task']


def test_status_reports_counts(client, make_document):
    make_document(1)
    body = client.get('/api/status').json()
    assert body['documents'] == 1
    assert body['workers'] == 1
    assert set(body['jobs']) == {'queued', 'working', 'done', 'failed'}


def test_oversized_request_is_rejected(client):
    response = client.post('/api/documents', content='x' * 1_000_001, headers={'Content-Type': 'application/json'})
    assert response.status_code == 413
