# 第三方组件与许可声明

本项目（智能体安全平台 Demo）为闭源专有成果，All Rights Reserved，详见根目录
[`LICENSE`](LICENSE)。

以下列出**直接依赖**及其许可证。传递依赖的完整清单以 `backend/requirements.txt`、
`frontend/package-lock.json` 为准；正式申报或分发前，应由项目主体对传递依赖的
许可证做一次人工复核。本项目未主动引入 GPL/AGPL 直接依赖。

## 后端（Python）

| 组件 | 版本 | 许可证 | 用途 |
|---|---|---|---|
| FastAPI | 0.139.0 | MIT | Web 框架与 OpenAPI |
| Uvicorn | 0.51.0 | BSD-3-Clause | ASGI 服务器 |
| SQLAlchemy | 2.0.30 | MIT | ORM 与参数化数据库访问 |
| Pydantic | 2.12.5 | MIT | 数据校验 |
| pydantic-settings | 2.13.1 | MIT | 环境变量配置 |
| PyYAML | 6.0.1 | MIT | 解析 agent.yaml |
| OpenAI Python SDK | 2.29.0 | Apache-2.0 | DeepSeek OpenAI 兼容调用 |
| HTTPX | 0.27.0 | BSD-3-Clause | HTTP 客户端 |
| pytest | 7.4.4 | MIT | 单元测试 |

### 客户 Agent 服务（`agent-service/`）

复用与后端相同版本的 FastAPI、Uvicorn、Pydantic、pydantic-settings、HTTPX 与
OpenAI Python SDK，许可证见上表；`agent-service/requirements.txt` 锁定版本。

### SDK（`sdk/agent_guard/`）

| 组件 | 版本 | 许可证 | 用途 |
|---|---|---|---|
| HTTPX | 0.27.0 | BSD-3-Clause | 调用平台决策/事件/心跳接口 |

## 前端（Node / Vue）

| 组件 | 版本 | 许可证 | 用途 |
|---|---|---|---|
| Vue | 3.5.47 | MIT | 前端框架 |
| Vue Router | 4.6.5 | MIT | 路由 |
| Element Plus | 2.14.9 | MIT | UI 组件库 |
| @element-plus/icons-vue | 2.3.2 | MIT | 图标 |
| ECharts | 5.6.0 | Apache-2.0 | 指标图表 |
| Vite | 7.3.8 | MIT | 构建工具 |
| @vitejs/plugin-vue | 6.1.1 | MIT | Vue 插件 |
| TypeScript | 5.8.3 | Apache-2.0 | 类型系统 |
| vue-tsc | 2.2.12 | MIT | Vue 类型检查 |
| @types/node | 22.20.7 | MIT | Node 类型定义 |

## 如何重新生成清单

```bash
# 后端：安装 pip-licenses 后导出
python -m pip install pip-licenses
pip-licenses --format=markdown --with-urls

# 前端：导出直接与传递依赖
cd frontend
npx license-checker --summary
npm ls --all
```

## 说明

- 本项目代码为原创实现，策略引擎、参数规范化、数据分级、审计哈希链均为自行编写。
- 第三方组件的著作权归各自权利人所有，本项目仅在其许可证允许范围内使用。
- 许可证文本可通过各组件官方仓库或安装包获取。
- 本文件为工程说明，不构成法律意见；正式商业化前建议由法务复核。
