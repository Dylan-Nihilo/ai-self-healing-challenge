import time

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

TOKEN = 'test-token'


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path / 'data', token=TOKEN, worker_concurrency=1, step_delay_ms=0, seed_demo=False)


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings), headers={'X-Workbench-Token': TOKEN}) as client:
        yield client


@pytest.fixture
def make_document(client):
    def make(number: int, text: str | None = None, title: str | None = None) -> dict:
        response = client.post('/api/documents', json={
            'title': title or f'资料 {number}',
            'filename': f'doc-{number}.md',
            'text': text or f'第 {number} 份资料的正文。',
        })
        assert response.status_code == 201, response.text
        return response.json()

    return make


@pytest.fixture
def wait_for_job(client):
    def wait(job_id: str, timeout: float = 5) -> dict:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            job = client.get(f'/api/jobs/{job_id}').json()
            if job['state'] in {'done', 'failed'}:
                return job
            time.sleep(0.02)
        raise AssertionError(f'job {job_id} did not finish in {timeout}s')

    return wait
