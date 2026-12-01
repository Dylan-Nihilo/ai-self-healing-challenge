import { useCallback, useState, type FormEvent } from 'react';
import { api, errorMessage, type Job, type JobState } from '../../api/client';
import Icon from '../../components/Icon';
import { usePolling } from '../../hooks/usePolling';
import { formatTime } from '../../lib/format';

type Filter = 'all' | JobState;

const FILTERS: { value: Filter; label: string }[] = [
  { value: 'all', label: '全部' },
  { value: 'queued', label: '排队中' },
  { value: 'working', label: '处理中' },
  { value: 'done', label: '已完成' },
  { value: 'failed', label: '失败' },
];

const STATE_LABELS: Record<string, string> = { queued: '排队中', working: '处理中', done: '已完成', failed: '失败' };

export default function JobsPanel() {
  const [filter, setFilter] = useState<Filter>('all');
  const [jobs, setJobs] = useState<Job[]>([]);
  const [title, setTitle] = useState('');
  const [notice, setNotice] = useState('');
  const [refreshError, setRefreshError] = useState('');

  const load = useCallback(() => {
    api
      .jobs(filter === 'all' ? undefined : filter)
      .then(value => {
        setJobs(value.items);
        setRefreshError('');
      })
      .catch(cause => setRefreshError(errorMessage(cause)));
  }, [filter]);

  usePolling(load, 2000);

  async function create(event: FormEvent) {
    event.preventDefault();
    try {
      await api.createJob(title.trim() || undefined);
      setTitle('');
      setNotice('');
      load();
    } catch (cause) {
      setNotice(errorMessage(cause));
    }
  }

  async function retry(job: Job) {
    try {
      await api.retryJob(job.id);
      load();
    } catch (cause) {
      setNotice(errorMessage(cause));
    }
  }

  async function download(job: Job) {
    try {
      const blob = await api.jobFile(job.id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${job.title}.zip`;
      link.click();
      URL.revokeObjectURL(url);
      setNotice('');
    } catch {
      setNotice('下载失败，请重试。');
    }
  }

  return (
    <section className="panel" aria-labelledby="jobs-title">
      <header className="panel-header">
        <h2 id="jobs-title">归档任务</h2>
        <span className="panel-meta">由后台 worker 生成 ZIP</span>
      </header>

      <form className="inline-form" onSubmit={create}>
        <input
          aria-label="任务标题"
          value={title}
          maxLength={80}
          placeholder="任务标题（可选）"
          onChange={event => setTitle(event.target.value)}
        />
        <button className="primary">
          <Icon name="plus" width="15" height="15" />
          新建归档
        </button>
      </form>

      {(notice || refreshError) && (
        <p className="inline-error" role="alert">
          {notice || refreshError}
        </p>
      )}

      <div className="tabs" role="tablist" aria-label="任务筛选">
        {FILTERS.map(item => (
          <button key={item.value} role="tab" aria-selected={filter === item.value} onClick={() => setFilter(item.value)}>
            {item.label}
          </button>
        ))}
      </div>

      <ul className="rows" aria-label="归档任务列表">
        {jobs.map(job => (
          <li key={job.id} className={`row job job-${job.state}`} data-job-id={job.id} data-state={job.state}>
            <div className="job-main">
              <strong>{job.title}</strong>
              <small>
                {job.id} · {formatTime(job.created_at)}
                {job.worker ? ` · ${job.worker}` : ''}
              </small>
              {job.state === 'working' && (
                <progress value={job.processed} max={Math.max(job.total, 1)} aria-label={`${job.title} 处理进度`} />
              )}
              {job.error && <p className="job-error">{job.error}</p>}
            </div>
            <div className="job-side">
              <span className="state">{STATE_LABELS[job.state] ?? job.state}</span>
              {job.state === 'done' && (
                <button className="link-button" onClick={() => void download(job)}>
                  <Icon name="download" width="14" height="14" />
                  下载
                </button>
              )}
              {job.state === 'failed' && (
                <button className="link-button" onClick={() => void retry(job)}>
                  <Icon name="refresh" width="14" height="14" />
                  重试
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {jobs.length === 0 && <p className="empty">没有符合条件的任务。</p>}
    </section>
  );
}
