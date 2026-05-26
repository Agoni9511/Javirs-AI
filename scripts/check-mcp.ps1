$ErrorActionPreference = "Stop"
try {
  $mcp = Invoke-RestMethod -Uri "http://127.0.0.1:8765/api/mcp" -TimeoutSec 5
  Write-Host "connected:" ($mcp.connected -join ", ")
  Write-Host "toolCount:" $mcp.toolCount
  if ($mcp.errors.PSObject.Properties.Count -gt 0) {
    Write-Host "errors:" ($mcp.errors | ConvertTo-Json -Compress)
  }
  if ($mcp.connected -notcontains "windows") {
    Write-Host ""
    Write-Host "windows 未连接。请关闭黑窗口后重新双击 启动贾维斯.bat"
    exit 1
  }
} catch {
  Write-Host "无法访问 API，请先运行 启动贾维斯.bat"
  exit 1
}
