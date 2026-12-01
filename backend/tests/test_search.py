def test_search_matches_title_and_body(client, make_document):
    make_document(1, title='归档约定', text='资料应当安全保存。')
    make_document(2, title='值班手册', text='按优先级处理工单。')

    by_title = client.get('/api/search', params={'q': '归档'}).json()
    assert [item['title'] for item in by_title['items']] == ['归档约定']

    by_body = client.get('/api/search', params={'q': '工单'}).json()
    assert by_body['total'] == 1
    assert '工单' in by_body['items'][0]['excerpt']


def test_search_ignores_ascii_case(client, make_document):
    make_document(1, text='归档文件是 ZIP 格式。')
    assert client.get('/api/search', params={'q': 'zip'}).json()['total'] == 1


def test_search_without_match_is_empty(client, make_document):
    make_document(1)
    body = client.get('/api/search', params={'q': '不存在的词'}).json()
    assert body == {'query': '不存在的词', 'total': 0, 'items': []}


def test_blank_query_is_rejected(client):
    response = client.get('/api/search', params={'q': '   '})
    assert response.status_code == 400
    assert response.json()['error']['code'] == 'invalid_query'
