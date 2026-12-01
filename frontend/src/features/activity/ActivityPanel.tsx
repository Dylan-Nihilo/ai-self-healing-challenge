import { useCallback, useState } from 'react';
import { api, type EventItem } from '../../api/client';
import { usePolling } from '../../hooks/usePolling';
import { formatTime } from '../../lib/format';

const ACTOR_LABELS: Record<string, string> = { user: '用户', system: '系统' };

export default function ActivityPanel() {
  const [events, setEvents] = useState<EventItem[]>([]);

  const load = useCallback(() => {
    api
      .events(30)
      .then(value => setEvents(value.items))
      .catch(() => undefined);
  }, []);

  usePolling(load, 4000);

  return (
    <aside className="panel activity" aria-labelledby="activity-title">
      <header className="panel-header">
        <h2 id="activity-title">运行记录</h2>
        <span className="panel-meta">最近 {events.length} 条</span>
      </header>
      <ol className="timeline" aria-label="运行记录列表">
        {events.map(event => (
          <li key={event.seq} className={`event event-${event.type.split('.')[1] ?? 'info'}`}>
            <div className="event-line">
              <strong>{event.message}</strong>
              <time dateTime={event.created_at}>{formatTime(event.created_at)}</time>
            </div>
            <small>
              {ACTOR_LABELS[event.actor] ?? event.actor} · {event.type}
              {event.job_id ? ` · ${event.job_id}` : ''}
            </small>
          </li>
        ))}
      </ol>
    </aside>
  );
}
