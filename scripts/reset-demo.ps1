# 重置演示数据：删除 SQLite 文件，下次启动后端时自动重建合成种子数据
# 注意：请先停止后端进程，避免文件被占用

$root = Split-Path -Parent $PSScriptRoot
$db = Join-Path $root "backend\data\app.db"
$testDb = Join-Path $root "backend\data\test_api.db"

foreach ($path in @($db, $testDb)) {
    if (Test-Path $path) {
        Remove-Item $path -Force
        Write-Host "[reset] 已删除：$path"
    }
}

Write-Host "完成。重新启动后端后会写入全合成种子数据并重跑 A/B 回归。"
