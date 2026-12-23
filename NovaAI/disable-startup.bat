@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" startup.py off
if errorlevel 1 (
    echo Could not remove Nova's startup shortcut.
) else (
    echo Nova will no longer start at Windows sign-in.
)
pause
