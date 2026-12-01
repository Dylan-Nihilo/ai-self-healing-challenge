def test_create_and_read_document(client, make_document):
    created = make_document(1, text='原件正文')
    assert created['filename'] == 'doc-1.md'
    assert created['size'] == len('原件正文'.encode())

    fetched = client.get(f"/api/documents/{created['id']}").json()
    assert fetched['text'] == '原件正文'


def test_unknown_document_is_404(client):
    response = client.get('/api/documents/missing')
    assert response.status_code == 404
    assert response.json()['error']['code'] == 'document_not_found'


def test_duplicate_filename_is_rejected(client, make_document):
    make_document(1)
    response = client.post('/api/documents', json={'title': '另一份', 'filename': 'doc-1.md', 'text': '正文'})
    assert response.status_code == 409
    assert response.json()['error']['code'] == 'filename_taken'


def test_invalid_input_is_rejected(client):
    for body in [
        {'title': '', 'filename': 'a.md', 'text': '正文'},
        {'title': '标题', 'filename': 'a.pdf', 'text': '正文'},
        {'title': '标题', 'filename': 'a.md', 'text': ''},
        {'title': '标题', 'filename': 'a.md'},
    ]:
        response = client.post('/api/documents', json=body)
        assert response.status_code == 422, body
        assert response.json()['error']['code'] == 'invalid_request'


def test_list_is_paginated_newest_first(client, make_document):
    for number in range(25):
        make_document(number)

    first = client.get('/api/documents', params={'page': 1, 'page_size': 10}).json()
    assert first['total'] == 25
    assert first['pages'] == 2
    assert len(first['items']) == 10
    assert first['items'][0]['title'] == '资料 24'

    second = client.get('/api/documents', params={'page': 2, 'page_size': 10}).json()
    assert [item['title'] for item in second['items']][:2] == ['资料 14', '资料 13']


def test_limits_apply_after_trimming(client):
    response = client.post('/api/documents', json={'title': '  ' + '题' * 80 + '  ', 'filename': ' padded.md ', 'text': '正文'})
    assert response.status_code == 201
    assert response.json()['title'] == '题' * 80
    assert response.json()['filename'] == 'padded.md'


def test_page_far_beyond_the_end_is_empty(client, make_document):
    make_document(1)
    response = client.get('/api/documents', params={'page': 10 ** 19})
    assert response.status_code == 200
    assert response.json()['items'] == []


def test_delete_document(client, make_document):
    created = make_document(1)
    assert client.delete(f"/api/documents/{created['id']}").status_code == 204
    assert client.get(f"/api/documents/{created['id']}").status_code == 404
    assert client.get('/api/documents').json()['total'] == 0
