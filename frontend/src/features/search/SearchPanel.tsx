import { useEffect, useState } from 'react';
import { api, errorMessage, type DocumentDetail, type SearchResult } from '../../api/client';
import Icon from '../../components/Icon';

export default function SearchPanel({ onOpen }: { onOpen: (document: DocumentDetail) => void }) {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<SearchResult | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const text = query.trim();
    if (!text) {
      setResult(null);
      setError('');
      return;
    }
    api
      .search(text)
      .then(value => {
        setResult(value);
        setError('');
      })
      .catch(cause => setError(errorMessage(cause)));
  }, [query]);

  async function open(id: string) {
    try {
      onOpen(await api.document(id));
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  return (
    <section className="panel" aria-labelledby="search-title">
      <header className="panel-header">
        <h2 id="search-title">搜索资料</h2>
        <span className="panel-meta">匹配标题与正文</span>
      </header>

      <div className="search-box">
        <Icon name="search" width="16" height="16" />
        <input
          type="search"
          aria-label="搜索资料"
          value={query}
          maxLength={100}
          placeholder="输入关键词，例如“归档”"
          onChange={event => setQuery(event.target.value)}
        />
      </div>

      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}

      {result && (
        <>
          <p className="result-summary" role="status">
            找到 {result.total} 份与「{result.query}」相关的资料
          </p>
          <ul className="rows" aria-label="搜索结果">
            {result.items.map(item => (
              <li key={item.id} className="row">
                <button className="row-main" onClick={() => void open(item.id)}>
                  <Icon name="file" />
                  <span>
                    <strong>{item.title}</strong>
                    <small className="excerpt">{item.excerpt}</small>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
