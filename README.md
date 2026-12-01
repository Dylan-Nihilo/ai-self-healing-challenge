# 万象硅芯 · 资料工作站

资料工作站是一个内部工具：浏览与管理资料原件、全文检索、把资料打包成 ZIP 下载。当前版本 3.2.0。

> **如果你是来参加工程考核的候选人，请从 [docs/TASK.md](docs/TASK.md) 开始。**

## 组成

| 目录 | 内容 |
| --- | --- |
| `backend/` | FastAPI + SQLite。接口、归档任务队列与后台 worker |
| `frontend/` | React + Vite + TypeScript |
| `docs/API.md` | 接口契约 |
| `docs/UI_CONTRACT.md` | 界面契约 |
| `tickets/` | 工单池 |
| `CHANGELOG.md` | 变更记录 |

## 用 Docker 启动

需要 Docker 与 Compose 2.24 以上。

```sh
docker compose up -d --build --wait
```

打开 <http://localhost:5192>。页面顶部的「工程考核」入口条可以查看任务书与全部工单。接口在 <http://localhost:8032>，直接访问需要带请求头 `X-Workbench-Token: local-preview`；通过前端访问时由开发代理自动加上。

```sh
docker compose logs -f      # 查看日志
docker compose down         # 停止，保留数据
```

端口、令牌等可在 `.env` 中覆盖，参见 `.env.example`。数据目录由 `WORKSTATION_DATA` 指定，Compose 把它放在命名卷 `workstation-data` 上。

## 本地开发

后端（Python 3.11）：

```sh
cd backend
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
WORKSTATION_DATA=./.data uvicorn app.main:create_app --factory --reload --port 8032
```

前端（Node 22 以上）：

```sh
cd frontend
npm ci
npm run dev        # http://localhost:5173，/api 代理到 127.0.0.1:8032
```

## 测试

```sh
cd backend && python -m pytest          # 后端
cd frontend && npm run typecheck && npm test && npm run build
make test                               # 在容器里跑后端测试
```

## 演示数据

数据目录为空时，后端会写入 23 份演示资料和几条归档任务。设置 `SEED_DEMO=0` 可以关闭。
