@echo off
setlocal
set ROOT=%~dp0..
set BACKEND=%ROOT%\backend
set FRONTEND=%ROOT%\frontend
set AGENT_SERVICE=%ROOT%\agent-service

if not exist "%BACKEND%\.env" (
  if exist "%BACKEND%\.env.example" copy "%BACKEND%\.env.example" "%BACKEND%\.env" >nul
)

if not exist "%FRONTEND%\node_modules" (
  echo [deps] 首次运行，安装前端依赖...
  pushd "%FRONTEND%"
  call npm install
  popd
)

echo [backend] 启动 FastAPI: http://127.0.0.1:8000/docs
start "AgentSecurity Backend" cmd /k "cd /d %BACKEND% && python -m uvicorn app.main:app --reload --port 8000"

timeout /t 3 >nul

if /i not "%1"=="-NoAgents" (
  echo [agent-sdk] 启动 SDK 接入 Agent: http://127.0.0.1:8101
  start "AgentSecurity SDK Agent" cmd /k "set AGENT_PUBLIC_ID=agt_kb_sdk&& set AGENT_TOKEN=demo-sdk-token&& set INTEGRATION_MODE=sdk&& cd /d %AGENT_SERVICE% && python -m uvicorn main:app --port 8101"

  echo [agent-gateway] 启动 HTTP 网关 Agent: http://127.0.0.1:8102
  start "AgentSecurity Gateway Agent" cmd /k "set AGENT_PUBLIC_ID=agt_kb_gateway&& set AGENT_TOKEN=demo-gateway-token&& set INTEGRATION_MODE=gateway&& cd /d %AGENT_SERVICE% && python -m uvicorn main:app --port 8102"
)

echo [frontend] 启动 Vite: http://127.0.0.1:5173
start "AgentSecurity Frontend" cmd /k "cd /d %FRONTEND% && npm run dev"

timeout /t 4 >nul
start http://127.0.0.1:5173
echo.
echo 演示已启动：平台 :8000 / 前端 :5173 / SDK Agent :8101 / 网关 Agent :8102
echo 关闭新开的窗口即可停止。加 -NoAgents 参数可只启动平台与前端。
endlocal
