# 仅启动 Vite 前端（浏览器预览对话 UI，无需 Rust）
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$desktop = Join-Path $root "apps\desktop"

Set-Location $desktop
if (-not (Test-Path "node_modules")) {
  npm install
}
Write-Host "在浏览器打开 http://localhost:1420"
npm run dev
