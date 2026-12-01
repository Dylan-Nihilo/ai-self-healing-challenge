import { useMemo, type MouseEvent } from 'react';
import type { Briefing } from '../../api/client';
import Icon from '../../components/Icon';
import { renderMarkdown, withoutTitle } from './markdown';

export type BriefingView = { kind: 'tickets' } | { kind: 'task' } | { kind: 'ticket'; id: string };

type Props = { briefing: Briefing; view: BriefingView; onNavigate: (view: BriefingView) => void; onClose: () => void };

export default function BriefingDrawer({ briefing, view, onNavigate, onClose }: Props) {
  const tickets = useMemo(() => briefing.groups.flatMap(group => group.tickets), [briefing]);
  const ticket = view.kind === 'ticket' ? tickets.find(item => item.id === view.id) : undefined;
  const heading = view.kind === 'task' ? '任务书' : ticket ? `${ticket.id} ${ticket.title}` : '工单池';
  const html = useMemo(() => {
    if (view.kind === 'task') return renderMarkdown(withoutTitle(briefing.task));
    return ticket ? renderMarkdown(withoutTitle(ticket.body)) : '';
  }, [view, ticket, briefing]);

  // Links between tickets stay inside the drawer.
  function follow(event: MouseEvent<HTMLElement>) {
    const link = (event.target as HTMLElement).closest<HTMLAnchorElement>('a[data-ticket]');
    if (!link) return;
    event.preventDefault();
    onNavigate({ kind: 'ticket', id: link.dataset.ticket ?? '' });
  }

  return (
    <aside className="briefing-drawer" aria-label="工单池">
      <header className="briefing-header">
        {view.kind !== 'tickets' && (
          <button className="icon-button" aria-label="返回工单列表" onClick={() => onNavigate({ kind: 'tickets' })}>
            <Icon name="arrow" style={{ transform: 'rotate(180deg)' }} />
          </button>
        )}
        <h2>{heading}</h2>
        <button className="icon-button" aria-label="关闭工单池" onClick={onClose}>
          <Icon name="close" />
        </button>
      </header>

      {view.kind === 'tickets' ? (
        <div className="briefing-body">
          {briefing.groups.map(group => (
            <section key={group.name}>
              <h3>{group.name}</h3>
              <ul className="ticket-list">
                {group.tickets.map(item => (
                  <li key={item.id}>
                    <button onClick={() => onNavigate({ kind: 'ticket', id: item.id })}>
                      <span className={`priority priority-${item.priority.toLowerCase()}`}>{item.priority}</span>
                      <span className="ticket-id">{item.id}</span>
                      <span className="ticket-title">{item.title}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      ) : (
        <article className="briefing-body markdown" onClick={follow} dangerouslySetInnerHTML={{ __html: html }} />
      )}
    </aside>
  );
}
