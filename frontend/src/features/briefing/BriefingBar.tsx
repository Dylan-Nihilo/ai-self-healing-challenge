import type { Briefing } from '../../api/client';

type Props = { briefing: Briefing; onTickets: () => void; onTask: () => void };

/** The assessment entry point. It wraps the product; it is not a product feature. */
export default function BriefingBar({ briefing, onTickets, onTask }: Props) {
  const tickets = briefing.groups.flatMap(group => group.tickets);
  const first = tickets[0];

  return (
    <section className="briefing-bar" aria-label="工程考核">
      <strong>工程考核</strong>
      <p>
        你接手的系统有 {tickets.length} 张待处理工单{first ? `，建议从 ${first.id} 开始` : ''}。
      </p>
      <div className="briefing-actions">
        <button className="secondary" onClick={onTickets}>
          查看工单
        </button>
        <button className="secondary" onClick={onTask}>
          任务书
        </button>
      </div>
    </section>
  );
}
