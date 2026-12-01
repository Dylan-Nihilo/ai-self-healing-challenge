import { useCallback, useEffect, useRef, useState } from 'react';
import { api, errorMessage, type DocumentDetail, type DocumentPage, type DocumentSummary } from '../../api/client';
import Icon from '../../components/Icon';
import Modal from '../../components/Modal';
import Pagination from '../../components/Pagination';
import { formatDate, formatSize } from '../../lib/format';
import UploadForm from './UploadForm';

type Props = { onOpen: (document: DocumentDetail) => void; onChanged: () => void };

export default function LibraryPanel({ onOpen, onChanged }: Props) {
  const [page, setPage] = useState(1);
  const [data, setData] = useState<DocumentPage | null>(null);
  const [error, setError] = useState('');
  const [creating, setCreating] = useState(false);

  const latest = useRef(0);

  const load = useCallback(async () => {
    // Pages can be requested faster than they arrive; only the newest request may update the list.
    const ticket = ++latest.current;
    try {
      const value = await api.documents(page);
      if (ticket === latest.current) {
        setData(value);
        setError('');
      }
    } catch (cause) {
      if (ticket === latest.current) setError(errorMessage(cause));
    }
  }, [page]);

  useEffect(() => {
    void load();
  }, [load]);

  async function open(id: string) {
    try {
      onOpen(await api.document(id));
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  async function remove(document: DocumentSummary) {
    if (!window.confirm(`确定删除「${document.title}」吗？`)) return;
    try {
      await api.deleteDocument(document.id);
      await load();
      onChanged();
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  return (
    <section className="panel" aria-labelledby="library-title">
      <header className="panel-header">
        <h2 id="library-title">资料库</h2>
        <span className="panel-meta">{data ? `共 ${data.total} 份` : ''}</span>
        <button className="secondary" onClick={() => setCreating(true)}>
          <Icon name="plus" width="15" height="15" />
          新增资料
        </button>
      </header>

      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}

      <ul className="rows" aria-label="资料列表">
        {data?.items.map(document => (
          <li key={document.id} className="row">
            <button className="row-main" onClick={() => void open(document.id)}>
              <Icon name="file" />
              <span>
                <strong>{document.title}</strong>
                <small>
                  {document.filename} · {formatSize(document.size)} · {formatDate(document.created_at)}
                </small>
              </span>
            </button>
            <button className="icon-button" aria-label={`删除 ${document.title}`} onClick={() => void remove(document)}>
              <Icon name="trash" width="16" height="16" />
            </button>
          </li>
        ))}
      </ul>
      {data && data.items.length === 0 && <p className="empty">这一页没有资料。</p>}

      {data && <Pagination label="资料分页" page={page} pages={data.pages} onChange={setPage} />}

      {creating && (
        <Modal title="新增资料" onClose={() => setCreating(false)}>
          <UploadForm
            onCreated={() => {
              setCreating(false);
              if (page === 1) void load();
              else setPage(1);
              onChanged();
            }}
          />
        </Modal>
      )}
    </section>
  );
}
