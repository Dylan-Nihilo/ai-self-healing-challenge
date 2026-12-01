import { useCallback, useEffect, useState } from 'react';
import { api, type Briefing, type DocumentDetail, type Status } from './api/client';
import Modal from './components/Modal';
import ActivityPanel from './features/activity/ActivityPanel';
import BriefingBar from './features/briefing/BriefingBar';
import BriefingDrawer, { type BriefingView } from './features/briefing/BriefingDrawer';
import JobsPanel from './features/jobs/JobsPanel';
import LibraryPanel from './features/library/LibraryPanel';
import SearchPanel from './features/search/SearchPanel';
import { usePolling } from './hooks/usePolling';

export default function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [offline, setOffline] = useState(false);
  const [opened, setOpened] = useState<DocumentDetail | null>(null);
  const [briefing, setBriefing] = useState<Briefing | null>(null);
  const [briefingView, setBriefingView] = useState<BriefingView | null>(null);

  // The assessment brief wraps the product. If it cannot be loaded the product still works.
  useEffect(() => {
    api
      .briefing()
      .then(value => setBriefing(value.available ? value : null))
      .catch(() => setBriefing(null));
  }, []);

  const refresh = useCallback(() => {
    api
      .status()
      .then(value => {
        setStatus(value);
        setOffline(false);
      })
      .catch(() => setOffline(true));
  }, []);

  usePolling(refresh, 5000);

  return (
    <div className={briefing && briefingView ? 'app with-briefing' : 'app'}>
      <header className="topbar">
        <a className="brand" href="/" aria-label="资料工作站首页">
          <img src="/brand.png" alt="万象硅芯" />
        </a>
        <span className="product-name">资料工作站</span>
        <span className={`system-state ${offline ? 'offline' : 'online'}`} role="status">
          {offline
            ? '无法连接工作站'
            : status
              ? `v${status.version} · ${status.documents} 份资料 · ${status.workers} 个 worker`
              : '正在连接'}
        </span>
      </header>

      {briefing && (
        <BriefingBar
          briefing={briefing}
          onTickets={() => setBriefingView({ kind: 'tickets' })}
          onTask={() => setBriefingView({ kind: 'task' })}
        />
      )}

      <main className="workspace">
        <div className="columns">
          <div className="main-column">
            <LibraryPanel onOpen={setOpened} onChanged={refresh} />
            <SearchPanel onOpen={setOpened} />
            <JobsPanel />
          </div>
          <ActivityPanel />
        </div>
      </main>

      {briefing && briefingView && (
        <BriefingDrawer briefing={briefing} view={briefingView} onNavigate={setBriefingView} onClose={() => setBriefingView(null)} />
      )}

      {opened && (
        <Modal title={opened.title} onClose={() => setOpened(null)}>
          <pre className="document-text">{opened.text}</pre>
        </Modal>
      )}
    </div>
  );
}
