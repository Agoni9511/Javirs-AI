$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
& (Join-Path $root "scripts\stop-api-port.ps1") -Port 8765 -Quiet
$apiDir = Join-Path $root "services\api"
$venv = Join-Path $apiDir ".venv"
$python = Join-Path $venv "Scripts\python.exe"

Set-Location $apiDir

if (-not (Test-Path $python)) {
  Write-Host "创建 Python 虚拟环境..."
  python -m venv .venv
}

$env:PIP_DISABLE_PIP_VERSION_CHECK = "1"
& $python -m pip install -q -r requirements.txt 2>$null

$busy = @()
try { $busy = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue } catch { }
if ($busy) {
  throw "8765 已被占用。勿同时开多个 API：先运行 ..\..\scripts\stop-api-port.ps1"
}

Write-Host "API: http://127.0.0.1:8765  (Ctrl+C 停止；窗口标题 Jarvis-API)"
$Host.UI.RawUI.WindowTitle = "Jarvis-API"
$bunBin = Join-Path $env:USERPROFILE ".bun\bin"
if (Test-Path $bunBin) {
  $env:Path = "$bunBin;$env:Path"
}
foreach ($nodeDir in @("D:\develop\node.js", "C:\Program Files\nodejs")) {
  if (Test-Path $nodeDir) {
    $env:Path = "$nodeDir;$env:Path"
    break
  }
}
# 不用 --reload：与 MCP 子进程冲突，易导致仅 filesystem 连上
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
