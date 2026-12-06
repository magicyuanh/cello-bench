@echo off
rem Cello transcription workbench launcher (ASCII only)
rem Requires an interpreter with requirements.txt installed.
rem If your "python" is not the one you installed deps into, point PY at it, e.g.:
rem set PY="C:\Program Files\Python312\python.exe"
set PY=python
cd /d "%~dp0"
start "cello-bench-server" /min cmd /c "%PY% -m uvicorn server:app --host 127.0.0.1 --port 8899"
timeout /t 3 /nobreak >nul
start "" http://127.0.0.1:8899
