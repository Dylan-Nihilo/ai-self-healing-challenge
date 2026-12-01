#!/usr/bin/env python3
"""Export this repository's AI coding sessions into ai-sessions/ for review.

Supported sources:
  Claude Code   ~/.claude/projects/**/*.jsonl
  Codex CLI     ~/.codex/sessions/**/rollout-*.jsonl

Only sessions whose working directory is inside this repository are exported.
The export keeps prompts, assistant messages and tool calls, truncates long
tool output and redacts common credential formats. It needs Python 3.9+ and no
third-party packages.

Always read the exported files before committing them.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

MAX_TEXT = 6000      # prompts, assistant text, tool input
MAX_RESULT = 1500    # tool output
HOME = str(Path.home())

SECRET_PATTERNS = [
    re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----', re.S),
    re.compile(r'\bsk-(?:ant-)?[A-Za-z0-9_\-]{20,}'),
    re.compile(r'\bgh[pousr]_[A-Za-z0-9]{30,}'),
    re.compile(r'\bgithub_pat_[A-Za-z0-9_]{30,}'),
    re.compile(r'\bAKIA[0-9A-Z]{16}\b'),
    re.compile(r'\bxox[baprs]-[A-Za-z0-9\-]{10,}'),
    re.compile(r'\bAIza[0-9A-Za-z_\-]{30,}'),
    re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._\-]{20,}'),
]
ASSIGNMENT = re.compile(
    r'(?i)\b([A-Z0-9_]*(?:api[_-]?key|secret|token|password|passwd)[A-Z0-9_]*)(\s*[=:]\s*)(["\']?)([^\s"\']{8,})'
)
KEEP_ASSIGNMENT_VALUES = {'local-preview', 'test-token'}


def redact(text: str) -> str:
    for pattern in SECRET_PATTERNS:
        text = pattern.sub('[REDACTED]', text)

    def assignment(match: 're.Match[str]') -> str:
        if match.group(4) in KEEP_ASSIGNMENT_VALUES:
            return match.group(0)
        return f'{match.group(1)}{match.group(2)}{match.group(3)}[REDACTED]'

    text = ASSIGNMENT.sub(assignment, text)
    return text.replace(HOME, '~')


def clip(text: str, limit: int) -> str:
    text = redact(text)
    if len(text) <= limit:
        return text
    return f'{text[:limit]}…[truncated {len(text) - limit} chars]'


def scrub(value: Any, limit: int = MAX_TEXT) -> Any:
    if isinstance(value, str):
        return clip(value, limit)
    if isinstance(value, list):
        return [scrub(item, limit) for item in value]
    if isinstance(value, dict):
        return {key: scrub(item, limit) for key, item in value.items()}
    return value


def read_jsonl(path: Path) -> Iterable[dict]:
    with path.open(encoding='utf-8', errors='replace') as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                yield record


def inside(path: Optional[str], roots: List[str]) -> bool:
    if not path:
        return False
    normal = os.path.normpath(path)
    return any(normal == root or normal.startswith(root + os.sep) for root in roots)


def flatten(content: Any) -> str:
    """Tool results arrive as a string or a list of blocks; return plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict):
                parts.append(block.get('text') or f"[{block.get('type', 'block')}]")
            else:
                parts.append(str(block))
        return '\n'.join(parts)
    return '' if content is None else json.dumps(content, ensure_ascii=False)


# ---------------------------------------------------------------- Claude Code

CLAUDE_TYPES = {'user', 'assistant', 'summary', 'system'}


def claude_blocks(content: Any) -> Any:
    if isinstance(content, str):
        return clip(content, MAX_TEXT)
    blocks = []
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict):
            continue
        kind = block.get('type')
        if kind == 'text':
            blocks.append({'type': 'text', 'text': clip(block.get('text', ''), MAX_TEXT)})
        elif kind == 'thinking':
            blocks.append({'type': 'thinking', 'thinking': clip(block.get('thinking', ''), MAX_RESULT)})
        elif kind == 'tool_use':
            blocks.append({'type': 'tool_use', 'id': block.get('id'), 'name': block.get('name'),
                           'input': scrub(block.get('input'))})
        elif kind == 'tool_result':
            blocks.append({'type': 'tool_result', 'tool_use_id': block.get('tool_use_id'),
                           'is_error': bool(block.get('is_error')),
                           'content': clip(flatten(block.get('content')), MAX_RESULT)})
        else:
            blocks.append({'type': kind, 'omitted': True})
    return blocks


