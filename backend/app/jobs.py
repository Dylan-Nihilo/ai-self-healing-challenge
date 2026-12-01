"""Archive jobs: a persistent queue consumed by the worker pool."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from .db import Database
from .documents import DocumentStore, Title
from .errors import ApiError
from .events import EventLog
from .util import new_id, now_iso

STATES = ('queued', 'working', 'done', 'failed')


class JobInput(BaseModel):
    model_config = ConfigDict(extra='forbid')

    title: Title = '资料归档'
    document_ids: list[str] | None = Field(default=None, min_length=1, max_length=500)


def serialize(row) -> dict:
    job = dict(row)
    job['document_ids'] = json.loads(job['document_ids']) if job['document_ids'] else None
    job['artifact'] = json.loads(job['artifact']) if job['artifact'] else None
    return job


class JobStore:
    def __init__(self, db: Database, exports: Path, documents: DocumentStore, events: EventLog):
        self.db, self.exports, self.documents, self.events = db, exports, documents, events
        self.on_enqueue: Callable[[], None] = lambda: None
        exports.mkdir(parents=True, exist_ok=True)

    def create(self, title: str, document_ids: list[str] | None) -> dict:
        if document_ids is not None:
            for document_id in document_ids:
                self.documents.summary(document_id)
            total = len(document_ids)
        else:
            total = len(self.documents.all())
        job_id = new_id()
        with self.db.session() as connection:
            connection.execute(
                'INSERT INTO jobs (id, title, state, document_ids, total, created_at) VALUES (?, ?, ?, ?, ?, ?)',
                (job_id, title, 'queued', json.dumps(document_ids) if document_ids else None, total, now_iso()),
            )
        self.events.record('job.created', 'user', f'创建归档任务「{title}」', job_id=job_id)
        self.on_enqueue()
        return self.get(job_id)

    def get(self, job_id: str) -> dict:
        with self.db.session() as connection:
            row = connection.execute('SELECT * FROM jobs WHERE id = ?', (job_id,)).fetchone()
        if row is None:
            raise ApiError('job_not_found', '归档任务不存在。', 404)
        return serialize(row)

    def list(self, state: str | None = None) -> list[dict]:
        if state is not None and state not in STATES:
            raise ApiError('invalid_request', '未知的任务状态。', 422)
        with self.db.session() as connection:
            if state:
                rows = connection.execute(
                    'SELECT * FROM jobs WHERE state = ? ORDER BY created_at DESC, rowid DESC', (state,)
                ).fetchall()
            else:
                rows = connection.execute('SELECT * FROM jobs ORDER BY created_at DESC, rowid DESC').fetchall()
        return [serialize(row) for row in rows]

    def update(self, job_id: str, **fields: Any) -> None:
        assignments = ', '.join(f'{name} = ?' for name in fields)
        with self.db.session() as connection:
            connection.execute(f'UPDATE jobs SET {assignments} WHERE id = ?', (*fields.values(), job_id))

    def retry(self, job_id: str) -> dict:
        job = self.get(job_id)
        if job['state'] != 'failed':
            raise ApiError('job_not_retryable', '只有失败的任务可以重试。', 409)
        self.update(job_id, state='queued', error=None, artifact=None, processed=0, worker=None,
                    started_at=None, finished_at=None)
        self.events.record('job.retried', 'user', f'重试归档任务「{job["title"]}」', job_id=job_id)
        self.on_enqueue()
        return self.get(job_id)

    def artifact_path(self, job: dict) -> Path:
        if job['state'] != 'done' or not job['artifact']:
            raise ApiError('artifact_not_ready', '资料包尚未生成。', 409)
        path = self.exports / job['artifact']['file']
        if not path.is_file():
            raise ApiError('artifact_missing', '资料包文件缺失，请重新归档。', 409)
        return path


def build_router(jobs: JobStore) -> APIRouter:
    router = APIRouter()

    @router.get('/jobs')
    def list_jobs(state: str | None = None):
        return {'items': jobs.list(state)}

    @router.post('/jobs', status_code=201)
    def create_job(body: JobInput | None = None):
        body = body or JobInput()
        return jobs.create(body.title, body.document_ids)

    @router.get('/jobs/{job_id}')
    def get_job(job_id: str):
        return jobs.get(job_id)

    @router.post('/jobs/{job_id}/retry')
    def retry_job(job_id: str):
        return jobs.retry(job_id)

    @router.get('/jobs/{job_id}/file')
    def download(job_id: str):
        job = jobs.get(job_id)
        path = jobs.artifact_path(job)
        headers = {'Content-Disposition': f'attachment; filename="{job["title"]}.zip"'}
        return FileResponse(path, media_type='application/zip', headers=headers)

    return router
