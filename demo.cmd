@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" goto setup
if exist "frontend\dist\index.html" goto run
:setup
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\setup.ps1"
if errorlevel 1 goto failed
:run
if not defined DEMO_PORT set "DEMO_PORT=8000"
echo Open http://127.0.0.1:%DEMO_PORT% after Application startup complete.
".venv\Scripts\python.exe" demo.py --port "%DEMO_PORT%"
if not errorlevel 1 exit /b 0
:failed
echo Demo startup failed. See README.md for troubleshooting.
pause
exit /b 1