def export_claude(path: Path, roots: List[str]) -> Optional[Tuple[List[dict], dict]]:
    records, belongs = [], False
    stats = {'prompts': 0, 'assistant_turns': 0, 'tools': Counter(), 'start': None, 'end': None}
    for record in read_jsonl(path):
        if inside(record.get('cwd'), roots):
            belongs = True
        if record.get('type') not in CLAUDE_TYPES:
            continue
        message = record.get('message') if isinstance(record.get('message'), dict) else {}
        content = claude_blocks(message.get('content')) if message else None
        kept = {
            'type': record.get('type'),
            'timestamp': record.get('timestamp'),
            'sessionId': record.get('sessionId'),
            'cwd': redact(record.get('cwd') or ''),
            'gitBranch': record.get('gitBranch'),
            'isSidechain': bool(record.get('isSidechain')),
            'isMeta': bool(record.get('isMeta')),
        }
        if message:
            kept['message'] = {'role': message.get('role'), 'model': message.get('model'), 'content': content}
        if record.get('type') == 'summary':
            kept['summary'] = clip(str(record.get('summary', '')), MAX_TEXT)
        records.append(kept)

        timestamp = record.get('timestamp')
        if timestamp:
            stats['start'] = stats['start'] or timestamp
            stats['end'] = timestamp
        if record.get('type') == 'assistant':
            stats['assistant_turns'] += 1
            for block in content if isinstance(content, list) else []:
                if block.get('type') == 'tool_use':
                    stats['tools'][block.get('name') or '?'] += 1
        elif record.get('type') == 'user' and not record.get('isMeta') and not record.get('isSidechain'):
            typed = isinstance(content, str) or any(block.get('type') == 'text' for block in content or [])
            if typed:
                stats['prompts'] += 1
    return (records, stats) if belongs and records else None


# ---------------------------------------------------------------------- Codex

CODEX_ITEMS = {'message', 'function_call', 'function_call_output', 'custom_tool_call',
               'custom_tool_call_output', 'local_shell_call', 'local_shell_call_output'}
CODEX_EVENTS = {'user_message', 'agent_message', 'task_started', 'task_complete', 'turn_aborted'}
CODEX_META_KEYS = ('id', 'session_id', 'timestamp', 'cwd', 'cli_version', 'model_provider', 'originator', 'source')
CODEX_CONTEXT_KEYS = ('cwd', 'model', 'effort', 'approval_policy', 'sandbox_policy', 'collaboration_mode')


def export_codex(path: Path, roots: List[str]) -> Optional[Tuple[List[dict], dict]]:
    records, belongs = [], False
    stats = {'prompts': 0, 'assistant_turns': 0, 'tools': Counter(), 'start': None, 'end': None}
    for record in read_jsonl(path):
        payload = record.get('payload') if isinstance(record.get('payload'), dict) else {}
        if inside(payload.get('cwd'), roots):
            belongs = True
        kind, inner = record.get('type'), payload.get('type')
        kept: Optional[Dict[str, Any]] = None
        if kind == 'session_meta':
            kept = {key: scrub(payload.get(key)) for key in CODEX_META_KEYS if key in payload}
        elif kind == 'turn_context':
            kept = {key: scrub(payload.get(key)) for key in CODEX_CONTEXT_KEYS if key in payload}
        elif kind == 'response_item' and inner in CODEX_ITEMS:
            kept = {'type': inner}
            for key in ('role', 'name', 'call_id', 'status'):
                if key in payload:
                    kept[key] = payload[key]
            if inner == 'message':
                text = flatten(payload.get('content'))
                kept['content'] = clip(text, MAX_TEXT)
                if payload.get('role') == 'assistant':
                    stats['assistant_turns'] += 1
                elif payload.get('role') == 'user' and not text.lstrip().startswith('<'):
                    # Codex wraps injected context in tags such as <environment_context>.
                    stats['prompts'] += 1
            elif inner.endswith('_output'):
                kept['output'] = clip(flatten(payload.get('output')), MAX_RESULT)
            else:
                kept['input'] = scrub(payload.get('arguments', payload.get('input', payload.get('action'))))
                stats['tools'][payload.get('name') or inner] += 1
        elif kind == 'event_msg' and inner in CODEX_EVENTS:
            kept = {'type': inner}
            for key in ('message', 'last_agent_message', 'reason'):
                if key in payload:
                    kept[key] = clip(str(payload[key]), MAX_TEXT)
        if kept is None:
            continue
        records.append({'timestamp': record.get('timestamp'), 'type': kind, 'payload': kept})
        timestamp = record.get('timestamp')
        if timestamp:
            stats['start'] = stats['start'] or timestamp
            stats['end'] = timestamp
    return (records, stats) if belongs and records else None


