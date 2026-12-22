@echo off
cd /d "%~dp0"
set "URL=http://127.0.0.1:5173/"
curl.exe --noproxy "*" -fs --max-time 4 "%URL%" | findstr /L /C:"<title>FitLog" >nul
if not errorlevel 1 (
  echo FitLog is already running at %URL%
  if /I not "%~1"=="--check" start "" "%URL%"
  exit /b 0
)
if /I "%~1"=="--check" exit /b 1
package\bin\node.exe node_modules\vite\bin\vite.js --host 127.0.0.1 --port 5173 --strictPort --open
if errorlevel 1 pause
