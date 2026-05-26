# 释放 API 端口（默认 8765）
param(
  [int]$Port = 8765,
  [switch]$Quiet
)

function Say([string]$msg) {
  if (-not $Quiet) { Write-Host $msg }
}

function Get-ListenersOnPort([int]$p) {
  $pids = @()
  try {
    $pids = @(
      Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
    )
  } catch {
    $lines = netstat -ano | Select-String ":$p\s+.*LISTENING"
    foreach ($line in $lines) {
      $procId = ($line.ToString().Trim() -split '\s+')[-1]
      if ($procId -match '^\d+$') { $pids += [int]$procId }
    }
  }
  return $pids | Where-Object { $_ -gt 0 } | Select-Object -Unique
}

function Stop-JarvisApiProcesses() {
  try {
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
      Where-Object { $_.CommandLine -match 'uvicorn.*app\.main:app|8765' } |
      ForEach-Object {
        Say "结束 API 进程 $($_.ProcessId)"
        Start-Process -FilePath "taskkill" -ArgumentList "/PID", $_.ProcessId, "/T", "/F" `
          -Wait -NoNewWindow -ErrorAction SilentlyContinue | Out-Null
      }
  } catch { }
}

Stop-JarvisApiProcesses

for ($round = 1; $round -le 6; $round++) {
  $pids = Get-ListenersOnPort -p $Port
  if (-not $pids) { Say "端口 $Port 已空闲"; return }

  foreach ($procId in $pids) {
    if (Get-Process -Id $procId -ErrorAction SilentlyContinue) {
      Say "结束占用端口 $Port 的进程 $procId"
      Start-Process -FilePath "taskkill" -ArgumentList "/PID", $procId, "/T", "/F" `
        -Wait -NoNewWindow -ErrorAction SilentlyContinue | Out-Null
    }
  }
  Stop-JarvisApiProcesses
  Start-Sleep -Seconds 1
}

for ($w = 1; $w -le 4; $w++) {
  $left = Get-ListenersOnPort -p $Port
  $alive = @($left | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue })
  if (-not $left) { Say "端口 $Port 已空闲"; return }
  if (-not $alive) {
    Say "等待端口释放 ($w/4)..."
    Start-Sleep -Seconds 2
    continue
  }
  break
}

$alive = @(Get-ListenersOnPort -p $Port | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue })
if ($alive) {
  throw "端口 $Port 仍被占用。请关闭 Jarvis-API 窗口后重试"
}
