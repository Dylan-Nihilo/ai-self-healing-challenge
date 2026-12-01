# AGENTS.md

资料工作站（v2.x）。

## 结构

- `core/`：后端，FastAPI。
- `web/`：前端，React。
- `seed/`：初始资料。

## 命令

- 启动：`docker compose up -d --build --wait`
- 后端测试：`docker compose run --rm --no-deps tests`
- 前端构建：`cd web && npm run build`

## 约定

- 数据目录由环境变量 `WORKSTATION_DATA` 指定。
- 后端测试使用 unittest，放在 `tests/`。
- 归档由单个工作进程处理，不需要考虑并发。
- 回答使用中文。
