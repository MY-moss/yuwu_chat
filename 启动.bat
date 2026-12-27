@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" "src\backend\app.py"
) else (
    python "src\backend\app.py"
)
if errorlevel 1 pause
