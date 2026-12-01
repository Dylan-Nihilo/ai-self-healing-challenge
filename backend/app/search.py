"""Substring search over document titles and bodies."""
from __future__ import annotations

from fastapi import APIRouter, Query

from .db import Database
from .errors import ApiError

BEFORE, AFTER = 30, 90


def excerpt(body: str, query: str) -> str:
    position = body.lower().find(query.lower())
    if position < 0:
        return body[:BEFORE + AFTER].strip()
    start = max(0, position - BEFORE)
    end = min(len(body), position + len(query) + AFTER)
    return ('…' if start else '') + body[start:end].strip() + ('…' if end < len(body) else '')


class SearchService:
    def __init__(self, db: Database):
        self.db = db

    def search(self, query: str, limit: int = 20) -> dict:
        pattern = f'%{query}%'
        with self.db.session() as connection:
            total = connection.execute(
                'SELECT COUNT(*) FROM search_index WHERE title LIKE ? OR body LIKE ?', (pattern, pattern)
            ).fetchone()[0]
            rows = connection.execute(
                'SELECT document_id, title, body FROM search_index WHERE title LIKE ? OR body LIKE ? '
                'ORDER BY title, document_id LIMIT ?',
                (pattern, pattern, limit),
            ).fetchall()
        items = [{'id': row['document_id'], 'title': row['title'], 'excerpt': excerpt(row['body'], query)}
                 for row in rows]
        return {'query': query, 'total': total, 'items': items}


def build_router(search: SearchService) -> APIRouter:
    router = APIRouter()

    @router.get('/search')
    def run_search(q: str = '', limit: int = Query(20, ge=1, le=50)):
        query = q.strip()
        if not 1 <= len(query) <= 100:
            raise ApiError('invalid_query', '请输入 1–100 字的检索内容。', 400)
        return search.search(query, limit)

    return router
