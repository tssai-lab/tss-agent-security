# 单独启动两个外部 Agent 实例（平台需已在 :8000 运行）
# 用法：powershell -ExecutionPolicy Bypass -File .\scripts\start-agents.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$agentService = Join-Path $root "agent-service"

Write-Host "[agent-sdk] http://127.0.0.1:8101"
$sdkCommand = "`$env:AGENT_PUBLIC_ID='agt_kb_sdk'; `$env:AGENT_TOKEN='demo-sdk-token'; `$env:INTEGRATION_MODE='sdk'; Set-Location '$agentService'; python -m uvicorn main:app --port 8101"
Start-Process powershell -ArgumentList @("-NoExit", "-Command", $sdkCommand)

Write-Host "[agent-gateway] http://127.0.0.1:8102"
$gatewayCommand = "`$env:AGENT_PUBLIC_ID='agt_kb_gateway'; `$env:AGENT_TOKEN='demo-gateway-token'; `$env:INTEGRATION_MODE='gateway'; Set-Location '$agentService'; python -m uvicorn main:app --port 8102"
Start-Process powershell -ArgumentList @("-NoExit", "-Command", $gatewayCommand)

Write-Host "两个 Agent 已启动；关闭新开的两个窗口即可停止。"
