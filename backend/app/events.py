"""Append-only activity log shown in the UI and used for troubleshooting."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Query

from .db import Database
from .util import now_iso

KEEP = 2000


class EventLog:
    def __init__(self, db: Database):
        self.db = db

    def record(self, type: str, actor: str, message: str, job_id: str | None = None,
               created_at: str | None = None, **data: Any) -> None:
        with self.db.session() as connection:
            connection.execute(
                'INSERT INTO events (created_at, type, actor, message, job_id, data) VALUES (?, ?, ?, ?, ?, ?)',
                (created_at or now_iso(), type, actor, message, job_id, json.dumps(data, ensure_ascii=False)),
            )
            connection.execute('DELETE FROM events WHERE seq <= (SELECT MAX(seq) FROM events) - ?', (KEEP,))

    def list(self, limit: int = 50, type: str | None = None, job_id: str | None = None) -> list[dict]:
        clauses, values = [], []
        if type:
            clauses.append('type = ?')
            values.append(type)
        if job_id:
            clauses.append('job_id = ?')
            values.append(job_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ''
        with self.db.session() as connection:
            rows = connection.execute(
                f'SELECT * FROM events {where} ORDER BY seq DESC LIMIT ?', (*values, limit)
            ).fetchall()
        return [{**dict(row), 'data': json.loads(row['data'])} for row in rows]


def build_router(events: EventLog) -> APIRouter:
    router = APIRouter()

    @router.get('/events')
    def list_events(limit: int = Query(50, ge=1, le=500), type: str | None = None, job_id: str | None = None):
        return {'items': events.list(limit, type, job_id)}

    return router
