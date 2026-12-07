# 停止本机的演示服务：平台 8000 / 前端 5173（含 Vite 自动切换的 5174）/
# SDK Agent 8101 / 网关 Agent 8102
# 用法：powershell -ExecutionPolicy Bypass -File .\scripts\stop-dev.ps1

$ports = 8000, 5173, 5174, 8101, 8102
$stopped = @()

foreach ($port in $ports) {
    $connections = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($connection in $connections) {
        $pidToStop = $connection.OwningProcess
        if (-not $pidToStop) { continue }

        $process = Get-Process -Id $pidToStop -ErrorAction SilentlyContinue
        $name = if ($process) { $process.ProcessName } else { "unknown" }
        Write-Host "[stop] port $port -> PID $pidToStop ($name)"

        # uvicorn --reload / npm 会有父进程，先尝试结束父进程再结束监听进程
        $info = Get-CimInstance Win32_Process -Filter "ProcessId=$pidToStop" -ErrorAction SilentlyContinue
        if ($info -and $info.ParentProcessId -and $info.ParentProcessId -ne 0) {
            $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($info.ParentProcessId)" -ErrorAction SilentlyContinue
            if ($parent -and ($parent.Name -like "*python*" -or $parent.Name -like "*node*" -or $parent.Name -like "*cmd*")) {
                Stop-Process -Id $info.ParentProcessId -Force -ErrorAction SilentlyContinue
            }
        }
        Stop-Process -Id $pidToStop -Force -ErrorAction SilentlyContinue
        $stopped += $port
    }
}

Start-Sleep -Seconds 2

$remaining = Get-NetTCPConnection -LocalPort $ports -State Listen -ErrorAction SilentlyContinue
if ($remaining) {
    Write-Host ""
    Write-Host "[warn] 仍有端口被占用："
    $remaining | Select-Object LocalPort, OwningProcess | Format-Table -AutoSize
    Write-Host "请关闭对应终端窗口后重试。"
} else {
    Write-Host ""
    Write-Host "[ok] 8000 / 5173 / 5174 / 8101 / 8102 已全部释放。"
}

if (-not $stopped) {
    Write-Host "未发现正在监听的演示服务。"
}
