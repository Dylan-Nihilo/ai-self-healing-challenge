import { useState, type FormEvent } from 'react';
import { api } from '../../api/client';

export default function UploadForm({ onCreated }: { onCreated: () => void }) {
  const [title, setTitle] = useState('');
  const [filename, setFilename] = useState('');
  const [text, setText] = useState('');
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      await api.createDocument({ title, filename, text });
      onCreated();
    } catch (error) {
      console.error('create document failed', error);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <label>
        资料标题
        <input value={title} maxLength={80} required onChange={event => setTitle(event.target.value)} />
      </label>
      <label>
        文件名
        <input value={filename} maxLength={120} required placeholder="例如 值班手册.md" onChange={event => setFilename(event.target.value)} />
      </label>
      <label>
        正文
        <textarea value={text} rows={10} required onChange={event => setText(event.target.value)} />
      </label>
      <div className="form-actions">
        <button className="primary" disabled={saving}>
          保存资料
        </button>
      </div>
    </form>
  );
}
