#!/usr/bin/env bash
# 一键启动平台、两个外部 Agent 与前端（macOS / Linux）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
AGENT_SERVICE="$ROOT/agent-service"

if [ ! -f "$BACKEND/.env" ] && [ -f "$BACKEND/.env.example" ]; then
  cp "$BACKEND/.env.example" "$BACKEND/.env"
  echo "[env] 已生成 backend/.env（默认 Mock 模式）"
fi

if [ ! -d "$FRONTEND/node_modules" ]; then
  echo "[deps] 安装前端依赖..."
  (cd "$FRONTEND" && npm install)
fi

echo "[backend] http://127.0.0.1:8000/docs"
(cd "$BACKEND" && python -m uvicorn app.main:app --reload --port 8000) &
BACKEND_PID=$!

sleep 3

echo "[agent-sdk] http://127.0.0.1:8101"
(cd "$AGENT_SERVICE" && \
  AGENT_PUBLIC_ID=agt_kb_sdk \
  AGENT_TOKEN=demo-sdk-token \
  INTEGRATION_MODE=sdk \
  python -m uvicorn main:app --port 8101) &
SDK_PID=$!

echo "[agent-gateway] http://127.0.0.1:8102"
(cd "$AGENT_SERVICE" && \
  AGENT_PUBLIC_ID=agt_kb_gateway \
  AGENT_TOKEN=demo-gateway-token \
  INTEGRATION_MODE=gateway \
  python -m uvicorn main:app --port 8102) &
GATEWAY_PID=$!

echo "[frontend] http://127.0.0.1:5173"
(cd "$FRONTEND" && npm run dev) &
FRONTEND_PID=$!

cleanup() {
  kill "$BACKEND_PID" "$SDK_PID" "$GATEWAY_PID" "$FRONTEND_PID" 2>/dev/null || true
}
trap cleanup INT TERM

wait
