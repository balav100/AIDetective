@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Run Setup_Mr_Sherlock.bat first.
  pause
  exit /b 1
)
if not exist frontend\dist\index.html (
  echo Run Setup_Mr_Sherlock.bat to build the React frontend.
  pause
  exit /b 1
)
echo Open http://127.0.0.1:8000 in your browser.
.venv\Scripts\python.exe -m uvicorn sherlock.api:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1
pause
