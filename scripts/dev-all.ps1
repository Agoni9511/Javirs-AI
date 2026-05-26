# 一键启动：API（独立窗口）+ 桌面端或浏览器前端
param(
    [ValidateSet("Desktop", "Browser")]
    [string]$Mode = "Desktop"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$apiDir = Join-Path $root "services\api"
$uiDir = Join-Path $root "apps\desktop"
$python = Join-Path $apiDir ".venv\Scripts\python.exe"
$apiUrl = "http://127.0.0.1:8765"

& (Join-Path $root "scripts\stop-api-port.ps1") -Port 8765 -Quiet
Start-Sleep -Milliseconds 800

Set-Location $apiDir
if (-not (Test-Path $python)) {
  Write-Host "[1/3] 创建 Python 环境..."
  python -m venv .venv
}

$env:PIP_DISABLE_PIP_VERSION_CHECK = "1"
& $python -m pip install -q -r requirements.txt 2>$null

Write-Host "[2/3] 启动 API（窗口标题 Jarvis-API，请勿重复打开）..."
$apiCmd = @"
`$host.UI.RawUI.WindowTitle = 'Jarvis-API'
`$bunBin = Join-Path `$env:USERPROFILE '.bun\bin'
if (Test-Path `$bunBin) { `$env:Path = "`$bunBin;`$env:Path" }
foreach (`$nodeDir in @('D:\develop\node.js', 'C:\Program Files\nodejs')) {
  if (Test-Path `$nodeDir) { `$env:Path = "`$nodeDir;`$env:Path"; break }
}
Set-Location '$apiDir'
& '$python' -m uvicorn app.main:app --host 127.0.0.1 --port 8765
"@
$apiProc = Start-Process powershell -ArgumentList "-NoExit", "-Command", $apiCmd -PassThru -WindowStyle Normal

$deadline = (Get-Date).AddSeconds(90)
$ready = $false
while ((Get-Date) -lt $deadline) {
  Start-Sleep -Milliseconds 800
  try {
    $h = Invoke-RestMethod -Uri "$apiUrl/health" -TimeoutSec 2
    if ($h.status -ne "ok") { continue }
    $mcp = Invoke-RestMethod -Uri "$apiUrl/api/mcp" -TimeoutSec 5
    if ($mcp.toolCount -ge 1) {
      $ready = $true
      $conn = @($mcp.connected) -join ", "
      Write-Host "      API 就绪 | MCP: $conn | 工具: $($mcp.toolCount)"
      if ($mcp.connected -notcontains "windows") {
        Write-Host "      提示: 未连接 windows，截图/桌面控制不可用，请查看 Jarvis-API 窗口"
      }
      break
    }
  } catch { }
}

if (-not $ready) {
  Stop-Process -Id $apiProc.Id -Force -ErrorAction SilentlyContinue
  throw "API 启动超时。请查看 Jarvis-API 窗口报错；若端口占用可先运行 scripts\stop-api-port.ps1"
}

Write-Host "[3/3] 启动前端..."
Set-Location $uiDir
if (-not (Test-Path "node_modules")) { npm install }

$useDesktop = $Mode -eq "Desktop" -and (Get-Command cargo -ErrorAction SilentlyContinue)
if ($useDesktop) {
    Write-Host "      模式: 桌面窗口 (Tauri)，首次编译可能需 1～3 分钟"
    npm run tauri dev
} else {
    if ($Mode -eq "Desktop") {
        Write-Host "      未检测到 Rust/Cargo，改为浏览器 http://localhost:1420"
    } else {
        Write-Host "      模式: 浏览器 http://localhost:1420"
    }
    Start-Process "http://localhost:1420" -ErrorAction SilentlyContinue
    npm run dev
}
