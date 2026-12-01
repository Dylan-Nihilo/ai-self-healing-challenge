import { expect, test } from 'vitest';
import { renderMarkdown, withoutTitle } from './markdown';

test('links to tickets open inside the drawer', () => {
  const html = renderMarkdown('见 [AI-401](../tickets/AI-401.md)。');
  expect(html).toContain('<a href="#AI-401" data-ticket="AI-401">AI-401</a>');
});

test('links to other repository files become plain text', () => {
  const html = renderMarkdown('写进 [docs/AUDIT.md](../docs/AUDIT.md)。');
  expect(html).not.toContain('<a ');
  expect(html).toContain('<span class="repo-path" title="docs/AUDIT.md">docs/AUDIT.md</span>');
});

test('tables and code are rendered', () => {
  const html = renderMarkdown('| 关键词 | 结果 |\n| --- | --- |\n| `%` | 全部 |');
  expect(html).toContain('<table>');
  expect(html).toContain('<code>%</code>');
});

test('the first heading is dropped from a ticket body', () => {
  expect(withoutTitle('# INC-101 标题\n\n- 优先级：P0\n')).toBe('- 优先级：P0\n');
});
