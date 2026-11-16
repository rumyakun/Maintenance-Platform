@echo off
setlocal
if not exist "%~dp0backend\.venv\Scripts\python.exe" (
  echo The backend Python environment is missing. See docs\phase-09-deployment\PRESENTATION_DEMO_GUIDE.md.
  exit /b 1
)
"%~dp0backend\.venv\Scripts\python.exe" "%~dp0tools\demo\present.py" %*
exit /b %errorlevel%
