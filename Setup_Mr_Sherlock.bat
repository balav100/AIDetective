@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python -m venv .venv || goto error
) else (
  py -3.11 -m venv .venv || goto error
)
.venv\Scripts\python.exe -m pip install -r requirements-local.txt --index-url https://pypi.org/simple || goto error
pushd frontend
call npm ci --no-audit --no-fund || goto error
call npm run build || goto error
popd
echo Setup complete. Install FFmpeg, Tesseract and Ollama if absent. See README for model setup.
echo Start using Start_Mr_Sherlock.bat.
pause
exit /b 0
:error
echo Setup failed. Review the error above; no failed step was treated as success.
pause
exit /b 1
