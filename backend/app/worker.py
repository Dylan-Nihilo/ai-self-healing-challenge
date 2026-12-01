"""Worker pool that turns queued archive jobs into ZIP files."""
from __future__ import annotations

import json
import logging
import threading
import time
import zipfile
from pathlib import Path
from typing import Callable

from .config import Settings
from .documents import DocumentStore
from .errors import ApiError
from .events import EventLog
from .jobs import JobStore, serialize
from .util import now_iso, sha256_file

logger = logging.getLogger('workstation.worker')
IDLE_POLL_SECONDS = 0.5


def write_archive(target: Path, documents: list[dict], read: Callable[[dict], bytes],
                  on_progress: Callable[[int], None] = lambda done: None) -> None:
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for index, document in enumerate(documents, start=1):
            archive.writestr(document['filename'], read(document))
            on_progress(index)


class WorkerPool:
    def __init__(self, settings: Settings, documents: DocumentStore, jobs: JobStore, events: EventLog):
        self.settings, self.documents, self.jobs, self.events = settings, documents, jobs, events
        self._stop = threading.Event()
        self._wake = threading.Condition()
        self._threads: list[threading.Thread] = []

    @property
    def size(self) -> int:
        return len(self._threads)

    def start(self) -> None:
        self._stop.clear()
        for index in range(self.settings.worker_concurrency):
            name = f'worker-{index + 1}'
            thread = threading.Thread(target=self._run, args=(name,), name=name, daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self) -> None:
        self._stop.set()
        with self._wake:
            self._wake.notify_all()
        for thread in self._threads:
            thread.join(timeout=5)
        self._threads.clear()

    def notify(self) -> None:
        """Wake one idle worker after a job is queued."""
        with self._wake:
            self._wake.notify()

    def _run(self, name: str) -> None:
        while not self._stop.is_set():
            try:
                job = self.claim_next(name)
            except Exception:
                logger.exception('%s could not claim a job', name)
                job = None
            if job is None:
                with self._wake:
                    self._wake.wait(IDLE_POLL_SECONDS)
                continue
            self.process(job, name)

    def claim_next(self, worker: str) -> dict | None:
        """Pick the oldest queued job and mark it as being worked on."""
        with self.jobs.db.session() as connection:
            row = connection.execute(
                "SELECT * FROM jobs WHERE state = 'queued' ORDER BY created_at, rowid LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            job = serialize(row)
            connection.execute(
                "UPDATE jobs SET state = 'working', worker = ?, started_at = ?, attempts = ?, processed = 0, error = NULL "
                'WHERE id = ?',
                (worker, now_iso(), job['attempts'] + 1, job['id']),
            )
        self.events.record('job.started', worker, f'开始处理「{job["title"]}」', job_id=job['id'], worker=worker)
        return job

    def _resolve(self, job: dict) -> list[dict]:
        if job['document_ids'] is None:
            return self.documents.all()
        return [self.documents.summary(document_id) for document_id in job['document_ids']]

    def process(self, job: dict, worker: str) -> None:
        job_id = job['id']
        final = self.jobs.exports / f'{job_id}.zip'
        part = self.jobs.exports / f'{job_id}.zip.part'
        delay = self.settings.step_delay_ms / 1000

        def progress(done: int) -> None:
            self.jobs.update(job_id, processed=done)
            if delay:
                time.sleep(delay)

        try:
            documents = self._resolve(job)
            self.jobs.update(job_id, total=len(documents))
            write_archive(part, documents, self.documents.read_bytes, progress)
            part.replace(final)
            artifact = {'file': final.name, 'sha256': sha256_file(final), 'size': final.stat().st_size}
            self.jobs.update(job_id, state='done', artifact=json.dumps(artifact), finished_at=now_iso())
            self.events.record('job.completed', worker, f'归档完成「{job["title"]}」', job_id=job_id, worker=worker)
        except Exception as error:
            logger.exception('%s failed job %s', worker, job_id)
            message = error.message if isinstance(error, ApiError) else '归档处理失败，任务已保留，可重试。'
            self.jobs.update(job_id, state='failed', error=message, finished_at=now_iso())
            self.events.record('job.failed', worker, f'归档失败「{job["title"]}」', job_id=job_id,
                               worker=worker, error=message)
        finally:
            part.unlink(missing_ok=True)

