@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run setup.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Update failed.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" download_model.py
if errorlevel 1 (
    echo Speech model download failed. Check your internet connection and retry.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" download_voice.py
if errorlevel 1 (
    echo Voice download failed. Check your internet connection and retry.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" download_recognition.py
if errorlevel 1 (
    echo English transcription model setup failed. Check your internet connection and retry.
    pause
    exit /b 1
)
echo Update complete. Open start.bat to launch Nova.
pause
