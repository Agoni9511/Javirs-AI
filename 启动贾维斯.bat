@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 贾维斯

echo 正在启动贾维斯...
echo  保留 Jarvis-API 窗口；将打开桌面窗口（需 Rust）
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\dev-all.ps1" -Mode Desktop
if errorlevel 1 (
  echo.
  echo 启动失败。若提示端口占用，先关闭 Jarvis-API 窗口，再双击本文件。
)

echo.
pause
