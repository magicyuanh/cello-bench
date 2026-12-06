@echo off
rem Cello workbench online launcher: uvicorn + cloudflared quick tunnel.
rem Close this window = tunnel stops = site offline. Workbench server is stopped too.
rem After Named Tunnel migration (birthday), replace the last tunnel command with:
rem   tools\cloudflared\cloudflared.exe tunnel run cello-workbench
cd /d %~dp0

rem Interpreter for the verify chain: set CELLO_PY to override.
if not defined CELLO_PY set "CELLO_PY=C:\Program Files\Python312\python.exe"

start "cello-workbench-8899" /min "%CELLO_PY%" -m uvicorn server:app --host 127.0.0.1 --port 8899
echo Workbench server starting on 127.0.0.1:8899 ...
echo Starting cloudflared quick tunnel (public URL will be printed below) ...
tools\cloudflared\cloudflared.exe tunnel --url http://127.0.0.1:8899 --no-autoupdate

echo Tunnel closed. Stopping workbench server on port 8899 ...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8899 ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1
