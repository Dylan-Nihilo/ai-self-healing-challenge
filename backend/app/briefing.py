"""Assessment briefing shown in the UI: the task brief and the ticket pool.

This is the wrapper around the challenge, not part of the product. It serves the Markdown files
from the repository as they are, so the page and the files can never disagree.
"""
from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter

GROUPS = [('AI', 'AI harness'), ('INC', '故障'), ('FEAT', '功能'), ('ENG', '工程')]
TITLE = re.compile(r'^#\s+(\S+)\s+(.+)$', re.MULTILINE)
PRIORITY = re.compile(r'^-\s*优先级：\s*(P\d)', re.MULTILINE)


def load(root: Path) -> dict:
    tickets_dir = root / 'tickets'
    if not tickets_dir.is_dir():
        return {'available': False, 'task': '', 'groups': []}
    tickets = []
    for path in sorted(tickets_dir.glob('*-*.md')):
        body = path.read_text(encoding='utf-8')
        title, priority = TITLE.search(body), PRIORITY.search(body)
        tickets.append({
            'id': path.stem,
            'title': title.group(2).strip().replace('`', '') if title else path.stem,   # plain text for lists
            'priority': priority.group(1) if priority else '',
            'body': body,
        })
    groups = [{'name': name, 'tickets': [ticket for ticket in tickets if ticket['id'].split('-')[0] == prefix]}
              for prefix, name in GROUPS]
    task = root / 'docs' / 'TASK.md'
    return {
        'available': True,
        'task': task.read_text(encoding='utf-8') if task.is_file() else '',
        'groups': [group for group in groups if group['tickets']],
    }


def build_router(root: Path) -> APIRouter:
    router = APIRouter()

    @router.get('/briefing')
    def briefing():
        return load(root)

    return router
