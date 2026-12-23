@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Run setup.bat first.
    pause
    exit /b 1
)
if not exist "launcher.py" (
    echo Missing launcher.py. Extract and copy all files from the updated ZIP.
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" launcher.py
