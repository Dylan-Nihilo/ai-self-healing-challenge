import io
import zipfile


def test_job_archives_every_document(client, make_document, wait_for_job):
    make_document(1, text='第一份')
    make_document(2, text='第二份')

    created = client.post('/api/jobs', json={'title': 'weekly-bundle'})
    assert created.status_code == 201
    job = wait_for_job(created.json()['id'])
    assert job['state'] == 'done'
    assert job['processed'] == job['total'] == 2

    response = client.get(f"/api/jobs/{job['id']}/file")
    assert response.status_code == 200
    assert 'weekly-bundle.zip' in response.headers['content-disposition']
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert sorted(archive.namelist()) == ['doc-1.md', 'doc-2.md']
        assert archive.read('doc-1.md').decode() == '第一份'


def test_job_can_select_documents(client, make_document, wait_for_job):
    first = make_document(1)
    make_document(2)

    created = client.post('/api/jobs', json={'title': 'partial', 'document_ids': [first['id']]}).json()
    job = wait_for_job(created['id'])
    with zipfile.ZipFile(io.BytesIO(client.get(f"/api/jobs/{job['id']}/file").content)) as archive:
        assert archive.namelist() == ['doc-1.md']


def test_unknown_document_cannot_be_archived(client):
    response = client.post('/api/jobs', json={'document_ids': ['missing']})
    assert response.status_code == 404


def test_failed_job_can_be_retried(client, make_document, wait_for_job, settings):
    document = make_document(1)
    (settings.data_dir / 'documents' / document['filename']).unlink()

    job = wait_for_job(client.post('/api/jobs', json={'title': 'retry-me'}).json()['id'])
    assert job['state'] == 'failed'
    assert client.get(f"/api/jobs/{job['id']}/file").status_code == 409

    (settings.data_dir / 'documents' / document['filename']).write_text('恢复后的正文', encoding='utf-8')
    assert client.post(f"/api/jobs/{job['id']}/retry").status_code == 200
    assert wait_for_job(job['id'])['state'] == 'done'


def test_only_failed_jobs_can_be_retried(client, make_document, wait_for_job):
    make_document(1)
    job = wait_for_job(client.post('/api/jobs', json={}).json()['id'])
    response = client.post(f"/api/jobs/{job['id']}/retry")
    assert response.status_code == 409
    assert response.json()['error']['code'] == 'job_not_retryable'


def test_events_record_the_job_lifecycle(client, make_document, wait_for_job):
    make_document(1)
    job = wait_for_job(client.post('/api/jobs', json={}).json()['id'])
    events = client.get('/api/events', params={'job_id': job['id']}).json()['items']
    assert [event['type'] for event in reversed(events)] == ['job.created', 'job.started', 'job.completed']
