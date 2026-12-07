# 一键启动平台、两个外部 Agent 与前端（Windows PowerShell）
# 用法：在项目根目录执行
#   powershell -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1
# 可选：
#   -Reset     删除演示库后启动（会重新写入合成种子数据）
#   -NoAgents  只启动平台与前端，不启动 agent-service

param(
    [switch]$Reset,
    [switch]$NoAgents
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$agentService = Join-Path $root "agent-service"

$portsToCheck = 8000, 5173, 8101, 8102
$busyPorts = @()
foreach ($port in $portsToCheck) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
        $busyPorts += $port
    }
}
if ($busyPorts.Count -gt 0) {
    Write-Host "[error] 端口被占用：$($busyPorts -join ', ')" -ForegroundColor Red
    Write-Host "请先运行：powershell -ExecutionPolicy Bypass -File .\scripts\stop-dev.ps1"
    Write-Host "或关闭之前打开的 AgentSecurity 终端窗口。"
    exit 1
}

if ($Reset) {
    $db = Join-Path $backend "data\app.db"
    if (Test-Path $db) {
        Remove-Item $db -Force
        Write-Host "[reset] 已删除演示库：$db"
    }
}

$envFile = Join-Path $backend ".env"
$envExample = Join-Path $backend ".env.example"
if (-not (Test-Path $envFile) -and (Test-Path $envExample)) {
    Copy-Item $envExample $envFile
    Write-Host "[env] 已从 .env.example 生成 backend/.env（默认 Mock 模式）"
}

if (-not (Test-Path (Join-Path $frontend "node_modules"))) {
    Write-Host "[deps] 首次运行，安装前端依赖..."
    Push-Location $frontend
    npm install
    Pop-Location
}

Write-Host "[backend] 启动 FastAPI：http://127.0.0.1:8000/docs"
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$backend'; python -m uvicorn app.main:app --reload --port 8000"
)

Start-Sleep -Seconds 3

if (-not $NoAgents) {
    Write-Host "[agent-sdk] 启动 SDK 接入 Agent：http://127.0.0.1:8101"
    $sdkCommand = "`$env:AGENT_PUBLIC_ID='agt_kb_sdk'; `$env:AGENT_TOKEN='demo-sdk-token'; `$env:INTEGRATION_MODE='sdk'; Set-Location '$agentService'; python -m uvicorn main:app --port 8101"
    Start-Process powershell -ArgumentList @("-NoExit", "-Command", $sdkCommand)

    Write-Host "[agent-gateway] 启动 HTTP 网关 Agent：http://127.0.0.1:8102"
    $gatewayCommand = "`$env:AGENT_PUBLIC_ID='agt_kb_gateway'; `$env:AGENT_TOKEN='demo-gateway-token'; `$env:INTEGRATION_MODE='gateway'; Set-Location '$agentService'; python -m uvicorn main:app --port 8102"
    Start-Process powershell -ArgumentList @("-NoExit", "-Command", $gatewayCommand)
}

Write-Host "[frontend] 启动 Vite：http://127.0.0.1:5173"
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$frontend'; npm run dev"
)

Start-Sleep -Seconds 4
Start-Process "http://127.0.0.1:5173"
Write-Host ""
Write-Host "演示已启动：平台 :8000 / 前端 :5173 / SDK Agent :8101 / 网关 Agent :8102"
Write-Host "停止：关闭新开的终端窗口即可。"
Write-Host "重置数据：关闭后端后运行 scripts/reset-demo.ps1，或使用 -Reset 参数重启。"
