export type DocumentSummary = { id: string; title: string; filename: string; size: number; created_at: string };
export type DocumentDetail = DocumentSummary & { text: string };
export type DocumentPage = { items: DocumentSummary[]; page: number; page_size: number; total: number; pages: number };
export type DocumentInput = { title: string; filename: string; text: string };

export type SearchItem = { id: string; title: string; excerpt: string };
export type SearchResult = { query: string; total: number; items: SearchItem[] };

export type JobState = 'queued' | 'working' | 'done' | 'failed';
export type Job = {
  id: string;
  title: string;
  state: JobState;
  total: number;
  processed: number;
  attempts: number;
  worker: string | null;
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  artifact: { file: string; sha256: string; size: number } | null;
};

export type EventItem = {
  seq: number;
  created_at: string;
  type: string;
  actor: string;
  message: string;
  job_id: string | null;
  data: Record<string, unknown>;
};

export type Ticket = { id: string; title: string; priority: string; body: string };
export type Briefing = { available: boolean; task: string; groups: { name: string; tickets: Ticket[] }[] };

export type Status = { version: string; documents: number; jobs: Record<JobState, number>; workers: number };

export class ApiError extends Error {
  constructor(message: string, readonly code: string, readonly status: number) {
    super(message);
  }
}

async function send(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch('/api' + path, init);
  } catch {
    throw new ApiError('无法连接工作站，请确认服务已启动。', 'network_error', 0);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(body?.error?.message ?? `请求失败（${response.status}）`, body?.error?.code ?? 'unknown', response.status);
  }
  return response;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await send(path, init);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

const post = (body?: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body ?? {}),
});

export const api = {
  status: () => request<Status>('/status'),
  documents: (page: number, pageSize = 10) => request<DocumentPage>(`/documents?page=${page}&page_size=${pageSize}`),
  document: (id: string) => request<DocumentDetail>(`/documents/${encodeURIComponent(id)}`),
  createDocument: (input: DocumentInput) => request<DocumentSummary>('/documents', post(input)),
  deleteDocument: (id: string) => request<void>(`/documents/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  search: (query: string) => request<SearchResult>(`/search?q=${encodeURIComponent(query)}`),
  jobs: (state?: JobState) => request<{ items: Job[] }>(`/jobs${state ? `?state=${state}` : ''}`),
  createJob: (title?: string) => request<Job>('/jobs', post(title ? { title } : {})),
  retryJob: (id: string) => request<Job>(`/jobs/${encodeURIComponent(id)}/retry`, post()),
  jobFile: async (id: string) => (await send(`/jobs/${encodeURIComponent(id)}/file`)).blob(),
  events: (limit = 30) => request<{ items: EventItem[] }>(`/events?limit=${limit}`),
  briefing: () => request<Briefing>('/briefing'),
};

export const errorMessage = (error: unknown) => (error instanceof Error ? error.message : '操作未完成，请重试。');
