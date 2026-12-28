@echo off
setlocal
title FitLog VPS - localhost 18080
set "CLIENT=%LOCALAPPDATA%\FitLogClient"
"%CLIENT%\Scripts\python.exe" -I "%CLIENT%\dashboard.py" %*
if errorlevel 1 (
  if /i not "%~1"=="--check" pause
  exit /b 1
)
