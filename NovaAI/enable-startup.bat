@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" startup.py on
if errorlevel 1 (
    echo Could not create Nova's startup shortcut.
) else (
    echo Nova will start at Windows sign-in.
)
pause
