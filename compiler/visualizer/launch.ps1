param(
    [int]$Port = 8765
)

$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $Root
Write-Host "Starting SysY2022 Compiler Visualization Studio on http://127.0.0.1:$Port ..." -ForegroundColor Cyan
python compiler/visualizer/server.py --port $Port --open
