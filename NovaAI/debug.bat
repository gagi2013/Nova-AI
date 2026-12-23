@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Python environment missing. Run setup.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -u launcher.py
echo.
echo Nova has stopped. See startup.log and nova.log for details.
pause
