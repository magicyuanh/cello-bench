@echo off
rem Cello transcription workbench launcher (ASCII only)
cd /d D:\github\OpenMontage\projects\cello_bench
start "cello-bench-server" /min cmd /c ""C:\Program Files\Python312\python.exe" -m uvicorn server:app --host 127.0.0.1 --port 8899"
timeout /t 3 /nobreak >nul
start "" http://127.0.0.1:8899
