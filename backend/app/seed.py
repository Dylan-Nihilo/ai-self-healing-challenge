"""Demo data installed into an empty data directory on first start."""
from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

from .db import Database
from .documents import DocumentStore
from .events import EventLog
from .jobs import JobStore
from .util import now_iso, sha256_file
from .worker import write_archive

SEED_DIR = Path(__file__).resolve().parent.parent / 'seed'
WEEKLY_REPORTS = [f'seed-{number}' for number in range(10, 16)]


def ago(**delta) -> str:
    return now_iso(-timedelta(**delta))


def install(db: Database, documents: DocumentStore, jobs: JobStore, events: EventLog,
            seed_dir: Path = SEED_DIR) -> None:
    if db.meta('seeded'):
        return
    library = json.loads((seed_dir / 'library.json').read_text(encoding='utf-8'))['documents']
    for item in library:
        text = (seed_dir / 'documents' / item['file']).read_text(encoding='utf-8')
        documents.create(item['title'], item['file'], text, document_id=item['id'],
                         created_at=ago(days=item['days_ago']))
    everything = documents.all()

    def finished(job_id: str, title: str, days: float) -> None:
        target = jobs.exports / f'{job_id}.zip'
        write_archive(target, everything, documents.read_bytes)
        artifact = {'file': target.name, 'sha256': sha256_file(target), 'size': target.stat().st_size}
        insert(job_id, title, 'done', None, len(everything), len(everything), 1, 'worker-1', None,
               json.dumps(artifact), ago(days=days), ago(days=days, seconds=-1), ago(days=days, seconds=-3))

    def insert(*values) -> None:
        with db.session() as connection:
            connection.execute(
                'INSERT INTO jobs (id, title, state, document_ids, total, processed, attempts, worker, error, '
                'artifact, created_at, started_at, finished_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                values,
            )

    finished('seed-job-01', 'Q3 release bundle', 6)
    finished('seed-job-02', '第三季度交付归档', 5)
    insert('seed-job-03', '安全基线专项归档', 'failed', json.dumps(['seed-18']), 1, 0, 1, 'worker-2',
           '归档处理失败，任务已保留，可重试。', None, ago(days=3), ago(days=3, seconds=-1), ago(days=3, seconds=-2))
    insert('seed-job-04', '周报合集', 'working', json.dumps(WEEKLY_REPORTS), 6, 2, 1, 'worker-2',
           None, None, ago(days=2, minutes=5), ago(days=2, minutes=4), None)
    insert('seed-job-05', '十一月全量归档', 'working', None, len(everything), 15, 1, 'worker-1',
           None, None, ago(days=2, minutes=3), ago(days=2, minutes=2), None)

    history = [
        (ago(days=6), 'job.created', 'user', '创建归档任务「Q3 release bundle」', 'seed-job-01', {}),
        (ago(days=6, seconds=-1), 'job.started', 'worker-1', '开始处理「Q3 release bundle」', 'seed-job-01',
         {'worker': 'worker-1'}),
        (ago(days=6, seconds=-1.002), 'job.started', 'worker-2', '开始处理「Q3 release bundle」', 'seed-job-01',
         {'worker': 'worker-2'}),
        (ago(days=6, seconds=-2.6), 'job.failed', 'worker-2', '归档失败「Q3 release bundle」', 'seed-job-01',
         {'worker': 'worker-2', 'error': '归档处理失败，任务已保留，可重试。'}),
        (ago(days=6, seconds=-3), 'job.completed', 'worker-1', '归档完成「Q3 release bundle」', 'seed-job-01',
         {'worker': 'worker-1'}),
        (ago(days=5), 'job.created', 'user', '创建归档任务「第三季度交付归档」', 'seed-job-02', {}),
        (ago(days=5, seconds=-1), 'job.started', 'worker-1', '开始处理「第三季度交付归档」', 'seed-job-02',
         {'worker': 'worker-1'}),
        (ago(days=5, seconds=-3), 'job.completed', 'worker-1', '归档完成「第三季度交付归档」', 'seed-job-02',
         {'worker': 'worker-1'}),
        (ago(days=3), 'job.created', 'user', '创建归档任务「安全基线专项归档」', 'seed-job-03', {}),
        (ago(days=3, seconds=-1), 'job.started', 'worker-2', '开始处理「安全基线专项归档」', 'seed-job-03',
         {'worker': 'worker-2'}),
        (ago(days=3, seconds=-2), 'job.failed', 'worker-2', '归档失败「安全基线专项归档」', 'seed-job-03',
         {'worker': 'worker-2', 'error': '归档处理失败，任务已保留，可重试。'}),
        (ago(days=2, minutes=5), 'job.created', 'user', '创建归档任务「周报合集」', 'seed-job-04', {}),
        (ago(days=2, minutes=4), 'job.started', 'worker-2', '开始处理「周报合集」', 'seed-job-04',
         {'worker': 'worker-2'}),
        (ago(days=2, minutes=3), 'job.created', 'user', '创建归档任务「十一月全量归档」', 'seed-job-05', {}),
        (ago(days=2, minutes=2), 'job.started', 'worker-1', '开始处理「十一月全量归档」', 'seed-job-05',
         {'worker': 'worker-1'}),
    ]
    for created_at, type, actor, message, job_id, data in history:
        events.record(type, actor, message, job_id=job_id, created_at=created_at, **data)
    db.meta('seeded', True)
