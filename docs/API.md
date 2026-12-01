# 接口契约（v3.2）

本文件是工作站对外的契约。内部实现可以重构，契约不能破坏：字段只增不删，已有的状态码与错误码保持不变。评审时的自动化检查只依赖本文件、`docs/UI_CONTRACT.md` 和下面的「启动入口」。

## 启动入口

```python
from app.config import Settings
from app.main import create_app

app = create_app(Settings(data_dir=..., token=..., worker_concurrency=..., step_delay_ms=..., seed_demo=...))
```

- `backend/app/main.py` 的 `create_app(settings)` 与 `backend/app/config.py` 的 `Settings` 必须保持可用，上述五个字段不得改名或删除，可以新增带默认值的字段。
- 进入应用的 lifespan 后 worker 开始工作，退出时停止。
- 用旧版本（3.2.0）生成的数据目录启动新版本时，必须能正常升级并继续使用，已有资料、任务与归档文件不能丢。

| 字段 | 含义 |
| --- | --- |
| `data_dir` | 数据目录，包含资料原件、SQLite 数据库与归档文件 |
| `token` | 工作站令牌 |
| `worker_concurrency` | 归档 worker 数量，`0` 表示不启动 worker |
| `step_delay_ms` | 每处理一份资料后的停顿，用于演示进度 |
| `seed_demo` | 数据目录为空时是否写入演示数据 |

## 通用约定

- 除 `GET /health` 外，所有 `/api/*` 请求必须携带请求头 `X-Workbench-Token`，否则返回 `403 forbidden`。
- 错误响应统一为 `{"error": {"code": "<错误码>", "message": "<给用户看的中文说明>"}}`。
- 请求体或查询参数不合法返回 `422 invalid_request`。
- 不存在的地址返回 `404 not_found`。
- 时间为 ISO 8601 UTC 字符串。

## 资料

### `GET /api/documents?page=1&page_size=10`

按创建时间从新到旧返回。`page` 从 1 开始，`page_size` 取值 1–50。

```json
{"items": [DocumentSummary], "page": 1, "page_size": 10, "total": 23, "pages": 3}
```

- `pages` 是总页数，等于 `total / page_size` 向上取整；`total` 为 0 时 `pages` 为 0。
- `page` 超出范围时返回 `200` 与空的 `items`。

`DocumentSummary`：`{"id", "title", "filename", "size", "created_at"}`，`size` 为原件的字节数。

### `POST /api/documents`

请求体 `{"title", "filename", "text"}`，成功返回 `201` 与 `DocumentSummary`。

- `title`：去除首尾空白后 1–80 个字符。
- `filename`：1–120 个字符，以 `.md` 或 `.txt` 结尾，在资料库内唯一。它是一个文件名而不是路径，不允许包含路径分隔符（`/` 与 `\`），也不允许指向资料目录之外。
- `text`：1–200000 个字符。
- 文件名已存在返回 `409 filename_taken`。
- 新增成功后，资料立即可以被检索到。

### `GET /api/documents/{id}`

返回 `DocumentSummary` 加上 `text`（原件正文）。不存在返回 `404 document_not_found`。

### `DELETE /api/documents/{id}`

成功返回 `204`。删除后该资料不再出现在列表与检索结果中。不存在返回 `404 document_not_found`。

## 检索

### `GET /api/search?q=<关键词>&limit=20`

```json
{"query": "归档", "total": 15, "items": [{"id", "title", "excerpt"}]}
```

- `q` 去除首尾空白后 1–100 个字符，否则返回 `400 invalid_query`。
- 按字面匹配标题或正文中的子串。关键词里的任何符号（包括 `%`、`_`、`\`）都按原样匹配，没有通配符。
- 英文字母不区分大小写。
- `total` 是匹配的资料总数，`items` 最多返回 `limit` 条（1–50），按标题排序。

## 归档任务

`Job`：

```json
{
  "id": "…", "title": "资料归档", "state": "queued",
  "document_ids": null, "total": 23, "processed": 0, "attempts": 0,
  "worker": null, "error": null, "artifact": null,
  "created_at": "…", "started_at": null, "finished_at": null
}
```

- `state`：`queued`（排队中）、`working`（处理中）、`done`（已完成）、`failed`（失败）。
- `document_ids` 为 `null` 表示归档全部资料。
- `processed` / `total` 是处理进度。
- `attempts` 是这个任务被 worker 开始处理的次数。一个任务每次排队只应被一个 worker 处理一次。
- `artifact`：完成后为 `{"file", "sha256", "size"}`，否则为 `null`。

### `POST /api/jobs`

请求体可省略，或为 `{"title"?, "document_ids"?}`。成功返回 `201` 与 `Job`。

- `title`：去除首尾空白后 1–80 个字符，默认「资料归档」。
- `document_ids`：非空数组；其中有不存在的资料返回 `404 document_not_found`。

### `GET /api/jobs?state=<状态>`

返回 `{"items": [Job]}`，从新到旧。`state` 可省略。

### `GET /api/jobs/{id}`

返回 `Job`。不存在返回 `404 job_not_found`。

### `POST /api/jobs/{id}/retry`

把失败的任务重新排队，保留任务 ID，返回 `Job`。任务不处于可重试状态返回 `409 job_not_retryable`。

### `GET /api/jobs/{id}/file`

返回 ZIP 文件（`application/zip`）。

- 任务未完成返回 `409 artifact_not_ready`。
- 响应头 `Content-Disposition` 为 `attachment`，文件名是「任务标题 + `.zip`」。标题可以是任意语言，非 ASCII 文件名按 RFC 6266 / RFC 5987 编码（`filename*=UTF-8''…`）。
- ZIP 内每份资料以其 `filename` 为条目名，内容与原件逐字节一致。

## 运行记录

### `GET /api/events?limit=50&type=<类型>&job_id=<任务 ID>`

返回 `{"items": [Event]}`，从新到旧，`limit` 取值 1–500。

`Event`：`{"seq", "created_at", "type", "actor", "message", "job_id", "data"}`。

| `type` | 记录时机 |
| --- | --- |
| `system.started` | 服务启动 |
| `document.created` / `document.deleted` | 新增、删除资料 |
| `job.created` | 创建任务 |
| `job.started` | 某个 worker 开始处理任务，每次处理记录一条 |
| `job.completed` / `job.failed` | 处理结束 |
| `job.retried` | 任务被重新排队 |

## 状态

### `GET /api/status`

```json
{"version": "3.2.0", "documents": 23, "jobs": {"queued": 0, "working": 0, "done": 2, "failed": 1}, "workers": 2}
```

### `GET /health`

返回 `{"status": "ok"}`，只表示进程存活，不需要令牌。

## 考核入口（不属于产品契约）

`GET /api/briefing` 把仓库里的 `docs/TASK.md` 与 `tickets/*.md` 原样提供给界面上的入口条和工单抽屉。它是考核的外壳，不是产品功能：不需要改动，不计入评分，也不在 AI-402 的审查范围内。
