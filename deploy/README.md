# 智能体安全平台 — 独立部署说明

本目录用于把平台作为**独立前后端**部署到服务器：`web`(Nginx + Vue 静态) 对外一个端口，
`api`(FastAPI) 仅在容器内网，Nginx 把 `/api` 同源反代到后端。默认 `mock` 模型、SQLite 持久化，
不依赖统一前端，也不需要启动外部 Agent（agent-service）。

## 拓扑

```
浏览器 ──http://<server>:8090/──► web (nginx:80)
                                    ├─ /        -> Vue dist（history 回退 index.html）
                                    └─ /api/    -> api:8000（FastAPI）
api (python:3.12) 不对外发布
   └─ 命名卷 agent-security_agent_data -> /app/backend/data（SQLite）
```

## 本地/服务器手动部署

```bash
# 1) 构建前端（dist 不入库，必须现场构建）
cd frontend && npm ci && npm run build && test -s dist/index.html && cd ..

# 2) 构建并启动（首次会拉取 python/nginx 基础镜像并 pip 安装）
docker compose up -d --build

# 3) 健康检查
curl -fsS http://127.0.0.1:8090/api/health
curl -fsS http://127.0.0.1:8090/ | head
```

可选配置：在项目根目录放 `.env`（参考 `backend/.env.example`），只用于覆盖
`LLM_PROVIDER / DEEPSEEK_* / CORS_ORIGINS / APP_ENV`。不填即 mock、不联网。

## GitHub Actions 自动部署

工作流：`.github/workflows/deploy.yml`（推送到 `main` 触发）。流程：
构建前端 → 打包发布目录 → SSH 上传 `release.tar.gz` → 服务器执行
`scripts/deploy-agent-security.sh`：解包 → 保留服务器 `.env` → 原子切换
`/opt/agent-security/app` → `docker compose up -d --build` → 探测
`127.0.0.1:8090/api/health`，失败自动回滚上一版本。SQLite 在命名卷里，跨版本保留。

### 需要在 GitHub 仓库配置

Variables（Settings → Secrets and variables → Actions → Variables）：

| 名称 | 示例 | 说明 |
|---|---|---|
| `DEPLOY_HOST` | `47.111.225.144` | 服务器地址 |
| `DEPLOY_USER` | `root` | 具备 docker 权限的部署用户 |
| `DEPLOY_PORT` | `22` | SSH 端口（可省略，默认 22） |
| `DEPLOY_KNOWN_HOSTS` | `ssh-keyscan -H 47.111.225.144` 的输出 | 主机指纹 |

Secrets：

| 名称 | 说明 |
|---|---|
| `DEPLOY_SSH_PRIVATE_KEY` | 对应服务器 `authorized_keys` 的私钥全文 |

服务器前置条件：

```bash
# 已安装 docker + compose 插件
docker compose version
# 首次创建部署目录（脚本会自动建，但提前建好更清晰）
mkdir -p /opt/agent-security
```

## 端口与安全

- 只对外暴露 `8090`；请在云安全组/防火墙放行该端口，`8000` 不对外。
- ⚠️ 本 Demo **没有用户登录**，且存在写接口（审批决策、注册 Agent 返回 token）。
  公网暴露前建议至少加一层保护，例如在 `deploy/nginx.conf` 的 `server` 内加 Basic Auth：
  ```nginx
  auth_basic "Agent Security";
  auth_basic_user_file /etc/nginx/.htpasswd;
  ```
  或在安全组限制来源 IP。

## 与统一门户的关系

统一门户（`tss-data-labeling`）里的"Agent 安全平台"卡片只是一个**外链**，指向
`http://<server>:8090/`，不经过门户路由、不做接口代理，两者完全解耦。
