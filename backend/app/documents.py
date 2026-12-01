"""Document library: metadata in SQLite, original files on disk."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .db import Database
from .errors import ApiError
from .events import EventLog
from .util import new_id, now_iso

ALLOWED_SUFFIXES = ('.md', '.txt')
SUMMARY_COLUMNS = 'id, title, filename, size, created_at'

# Length limits apply after surrounding whitespace is removed.
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Filename = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class DocumentInput(BaseModel):
    model_config = ConfigDict(extra='forbid')

    title: Title
    filename: Filename
    text: str = Field(min_length=1, max_length=200_000)


class DocumentStore:
    def __init__(self, db: Database, root: Path, events: EventLog):
        self.db, self.root, self.events = db, root, events
        root.mkdir(parents=True, exist_ok=True)

    def list(self, page: int, page_size: int) -> dict:
        offset = (page - 1) * page_size
        with self.db.session() as connection:
            total = connection.execute('SELECT COUNT(*) FROM documents').fetchone()[0]
            rows = [] if offset >= total else connection.execute(
                f'SELECT {SUMMARY_COLUMNS} FROM documents ORDER BY created_at DESC, rowid DESC LIMIT ? OFFSET ?',
                (page_size, offset),
            ).fetchall()
        return {'items': [dict(row) for row in rows], 'page': page, 'page_size': page_size,
                'total': total, 'pages': total // page_size}

    def all(self) -> list[dict]:
        with self.db.session() as connection:
            rows = connection.execute(f'SELECT {SUMMARY_COLUMNS} FROM documents ORDER BY created_at, rowid').fetchall()
        return [dict(row) for row in rows]

    def summary(self, document_id: str) -> dict:
        with self.db.session() as connection:
            row = connection.execute(
                f'SELECT {SUMMARY_COLUMNS} FROM documents WHERE id = ?', (document_id,)
            ).fetchone()
        if row is None:
            raise ApiError('document_not_found', '资料不存在。', 404)
        return dict(row)

    def read_bytes(self, document: dict) -> bytes:
        try:
            return (self.root / document['filename']).read_bytes()
        except OSError:
            raise ApiError('document_unreadable', f'资料原件无法读取：{document["filename"]}', 503)

    def get(self, document_id: str) -> dict:
        document = self.summary(document_id)
        return {**document, 'text': self.read_bytes(document).decode('utf-8', errors='replace')}

    def create(self, title: str, filename: str, text: str, document_id: str | None = None,
               created_at: str | None = None) -> dict:
        if not filename.lower().endswith(ALLOWED_SUFFIXES):
            raise ApiError('invalid_request', '文件名需以 .md 或 .txt 结尾。', 422)
        data = text.encode('utf-8')
        document = {'id': document_id or new_id(), 'title': title, 'filename': filename,
                    'size': len(data), 'created_at': created_at or now_iso()}
        try:
            with self.db.session() as connection:
                # The UNIQUE constraint on filename decides the winner when two requests race.
                connection.execute(
                    'INSERT INTO documents (id, title, filename, size, created_at) VALUES (?, ?, ?, ?, ?)',
                    tuple(document.values()),
                )
                connection.execute(
                    'INSERT INTO search_index (document_id, title, body) VALUES (?, ?, ?)',
                    (document['id'], title, text),
                )
                (self.root / filename).write_bytes(data)
        except sqlite3.IntegrityError:
            raise ApiError('filename_taken', '文件名已存在，请换一个文件名。', 409)
        return document

    def delete(self, document_id: str) -> None:
        document = self.summary(document_id)
        with self.db.session() as connection:
            connection.execute('DELETE FROM documents WHERE id = ?', (document_id,))
        (self.root / document['filename']).unlink(missing_ok=True)
        self.events.record('document.deleted', 'user', f'删除资料「{document["title"]}」', document_id=document_id)


def build_router(documents: DocumentStore, events: EventLog) -> APIRouter:
    router = APIRouter()

    @router.get('/documents')
    def list_documents(page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=50)):
        return documents.list(page, page_size)

    @router.post('/documents', status_code=201)
    def create_document(body: DocumentInput):
        document = documents.create(body.title, body.filename, body.text)
        events.record('document.created', 'user', f'新增资料「{document["title"]}」', document_id=document['id'])
        return document

    @router.get('/documents/{document_id}')
    def get_document(document_id: str):
        return documents.get(document_id)

    @router.delete('/documents/{document_id}', status_code=204)
    def delete_document(document_id: str):
        documents.delete(document_id)
        return Response(status_code=204)

    return router