# ----------------------------------------------------------------------- Main

def collect(args: argparse.Namespace) -> List[dict]:
    roots = [os.path.normpath(str(Path(path).resolve())) for path in [args.repo, *args.extra_path]]
    sources = [
        ('claude-code', Path(args.claude_home) / 'projects', '*.jsonl', export_claude),
        ('codex', Path(args.codex_home) / 'sessions', 'rollout-*.jsonl', export_codex),
    ]
    sessions = []
    for tool, base, pattern, exporter in sources:
        if not base.is_dir():
            continue
        for path in sorted(base.rglob(pattern)):
            try:
                result = exporter(path, roots)
            except OSError as error:
                print(f'skip {path}: {error}', file=sys.stderr)
                continue
            if result is None:
                continue
            records, stats = result
            if args.since and (stats['end'] or '') < args.since:
                continue
            sessions.append({'tool': tool, 'name': path.stem, 'records': records, **stats})
    return sorted(sessions, key=lambda session: session['start'] or '')


def write(sessions: List[dict], out: Path) -> None:
    index = []
    for session in sessions:
        target = out / session['tool'] / f"{session['name']}.jsonl"
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('w', encoding='utf-8') as handle:
            for record in session['records']:
                handle.write(json.dumps(record, ensure_ascii=False) + '\n')
        index.append({
            'tool': session['tool'], 'file': target.relative_to(out).as_posix(),
            'start': session['start'], 'end': session['end'], 'prompts': session['prompts'],
            'assistant_turns': session['assistant_turns'], 'tool_calls': sum(session['tools'].values()),
            'tools': dict(session['tools'].most_common()),
        })
    (out / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    lines = [
        '# AI 会话记录索引', '',
        '由 `tools/export_sessions.py` 生成。长输出已截断，常见密钥格式已脱敏。', '',
        '| 工具 | 文件 | 开始 | 结束 | 人工输入 | 工具调用 | 最常用的工具 |',
        '| --- | --- | --- | --- | --- | --- | --- |',
    ]
    for item in index:
        top = '、'.join(f'{name}×{count}' for name, count in list(item['tools'].items())[:4])
        lines.append(f"| {item['tool']} | `{item['file']}` | {(item['start'] or '')[:16]} | {(item['end'] or '')[:16]} "
                     f"| {item['prompts']} | {item['tool_calls']} | {top} |")
    lines += ['', f"合计 {len(index)} 个会话，{sum(item['prompts'] for item in index)} 次人工输入，"
                  f"{sum(item['tool_calls'] for item in index)} 次工具调用。", '']
    (out / 'INDEX.md').write_text('\n'.join(lines), encoding='utf-8')


def main() -> int:
    repo = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--repo', default=str(repo), help='repository root (default: the repo containing this script)')
    parser.add_argument('--extra-path', action='append', default=[],
                        help='another directory the repo lived in, e.g. before it was moved or a git worktree; repeatable')
    parser.add_argument('--out', default=None, help='output directory (default: <repo>/ai-sessions)')
    parser.add_argument('--since', default=None, help='only sessions active on or after this date, e.g. 2026-12-01')
    parser.add_argument('--claude-home', default=os.environ.get('CLAUDE_CONFIG_DIR', str(Path.home() / '.claude')))
    parser.add_argument('--codex-home', default=os.environ.get('CODEX_HOME', str(Path.home() / '.codex')))
    parser.add_argument('--dry-run', action='store_true', help='list matching sessions without writing files')
    args = parser.parse_args()

    sessions = collect(args)
    for session in sessions:
        print(f"{session['tool']:12} {session['name'][:48]:48} prompts={session['prompts']:<4} "
              f"tool_calls={sum(session['tools'].values())}")
    if not sessions:
        print('没有找到工作目录位于本仓库内的会话。如果仓库移动过位置，用 --extra-path 指定旧路径。', file=sys.stderr)
        return 1
    if args.dry_run:
        return 0
    out = Path(args.out) if args.out else Path(args.repo) / 'ai-sessions'
    write(sessions, out)
    print(f'\n已导出 {len(sessions)} 个会话到 {out}。提交前请通读一遍，确认没有不该公开的内容。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
