import { afterEach, expect, test, vi } from 'vitest';
import { ApiError, api } from './client';

afterEach(() => vi.unstubAllGlobals());

function respond(status: number, body: unknown) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })));
}

test('returns the parsed body', async () => {
  respond(200, { query: '归档', total: 0, items: [] });
  expect(await api.search('归档')).toEqual({ query: '归档', total: 0, items: [] });
  expect(fetch).toHaveBeenCalledWith('/api/search?q=%E5%BD%92%E6%A1%A3', undefined);
});

test('turns an error response into ApiError', async () => {
  respond(409, { error: { code: 'filename_taken', message: '文件名已存在，请换一个文件名。' } });
  const failure = await api.createDocument({ title: '标题', filename: 'a.md', text: '正文' }).catch(error => error);
  expect(failure).toBeInstanceOf(ApiError);
  expect(failure).toMatchObject({ code: 'filename_taken', status: 409, message: '文件名已存在，请换一个文件名。' });
});

test('reports a network failure', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('offline'))));
  await expect(api.status()).rejects.toMatchObject({ code: 'network_error' });
});
